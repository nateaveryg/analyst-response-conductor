package api

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/google/rficonductorv2/backend/internal/config"
	"github.com/google/rficonductorv2/backend/internal/services"
)

func TestA2UIV1EndpointsAndModelRouter(t *testing.T) {
	cfg := config.LoadConfig()
	router := SetupRouter(&RouterDependencies{Config: cfg})

	// 1. GET /api/v1/model-router (standard vs long_ga_only)
	req := httptest.NewRequest(http.MethodGet, "/api/v1/model-router", nil)
	w := httptest.NewRecorder()
	router.ServeHTTP(w, req)
	if w.Code != http.StatusOK {
		t.Fatalf("expected 200 for /api/v1/model-router, got %d", w.Code)
	}
	var mr map[string]interface{}
	if err := json.Unmarshal(w.Body.Bytes(), &mr); err != nil {
		t.Fatalf("invalid json from model-router: %v", err)
	}
	if mr["a2ui_protocol_version"] != "1.0" {
		t.Errorf("expected a2ui_protocol_version 1.0, got %v", mr["a2ui_protocol_version"])
	}

	reqLGA := httptest.NewRequest(http.MethodGet, "/api/v1/model-router?policy=long_ga_only", nil)
	wLGA := httptest.NewRecorder()
	router.ServeHTTP(wLGA, reqLGA)
	if wLGA.Code != http.StatusOK {
		t.Fatalf("expected 200 for long_ga_only model-router, got %d", wLGA.Code)
	}
	var mrLGA map[string]interface{}
	_ = json.Unmarshal(wLGA.Body.Bytes(), &mrLGA)
	phases := mrLGA["phases"].(map[string]interface{})
	p6 := phases["6"].(map[string]interface{})
	if p6["primary_model"] != "gemini-4-argon" {
		t.Errorf("expected phase 6 long_ga_only primary_model gemini-4-argon, got %v", p6["primary_model"])
	}

	// 2. GET /api/v1/a2ui/v1/catalog
	catReq := httptest.NewRequest(http.MethodGet, "/api/v1/a2ui/v1/catalog", nil)
	catW := httptest.NewRecorder()
	router.ServeHTTP(catW, catReq)
	if catW.Code != http.StatusOK {
		t.Fatalf("expected 200 for /api/v1/a2ui/v1/catalog, got %d", catW.Code)
	}

	// 3. POST /api/v1/a2ui/v1/action using pure A2UI 1.0 userAction envelope
	actionBody := map[string]interface{}{
		"version": "1.0",
		"userAction": map[string]interface{}{
			"name":              "open_intake",
			"surfaceId":         "welcome_card",
			"sourceComponentId": "btn_start",
			"context":           map[string]interface{}{"report_name": "Gartner CNAP 2026"},
		},
	}
	rawBytes, _ := json.Marshal(actionBody)
	actReq := httptest.NewRequest(http.MethodPost, "/api/v1/a2ui/v1/action", bytes.NewReader(rawBytes))
	actReq.Header.Set("Content-Type", "application/json")
	actW := httptest.NewRecorder()
	router.ServeHTTP(actW, actReq)
	if actW.Code != http.StatusOK {
		t.Fatalf("expected 200 for A2UI 1.0 userAction, got %d (%s)", actW.Code, actW.Body.String())
	}
	var actResp map[string]interface{}
	_ = json.Unmarshal(actW.Body.Bytes(), &actResp)
	if actResp["protocol_version"] != "1.0" {
		t.Errorf("expected protocol_version 1.0, got %v", actResp["protocol_version"])
	}
	v1Msgs, _ := actResp["a2ui_v1_messages"].([]interface{})
	if len(v1Msgs) < 2 {
		t.Errorf("expected >= 2 A2UI 1.0 messages (createSurface + updateComponents), got %d", len(v1Msgs))
	}
}

func TestUnifiedBackendProxyDelegation(t *testing.T) {
	// Mock upstream unified Python A2UI 1.0 backend
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/v1/a2ui/chat" {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"protocol_version":"1.0","agent_name":"Unified Python ARA","response_text":"Delegated to unified Python backend","a2ui_v1_messages":[{"version":"1.0","createSurface":{"surfaceId":"unified_s1","catalogId":"https://a2ui.org/specification/v1_0/standard_catalog.json"}}],"a2ui_payloads":[],"model_routing":{"primary_model":"gemini-4-neon"}}`))
	}))
	defer upstream.Close()

	cfg := config.LoadConfig()
	cfg.UnifiedBackendURL = upstream.URL
	router := SetupRouter(&RouterDependencies{Config: cfg})

	reqBody := []byte(`{"message":"Hello unified backend","action_id":"open_intake"}`)
	req := httptest.NewRequest(http.MethodPost, "/api/v1/a2ui/chat", bytes.NewReader(reqBody))
	req.Header.Set("Content-Type", "application/json")
	w := httptest.NewRecorder()
	router.ServeHTTP(w, req)

	if w.Code != http.StatusOK {
		t.Fatalf("expected 200 from unified proxy, got %d", w.Code)
	}
	var resp map[string]interface{}
	_ = json.Unmarshal(w.Body.Bytes(), &resp)
	if resp["agent_name"] != "Unified Python ARA" {
		t.Errorf("expected delegated response from Unified Python ARA, got %v", resp["agent_name"])
	}
}

func TestUnifiedBackendProxyPropagates4xxAuthDenials(t *testing.T) {
	// Upstream rejects unauthorized caller with 401; BFF MUST NOT fall back to local handler
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusUnauthorized)
		_, _ = w.Write([]byte(`{"detail":"Missing verified Cloud IAP JWT assertion"}`))
	}))
	defer upstream.Close()

	cfg := config.LoadConfig()
	cfg.UnifiedBackendURL = upstream.URL
	router := SetupRouter(&RouterDependencies{Config: cfg})

	reqBody := []byte(`{"message":"Attempt unauthenticated fallback","action_id":"open_intake"}`)
	req := httptest.NewRequest(http.MethodPost, "/api/v1/a2ui/chat", bytes.NewReader(reqBody))
	req.Header.Set("Content-Type", "application/json")
	w := httptest.NewRecorder()
	router.ServeHTTP(w, req)

	if w.Code != http.StatusUnauthorized {
		t.Fatalf("expected upstream 401 to propagate without fallback, got %d (%s)", w.Code, w.Body.String())
	}
	if !strings.Contains(w.Body.String(), "Missing verified Cloud IAP JWT assertion") {
		t.Errorf("expected upstream 401 error payload, got %s", w.Body.String())
	}
}

func TestCompileLegacyPayloadToA2UIV1NilSafety(t *testing.T) {
	// Missing surface_id, field placeholder, and button label must never render literal "<nil>"
	raw := `<a2ui-json>{"components":[{"type":"Card","properties":{"fields":[{"name":"report"}],"actions":[{"id":"go"}]}}]}</a2ui-json>`
	msgs := services.CompileLegacyPayloadToA2UIV1(raw, 1, nil, nil)
	if len(msgs) < 2 {
		t.Fatalf("expected >= 2 A2UI 1.0 messages, got %d", len(msgs))
	}
	encoded, _ := json.Marshal(msgs)
	if strings.Contains(string(encoded), "<nil>") {
		t.Fatalf("A2UI 1.0 compiled JSON must not contain '<nil>': %s", string(encoded))
	}
}
