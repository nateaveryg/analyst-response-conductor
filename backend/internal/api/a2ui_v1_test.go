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
	fixture := newTestIAPFixture(t)
	cfg := config.LoadConfig()
	cfg.IAPAudiences = []string{fixture.audience}
	router := SetupRouter(&RouterDependencies{Config: cfg, IAPVerifier: fixture.verifier})
	token := fixture.signIAPToken(t, "analyst@google.com")

	// 1. GET /api/v1/model-router (standard vs long_ga_only)
	req := httptest.NewRequest(http.MethodGet, "/api/v1/model-router", nil)
	req.Header.Set("x-goog-iap-jwt-assertion", token)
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
	reqLGA.Header.Set("x-goog-iap-jwt-assertion", token)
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
	catReq.Header.Set("x-goog-iap-jwt-assertion", token)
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
	actReq.Header.Set("x-goog-iap-jwt-assertion", token)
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
	var forwardedEmailHeader string
	var forwardedIAPHeader string
	// Mock upstream unified Python A2UI 1.0 backend
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/v1/a2ui/chat" {
			http.NotFound(w, r)
			return
		}
		forwardedEmailHeader = r.Header.Get("X-Goog-Authenticated-User-Email")
		forwardedIAPHeader = r.Header.Get("x-goog-iap-jwt-assertion")
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"protocol_version":"1.0","agent_name":"Unified Python ARA","response_text":"Delegated to unified Python backend","a2ui_v1_messages":[{"version":"1.0","createSurface":{"surfaceId":"unified_s1","catalogId":"https://a2ui.org/specification/v1_0/standard_catalog.json"}}],"a2ui_payloads":[],"model_routing":{"primary_model":"gemini-4-neon"}}`))
	}))
	defer upstream.Close()

	fixture := newTestIAPFixture(t)
	cfg := config.LoadConfig()
	cfg.UnifiedBackendURL = upstream.URL
	cfg.IAPAudiences = []string{fixture.audience}
	router := SetupRouter(&RouterDependencies{Config: cfg, IAPVerifier: fixture.verifier})
	token := fixture.signIAPToken(t, "analyst@google.com")

	reqBody := []byte(`{"message":"Hello unified backend","action_id":"open_intake"}`)
	req := httptest.NewRequest(http.MethodPost, "/api/v1/a2ui/chat", bytes.NewReader(reqBody))
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("x-goog-iap-jwt-assertion", token)
	req.Header.Set("X-Goog-Authenticated-User-Email", "accounts.google.com:spoofed@evil.com")
	w := httptest.NewRecorder()
	router.ServeHTTP(w, req)

	if w.Code != http.StatusOK {
		t.Fatalf("expected 200 from unified proxy, got %d", w.Code)
	}
	if forwardedIAPHeader != token {
		t.Errorf("expected verified x-goog-iap-jwt-assertion to be propagated upstream")
	}
	if forwardedEmailHeader != "" {
		t.Errorf("expected X-Goog-Authenticated-User-Email NOT to be forwarded upstream, got %q", forwardedEmailHeader)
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

	fixture := newTestIAPFixture(t)
	cfg := config.LoadConfig()
	cfg.UnifiedBackendURL = upstream.URL
	cfg.IAPAudiences = []string{fixture.audience}
	router := SetupRouter(&RouterDependencies{Config: cfg, IAPVerifier: fixture.verifier})
	token := fixture.signIAPToken(t, "analyst@google.com")

	reqBody := []byte(`{"message":"Attempt unauthenticated fallback","action_id":"open_intake"}`)
	req := httptest.NewRequest(http.MethodPost, "/api/v1/a2ui/chat", bytes.NewReader(reqBody))
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("x-goog-iap-jwt-assertion", token)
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

func TestJumpToPhaseAndNarrativeStrategyA2UIV1(t *testing.T) {
	fixture := newTestIAPFixture(t)
	cfg := config.LoadConfig()
	cfg.IAPAudiences = []string{fixture.audience}
	router := SetupRouter(&RouterDependencies{Config: cfg, IAPVerifier: fixture.verifier})
	token := fixture.signIAPToken(t, "analyst@google.com")

	// Verify jump_to_phase returns A2UI 1.0 messages and correct phase routing for all 7 phases
	expectedModels := map[int]string{
		1: "gemini-4-neon",
		2: "gemini-4-neon",
		3: "gemini-4-hydrogen",
		4: "gemini-4-hydrogen",
		5: "gemini-4-neon",
		6: "gemini-4-carbon",
		7: "gemini-4-hydrogen",
	}
	for phase := 1; phase <= 7; phase++ {
		body, _ := json.Marshal(map[string]interface{}{
			"version": "1.0",
			"userAction": map[string]interface{}{
				"name":      "jump_to_phase",
				"surfaceId": "journey_stepper",
				"context":   map[string]interface{}{"target_phase": phase},
			},
		})
		req := httptest.NewRequest(http.MethodPost, "/api/v1/a2ui/v1/action", bytes.NewReader(body))
		req.Header.Set("Content-Type", "application/json")
		req.Header.Set("x-goog-iap-jwt-assertion", token)
		w := httptest.NewRecorder()
		router.ServeHTTP(w, req)

		if w.Code != http.StatusOK {
			t.Fatalf("phase %d: expected 200, got %d (%s)", phase, w.Code, w.Body.String())
		}
		var resp map[string]interface{}
		if err := json.Unmarshal(w.Body.Bytes(), &resp); err != nil {
			t.Fatalf("phase %d: invalid json: %v", phase, err)
		}
		v1Msgs, _ := resp["a2ui_v1_messages"].([]interface{})
		if len(v1Msgs) < 2 {
			t.Fatalf("phase %d: expected >= 2 A2UI 1.0 messages, got %d", phase, len(v1Msgs))
		}
		mr, _ := resp["model_routing"].(map[string]interface{})
		if mr["primary_model"] != expectedModels[phase] {
			t.Errorf("phase %d: expected model %s, got %v", phase, expectedModels[phase], mr["primary_model"])
		}
		if phase == 7 && strings.Contains(strings.ToLower(resp["response_text"].(string)), "master") {
			t.Errorf("phase 7 response must use inclusive terminology ('Primary'), got: %s", resp["response_text"])
		}
	}

	// Out-of-bounds target_phase values must clamp safely to 1..7
	for _, badPhase := range []interface{}{-5, 99, "invalid"} {
		body, _ := json.Marshal(map[string]interface{}{
			"message":      "Jump phase clamp check",
			"action_id":    "jump_to_phase",
			"context_data": map[string]interface{}{"target_phase": badPhase},
		})
		req := httptest.NewRequest(http.MethodPost, "/api/v1/a2ui/chat", bytes.NewReader(body))
		req.Header.Set("Content-Type", "application/json")
		req.Header.Set("x-goog-iap-jwt-assertion", token)
		w := httptest.NewRecorder()
		router.ServeHTTP(w, req)
		if w.Code != http.StatusOK {
			t.Fatalf("badPhase %v: expected 200, got %d", badPhase, w.Code)
		}
		var resp map[string]interface{}
		_ = json.Unmarshal(w.Body.Bytes(), &resp)
		v1Msgs, _ := resp["a2ui_v1_messages"].([]interface{})
		if len(v1Msgs) < 2 {
			t.Fatalf("badPhase %v: expected >= 2 A2UI 1.0 messages, got %d", badPhase, len(v1Msgs))
		}
	}

	// invoke_narrative_strategy must return A2UI 1.0 messages including a Table component
	nsBody, _ := json.Marshal(map[string]interface{}{
		"version": "1.0",
		"userAction": map[string]interface{}{
			"name":      "invoke_narrative_strategy",
			"surfaceId": "phase2_routing",
			"context":   map[string]interface{}{"report_name": "Gartner DevSecOps MQ 2026"},
		},
	})
	nsReq := httptest.NewRequest(http.MethodPost, "/api/v1/a2ui/v1/action", bytes.NewReader(nsBody))
	nsReq.Header.Set("Content-Type", "application/json")
	nsReq.Header.Set("x-goog-iap-jwt-assertion", token)
	nsW := httptest.NewRecorder()
	router.ServeHTTP(nsW, nsReq)
	if nsW.Code != http.StatusOK {
		t.Fatalf("invoke_narrative_strategy: expected 200, got %d", nsW.Code)
	}
	var nsResp map[string]interface{}
	_ = json.Unmarshal(nsW.Body.Bytes(), &nsResp)
	nsMsgs, _ := nsResp["a2ui_v1_messages"].([]interface{})
	if len(nsMsgs) < 2 {
		t.Fatalf("invoke_narrative_strategy: expected >= 2 A2UI 1.0 messages, got %d", len(nsMsgs))
	}
	if !strings.Contains(nsW.Body.String(), `"component":"Table"`) {
		t.Errorf("invoke_narrative_strategy: expected compiled Table component in A2UI 1.0 payload")
	}

	// Ad-hoc open-ended chat should return substantive AgentEngine synthesis instead of static echo
	chatBody := []byte(`{"message":"How does Google Cloud enforce SLSA Level 3 attestation in Cloud Build pipelines?"}`)
	chatReq := httptest.NewRequest(http.MethodPost, "/api/v1/a2ui/chat", bytes.NewReader(chatBody))
	chatReq.Header.Set("Content-Type", "application/json")
	chatReq.Header.Set("x-goog-iap-jwt-assertion", token)
	chatW := httptest.NewRecorder()
	router.ServeHTTP(chatW, chatReq)
	if chatW.Code != http.StatusOK {
		t.Fatalf("ad-hoc chat: expected 200, got %d", chatW.Code)
	}
	if strings.Contains(chatW.Body.String(), "has processed your evaluation query regarding") {
		t.Errorf("ad-hoc chat returned legacy static echo instead of AgentEngine synthesis: %s", chatW.Body.String())
	}
	if !strings.Contains(chatW.Body.String(), "Executive Technical Response") {
		t.Errorf("ad-hoc chat expected structured technical synthesis from AgentEngine, got: %s", chatW.Body.String())
	}
}
