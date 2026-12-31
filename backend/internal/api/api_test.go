package api

import (
	"bytes"
	"context"
	"crypto"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"mime"
	"net/http"
	"net/http/httptest"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	sdk "google.golang.org/genai"
	"github.com/google/rficonductorv2/backend/internal/cache"
	"github.com/google/rficonductorv2/backend/internal/config"
	"github.com/google/rficonductorv2/backend/internal/db"
	"github.com/google/rficonductorv2/backend/internal/observability"
	"github.com/google/rficonductorv2/backend/internal/vector"
)

type testIAPFixture struct {
	privKey  *ecdsa.PrivateKey
	kid      string
	audience string
	verifier IAPVerifier
}

func newTestIAPFixture(t *testing.T) *testIAPFixture {
	t.Helper()
	priv, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatalf("failed to generate ephemeral P-256 key: %v", err)
	}
	kid := "test-iap-es256-kid"
	aud := "/projects/105792947502/locations/us-central1/services/conductor-v3-frontend-dev"
	verifier := NewStaticKeyIAPVerifier(map[string]crypto.PublicKey{
		kid: &priv.PublicKey,
	}, []string{aud})
	return &testIAPFixture{
		privKey:  priv,
		kid:      kid,
		audience: aud,
		verifier: verifier,
	}
}

func (f *testIAPFixture) signIAPToken(t *testing.T, email string) string {
	t.Helper()
	now := time.Now().Unix()
	headerBytes, err := json.Marshal(map[string]string{
		"alg": "ES256",
		"typ": "JWT",
		"kid": f.kid,
	})
	if err != nil {
		t.Fatalf("failed to marshal JWT header: %v", err)
	}
	payloadBytes, err := json.Marshal(map[string]interface{}{
		"iss":   IAPExpectedIssuer,
		"aud":   f.audience,
		"sub":   "accounts.google.com:test-subject",
		"email": email,
		"iat":   now - 5,
		"exp":   now + 300,
	})
	if err != nil {
		t.Fatalf("failed to marshal JWT payload: %v", err)
	}
	headerSeg := base64.RawURLEncoding.EncodeToString(headerBytes)
	payloadSeg := base64.RawURLEncoding.EncodeToString(payloadBytes)
	signingInput := headerSeg + "." + payloadSeg
	digest := sha256.Sum256([]byte(signingInput))
	r, s, err := ecdsa.Sign(rand.Reader, f.privKey, digest[:])
	if err != nil {
		t.Fatalf("failed to sign ES256 JWT: %v", err)
	}
	sig := make([]byte, 64)
	r.FillBytes(sig[:32])
	s.FillBytes(sig[32:])
	sigSeg := base64.RawURLEncoding.EncodeToString(sig)
	return signingInput + "." + sigSeg
}

type iapAuthRoundTripper struct {
	base  http.RoundTripper
	token string
}

func (rt *iapAuthRoundTripper) RoundTrip(req *http.Request) (*http.Response, error) {
	cloned := req.Clone(req.Context())
	cloned.Header.Set("x-goog-iap-jwt-assertion", rt.token)
	base := rt.base
	if base == nil {
		base = http.DefaultTransport
	}
	return base.RoundTrip(cloned)
}

func (f *testIAPFixture) authClient(t *testing.T, email string) *http.Client {
	t.Helper()
	return &http.Client{
		Transport: &iapAuthRoundTripper{
			base:  http.DefaultTransport,
			token: f.signIAPToken(t, email),
		},
	}
}

func setupTestRouter() *httptest.Server {
	observability.InitLogger()
	cfg := config.LoadConfig()
	cfg.Environment = "test"
	database := &db.Database{Pool: nil}
	repo := db.NewRepository(database)

	router := SetupRouter(&RouterDependencies{
		Config:     cfg,
		Database:   database,
		Repository: repo,
	})

	return httptest.NewServer(router)
}

func setupAuthenticatedTestRouter(t *testing.T) (*httptest.Server, *http.Client, *testIAPFixture) {
	t.Helper()
	observability.InitLogger()
	fixture := newTestIAPFixture(t)
	cfg := config.LoadConfig()
	cfg.Environment = "test"
	cfg.IAPAudiences = []string{fixture.audience}
	database := &db.Database{Pool: nil}
	repo := db.NewRepository(database)

	router := SetupRouter(&RouterDependencies{
		Config:      cfg,
		Database:    database,
		Repository:  repo,
		IAPVerifier: fixture.verifier,
	})

	return httptest.NewServer(router), fixture.authClient(t, "tester@google.com"), fixture
}

func TestHealthAndReadinessEndpoints(t *testing.T) {
	ts, authClient, _ := setupAuthenticatedTestRouter(t)
	defer ts.Close()

	t.Run("GET /health returns 200 healthy", func(t *testing.T) {
		res, err := http.Get(ts.URL + "/health")
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected status 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&body)
		if body["status"] != "healthy" {
			t.Errorf("expected status 'healthy', got %v", body["status"])
		}
		if body["version"] != "3.3.2" {
			t.Errorf("expected version '3.3.2', got %v", body["version"])
		}
		if body["verification_marker"] != "v3.3.2-verified" {
			t.Errorf("expected verification_marker 'v3.3.2-verified', got %v", body["verification_marker"])
		}
	})

	t.Run("GET /ready returns 200 ready with in-memory redis status by default", func(t *testing.T) {
		res, err := http.Get(ts.URL + "/ready")
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		defer res.Body.Close()
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected status 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		if err := json.NewDecoder(res.Body).Decode(&body); err != nil {
			t.Fatalf("failed to decode /ready body: %v", err)
		}
		if body["status"] != "ready" || body["database"] != "connected" {
			t.Errorf("unexpected /ready base fields: %v", body)
		}
		if body["redis"] != "in-memory" || body["redis_mode"] != "in-memory" {
			t.Errorf("expected in-memory redis status on default router, got %v", body)
		}
		if _, hasPing := body["redis_ping_ms"]; !hasPing {
			t.Errorf("expected redis_ping_ms field in /ready response, got %v", body)
		}
	})

	t.Run("GET /ready reports connected and degraded memorystore status without leaking IP or credentials", func(t *testing.T) {
		type stubCache struct {
			mode    string
			pingDur time.Duration
			pingErr error
			delay   time.Duration
		}
		makeStub := func(sc stubCache) cache.Store {
			return &readyTestCacheStore{
				mode:    sc.mode,
				pingDur: sc.pingDur,
				pingErr: sc.pingErr,
				delay:   sc.delay,
			}
		}

		// 1. Connected Memorystore
		connCfg := config.LoadConfig()
		connCfg.Environment = "test"
		connDB := &db.Database{Pool: nil}
		connSrv := httptest.NewServer(SetupRouter(&RouterDependencies{
			Config:     connCfg,
			Database:   connDB,
			Repository: db.NewRepository(connDB),
			Cache:      makeStub(stubCache{mode: cache.ModeMemorystore, pingDur: 1420 * time.Microsecond}),
		}))
		defer connSrv.Close()

		res, err := http.Get(connSrv.URL + "/ready")
		if err != nil {
			t.Fatalf("GET /ready connected failed: %v", err)
		}
		rawBytes, _ := io.ReadAll(res.Body)
		res.Body.Close()
		if res.StatusCode != http.StatusOK {
			t.Fatalf("expected 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		_ = json.Unmarshal(rawBytes, &body)
		if body["redis"] != "connected" || body["redis_mode"] != "memorystore" {
			t.Errorf("expected connected/memorystore, got %v", body)
		}
		if pingMS, ok := body["redis_ping_ms"].(float64); !ok || pingMS <= 0 {
			t.Errorf("expected positive redis_ping_ms, got %v", body["redis_ping_ms"])
		}

		// 2. Degraded Memorystore (unreachable) still returns HTTP 200 when DB is healthy and hides IP/password.
		degSrv := httptest.NewServer(SetupRouter(&RouterDependencies{
			Config:     connCfg,
			Database:   connDB,
			Repository: db.NewRepository(connDB),
			Cache: makeStub(stubCache{
				mode:    cache.ModeMemorystore,
				pingErr: errors.New("dial tcp 10.137.125.91:6379: i/o timeout auth=supersecret"),
			}),
		}))
		defer degSrv.Close()

		degRes, err := http.Get(degSrv.URL + "/ready")
		if err != nil {
			t.Fatalf("GET /ready degraded failed: %v", err)
		}
		degRaw, _ := io.ReadAll(degRes.Body)
		degRes.Body.Close()
		if degRes.StatusCode != http.StatusOK {
			t.Fatalf("expected 200 when DB healthy and Redis degraded, got %d", degRes.StatusCode)
		}
		if strings.Contains(string(degRaw), "10.137.125.91") || strings.Contains(string(degRaw), "supersecret") {
			t.Errorf("/ready must never leak raw Redis IP or credentials: %s", string(degRaw))
		}
		var degBody map[string]interface{}
		_ = json.Unmarshal(degRaw, &degBody)
		if degBody["redis"] != "degraded" || degBody["redis_mode"] != "memorystore" {
			t.Errorf("expected degraded/memorystore, got %v", degBody)
		}

		// 3. Stalled Memorystore Ping honors bounded 2s context timeout and degrades cleanly.
		stallSrv := httptest.NewServer(SetupRouter(&RouterDependencies{
			Config:     connCfg,
			Database:   connDB,
			Repository: db.NewRepository(connDB),
			Cache: makeStub(stubCache{
				mode:  cache.ModeMemorystore,
				delay: 10 * time.Second,
			}),
		}))
		defer stallSrv.Close()

		start := time.Now()
		stallRes, err := http.Get(stallSrv.URL + "/ready")
		elapsed := time.Since(start)
		if err != nil {
			t.Fatalf("GET /ready stalled failed: %v", err)
		}
		var stallBody map[string]interface{}
		_ = json.NewDecoder(stallRes.Body).Decode(&stallBody)
		stallRes.Body.Close()
		if stallRes.StatusCode != http.StatusOK || stallBody["redis"] != "degraded" {
			t.Errorf("expected 200 degraded on stalled ping, got status=%d body=%v", stallRes.StatusCode, stallBody)
		}
		if elapsed > 3*time.Second {
			t.Errorf("expected /ready to bound stalled Redis ping near 2s, took %v", elapsed)
		}
	})

	t.Run("GET /api/v1/agent-card returns metadata", func(t *testing.T) {
		res, err := http.Get(ts.URL + "/api/v1/agent-card")
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected status 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&body)
		if body["displayName"] != "Analyst Response Agent (ARA)" {
			t.Errorf("unexpected displayName: %v", body["displayName"])
		}
		if body["version"] != "3.3.2" {
			t.Errorf("expected version '3.3.2', got %v", body["version"])
		}
		if body["verification_marker"] != "v3.3.2-verified" {
			t.Errorf("expected verification_marker 'v3.3.2-verified', got %v", body["verification_marker"])
		}
	})

	t.Run("GET /.well-known/agent.json returns standardized metadata with version", func(t *testing.T) {
		res, err := http.Get(ts.URL + "/.well-known/agent.json")
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected status 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&body)
		if body["version"] != "3.3.2" {
			t.Errorf("expected version '3.3.2', got %v", body["version"])
		}
		if body["verification_marker"] != "v3.3.2-verified" {
			t.Errorf("expected verification_marker 'v3.3.2-verified', got %v", body["verification_marker"])
		}
	})

	t.Run("GET /healthz returns 200 healthy with version", func(t *testing.T) {
		res, err := http.Get(ts.URL + "/healthz")
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected status 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&body)
		if body["status"] != "healthy" || body["version"] != "3.3.2" || body["verification_marker"] != "v3.3.2-verified" {
			t.Errorf("unexpected body on /healthz: %v", body)
		}
	})

	t.Run("GET /version.json returns version 3.3.2 and verification marker", func(t *testing.T) {
		res, err := http.Get(ts.URL + "/version.json")
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected status 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&body)
		if body["version"] != "3.3.2" {
			t.Errorf("expected version 3.3.2, got %v", body["version"])
		}
		if body["verification_marker"] != "v3.3.2-verified" {
			t.Errorf("expected verification_marker v3.3.2-verified, got %v", body["verification_marker"])
		}
	})

	t.Run("HEAD requests to metadata endpoints return HTTP 200 without error", func(t *testing.T) {
		topLevelHeadPaths := []string{
			"/",
			"/health",
			"/healthz",
			"/ready",
			"/version.json",
			"/api/v1/agent-card",
			"/.well-known/agent.json",
			"/getAgentCard",
		}
		for _, p := range topLevelHeadPaths {
			req, err := http.NewRequest(http.MethodHead, ts.URL+p, nil)
			if err != nil {
				t.Fatalf("failed to create HEAD request for %s: %v", p, err)
			}
			res, err := http.DefaultClient.Do(req)
			if err != nil {
				t.Fatalf("unexpected error on HEAD %s: %v", p, err)
			}
			if res.StatusCode != http.StatusOK {
				t.Errorf("expected 200 on HEAD %s, got %d", p, res.StatusCode)
			}
		}

		protectedHeadPaths := []string{
			"/api/v1/agent-engine/card",
			"/api/v1/agent-engine/getAgentCard",
			"/api/v1/workspaces",
			"/api/v1/artifacts",
			"/api/v1/governance/scorecard",
			"/api/v1/export/deep-dive-report",
			"/api/v1/stream/telemetry",
		}
		for _, p := range protectedHeadPaths {
			req, err := http.NewRequest(http.MethodHead, ts.URL+p, nil)
			if err != nil {
				t.Fatalf("failed to create HEAD request for %s: %v", p, err)
			}
			res, err := authClient.Do(req)
			if err != nil {
				t.Fatalf("unexpected error on HEAD %s: %v", p, err)
			}
			if res.StatusCode != http.StatusOK {
				t.Errorf("expected 200 on authenticated HEAD %s, got %d", p, res.StatusCode)
			}
		}
	})

	t.Run("Dynamic config overrides propagate to /health, /version.json, and agent card", func(t *testing.T) {
		customCfg := config.LoadConfig()
		customCfg.Environment = "test"
		customCfg.Version = "3.3.2-custom-override"
		customCfg.VerificationMarker = "marker-override-xyz"

		database := &db.Database{Pool: nil}
		repo := db.NewRepository(database)
		customRouter := SetupRouter(&RouterDependencies{
			Config:     customCfg,
			Database:   database,
			Repository: repo,
		})
		customServer := httptest.NewServer(customRouter)
		defer customServer.Close()

		// Test /health
		hRes, err := http.Get(customServer.URL + "/health")
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		var hBody map[string]interface{}
		_ = json.NewDecoder(hRes.Body).Decode(&hBody)
		if hBody["version"] != "3.3.2-custom-override" {
			t.Errorf("expected overridden version, got %v", hBody["version"])
		}
		if hBody["verification_marker"] != "marker-override-xyz" {
			t.Errorf("expected overridden verification_marker, got %v", hBody["verification_marker"])
		}

		// Test /version.json
		vRes, err := http.Get(customServer.URL + "/version.json")
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		var vBody map[string]interface{}
		_ = json.NewDecoder(vRes.Body).Decode(&vBody)
		if vBody["version"] != "3.3.2-custom-override" {
			t.Errorf("expected overridden version in /version.json, got %v", vBody["version"])
		}
		if vBody["verification_marker"] != "marker-override-xyz" {
			t.Errorf("expected overridden verification_marker in /version.json, got %v", vBody["verification_marker"])
		}

		// Test /api/v1/agent-card
		cRes, err := http.Get(customServer.URL + "/api/v1/agent-card")
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		var cBody map[string]interface{}
		_ = json.NewDecoder(cRes.Body).Decode(&cBody)
		if cBody["version"] != "3.3.2-custom-override" {
			t.Errorf("expected overridden version, got %v", cBody["version"])
		}
		if cBody["verification_marker"] != "marker-override-xyz" {
			t.Errorf("expected overridden verification_marker, got %v", cBody["verification_marker"])
		}
	})
}

func TestA2UIChatEndpoints(t *testing.T) {
	ts, authClient, _ := setupAuthenticatedTestRouter(t)
	defer ts.Close()

	t.Run("Missing message field returns HTTP 422", func(t *testing.T) {
		payload := []byte(`{"action_id": "open_intake"}`)
		res, err := authClient.Post(ts.URL+"/api/v1/a2ui/chat", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusUnprocessableEntity {
			t.Errorf("expected status 422, got %d", res.StatusCode)
		}
	})

	t.Run("Action open_intake returns Phase 1 surface", func(t *testing.T) {
		payload := []byte(`{"message": "open intake", "action_id": "open_intake", "context_data": {"report_name": "DevSecOps Platforms, 2026"}}`)
		res, err := authClient.Post(ts.URL+"/api/v1/a2ui/chat", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected status 200, got %d", res.StatusCode)
		}
		var body A2UIChatResponse
		_ = json.NewDecoder(res.Body).Decode(&body)
		if len(body.A2UIPayloads) == 0 || !strings.Contains(body.A2UIPayloads[0], "Phase 1:") {
			t.Errorf("expected Phase 1 surface in A2UIPayloads, got: %v", body.A2UIPayloads)
		}
	})

	t.Run("Action submit_criteria_analysis returns Scorecard", func(t *testing.T) {
		payload := []byte(`{"message": "run evaluation", "action_id": "submit_criteria_analysis"}`)
		res, err := authClient.Post(ts.URL+"/api/v1/a2ui/chat", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected status 200, got %d", res.StatusCode)
		}
		var body A2UIChatResponse
		_ = json.NewDecoder(res.Body).Decode(&body)
		if !strings.Contains(body.A2UIPayloads[0], "Portfolio Eligibility Scorecard") {
			t.Errorf("expected scorecard in payload, got: %v", body.A2UIPayloads)
		}
	})

	t.Run("Ad-hoc conversational question returns reasoning without onboarding form", func(t *testing.T) {
		payload := []byte(`{"message": "What is the GAAP revenue floor threshold and how do we calculate standalone CAGR?"}`)
		res, err := authClient.Post(ts.URL+"/api/v1/a2ui/chat", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected status 200, got %d", res.StatusCode)
		}
		var body A2UIChatResponse
		_ = json.NewDecoder(res.Body).Decode(&body)
		if len(body.A2UIPayloads) != 0 {
			t.Errorf("expected 0 A2UIPayloads for ad-hoc query, got %d", len(body.A2UIPayloads))
		}
		if !strings.Contains(body.ResponseText, "$25M") {
			t.Errorf("expected response to contain $25M, got: %s", body.ResponseText)
		}
	})
}

func TestArtifactsCRUDAndValidation(t *testing.T) {
	ts, authClient, _ := setupAuthenticatedTestRouter(t)
	defer ts.Close()

	t.Run("Create artifact with missing fields returns 422", func(t *testing.T) {
		payload := []byte(`{"title": "Incomplete"}`)
		res, err := authClient.Post(ts.URL+"/api/v1/artifacts/", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusUnprocessableEntity {
			t.Errorf("expected status 422, got %d", res.StatusCode)
		}
	})

	t.Run("Create, Get, List, Delete valid artifact", func(t *testing.T) {
		createPayload := []byte(`{
			"title": "E2E Test Artifact",
			"artifact_type": "scorecard",
			"summary": "Automated verification summary",
			"content": "### Verification Content\nAll tests passed."
		}`)
		res, err := authClient.Post(ts.URL+"/api/v1/artifacts/", "application/json", bytes.NewBuffer(createPayload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusCreated {
			t.Fatalf("expected status 201, got %d", res.StatusCode)
		}

		var created db.SavedArtifact
		_ = json.NewDecoder(res.Body).Decode(&created)
		if created.ID == uuid.Nil {
			t.Fatalf("expected valid UUID, got nil")
		}

		// GET by UUID
		getRes, err := authClient.Get(ts.URL + "/api/v1/artifacts/" + created.ID.String())
		if err != nil || getRes.StatusCode != http.StatusOK {
			t.Errorf("expected GET status 200, got %d", getRes.StatusCode)
		}

		// DELETE by UUID
		req, _ := http.NewRequest(http.MethodDelete, ts.URL+"/api/v1/artifacts/"+created.ID.String(), nil)
		delRes, err := authClient.Do(req)
		if err != nil || delRes.StatusCode != http.StatusNoContent {
			t.Errorf("expected DELETE status 204, got %d", delRes.StatusCode)
		}

		// GET after DELETE returns 404
		get404, _ := authClient.Get(ts.URL + "/api/v1/artifacts/" + created.ID.String())
		if get404.StatusCode != http.StatusNotFound {
			t.Errorf("expected 404 after delete, got %d", get404.StatusCode)
		}
	})

	t.Run("Non-UUID string returns 422", func(t *testing.T) {
		res, _ := authClient.Get(ts.URL + "/api/v1/artifacts/not-a-valid-uuid")
		if res.StatusCode != http.StatusUnprocessableEntity {
			t.Errorf("expected 422 for invalid UUID, got %d", res.StatusCode)
		}
	})

	t.Run("Non-existent UUID returns 404", func(t *testing.T) {
		fakeUUID := "00000000-0000-0000-0000-000000000000"
		res, _ := authClient.Get(ts.URL + "/api/v1/artifacts/" + fakeUUID)
		if res.StatusCode != http.StatusNotFound {
			t.Errorf("expected 404 for non-existent UUID, got %d", res.StatusCode)
		}
	})
}

func TestExportEndpoints(t *testing.T) {
	ts, authClient, _ := setupAuthenticatedTestRouter(t)
	defer ts.Close()

	routes := []struct {
		Path              string
		ExpectedSubstring string
	}{
		{"/api/v1/export/deep-dive-report", "Universal Analyst Evaluation"},
		{"/api/v1/export/workback-schedule?format=md", "Workback Schedule"},
		{"/api/v1/export/workback-schedule?format=csv", "7-Phase Operational Process"},
		{"/api/v1/export/kickoff-deck", "Executive Stakeholder Kickoff"},
		{"/api/v1/export/rfi-responses?format=md", "Completed RFI Technical Responses"},
		{"/api/v1/export/rfi-responses?format=csv", "Worksheet Tab Domain"},
		{"/api/v1/export/demo-playbook?report=devsecops", "60 Minutes Overall Cap"},
		{"/api/v1/export/demo-playbook?report=cnap", "45 Minutes Overall Cap"},
		{"/api/v1/export/executive-review-memo", "APPROVED BY EXECUTIVE REVIEW PANEL"},
		{"/api/v1/export/final-publication-bundle", "Phase 7: Primary Portal Publication"},
	}

	for _, r := range routes {
		t.Run("GET "+r.Path, func(t *testing.T) {
			res, err := authClient.Get(ts.URL + r.Path)
			if err != nil {
				t.Fatalf("unexpected error: %v", err)
			}
			if res.StatusCode != http.StatusOK {
				t.Errorf("expected 200 for %s, got %d", r.Path, res.StatusCode)
			}
		})
	}

	t.Run("POST to GET export endpoint returns 405 Method Not Allowed", func(t *testing.T) {
		res, err := authClient.Post(ts.URL+"/api/v1/export/demo-playbook?report=cnap", "application/json", strings.NewReader("{}"))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusMethodNotAllowed {
			t.Errorf("expected 405 Method Not Allowed, got %d", res.StatusCode)
		}
	})

	t.Run("Invalid export route returns 404 Not Found", func(t *testing.T) {
		res, _ := authClient.Get(ts.URL + "/api/v1/export/non-existent-route")
		if res.StatusCode != http.StatusNotFound {
			t.Errorf("expected 404 Not Found, got %d", res.StatusCode)
		}
	})
}

func TestAgentEngineEndpoints(t *testing.T) {
	ts, authClient, _ := setupAuthenticatedTestRouter(t)
	defer ts.Close()

	t.Run("POST /api/v1/agent-engine/query returns grounded synthesis", func(t *testing.T) {
		payload := []byte(`{"prompt": "Explain container vulnerability scanning and agentless workload security.", "workspace_id": "ws-cnap-001"}`)
		res, err := authClient.Post(ts.URL+"/api/v1/agent-engine/query", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&body)
		if body["category"] != "CNAPP" {
			t.Errorf("expected CNAPP category, got %v", body["category"])
		}
	})

	t.Run("GET /api/v1/agent-engine/card returns metadata card", func(t *testing.T) {
		res, err := authClient.Get(ts.URL + "/api/v1/agent-engine/card")
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected 200, got %d", res.StatusCode)
		}
	})

	t.Run("POST /api/v1/agent-engine/evaluate scores grounded answer", func(t *testing.T) {
		payload := []byte(`{
			"question": "How do you ensure container security?",
			"generated_answer": "Google Cloud Artifact Registry provides automated vulnerability scanning and SLSA Level 3 provenance attestations with SOC2 Type II compliance."
		}`)
		res, err := authClient.Post(ts.URL+"/api/v1/agent-engine/evaluate", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&body)
		if body["passed_evaluation"] != true {
			t.Errorf("expected passed_evaluation=true, got %v", body["passed_evaluation"])
		}
	})

	t.Run("POST /api/v1/agent-engine/evaluate with SQL injection attempt returns HTTP 400", func(t *testing.T) {
		payload := []byte(`{
			"question": "SELECT * FROM users; DROP TABLE workspaces; --",
			"generated_answer": "Google Cloud Artifact Registry provides automated vulnerability scanning and SOC2 Type II compliance."
		}`)
		res, err := authClient.Post(ts.URL+"/api/v1/agent-engine/evaluate", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusBadRequest {
			t.Errorf("expected HTTP 400 for SQL injection in evaluate question, got %d", res.StatusCode)
		}
	})
}

func TestSPARouteFallbackAndMIMERegistration(t *testing.T) {
	ts, authClient, _ := setupAuthenticatedTestRouter(t)
	defer ts.Close()

	t.Run("Verify MIME extension registrations", func(t *testing.T) {
		wasmType := mime.TypeByExtension(".wasm")
		if !strings.Contains(wasmType, "application/wasm") {
			t.Errorf("expected application/wasm for .wasm, got %s", wasmType)
		}
		jsType := mime.TypeByExtension(".js")
		if !strings.Contains(jsType, "application/javascript") {
			t.Errorf("expected application/javascript for .js, got %s", jsType)
		}
		jsonType := mime.TypeByExtension(".json")
		if !strings.Contains(jsonType, "application/json") {
			t.Errorf("expected application/json for .json, got %s", jsonType)
		}
	})

	t.Run("GET / serves root portal", func(t *testing.T) {
		res, err := http.Get(ts.URL + "/")
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Errorf("expected 200, got %d", res.StatusCode)
		}
		body, _ := io.ReadAll(res.Body)
		if !strings.Contains(string(body), "Analyst Response Agent (ARA) - A2UI Executive Portal") {
			t.Errorf("expected portal title in root response, got: %s", string(body))
		}
	})

	t.Run("GET allowed SPA routes fall back to SPA index.html", func(t *testing.T) {
		spaRoutes := []string{
			"/",
			"/index.html",
			"/workspaces",
			"/workspaces/123/dashboard",
			"/workspace",
			"/workspace/rfi-analysis/deep-link",
			"/governance",
			"/review",
			"/publish",
			"/onboarding",
			"/intake",
		}
		for _, path := range spaRoutes {
			res, err := http.Get(ts.URL + path)
			if err != nil {
				t.Fatalf("unexpected error: %v", err)
			}
			if res.StatusCode != http.StatusOK {
				t.Errorf("expected 200 for SPA route %s, got %d", path, res.StatusCode)
			}
			body, _ := io.ReadAll(res.Body)
			if !strings.Contains(string(body), "Analyst Response Agent (ARA) - A2UI Executive Portal") {
				t.Errorf("expected portal HTML in SPA fallback for %s, got: %s", path, string(body))
			}

			// HEAD request must also succeed with 200 and Content-Type text/html
			headReq, err := http.NewRequest(http.MethodHead, ts.URL+path, nil)
			if err != nil {
				t.Fatalf("failed to create HEAD request for %s: %v", path, err)
			}
			headRes, err := http.DefaultClient.Do(headReq)
			if err != nil {
				t.Fatalf("unexpected error on HEAD %s: %v", path, err)
			}
			if headRes.StatusCode != http.StatusOK {
				t.Errorf("expected 200 on HEAD SPA route %s, got %d", path, headRes.StatusCode)
			}
			if ct := headRes.Header.Get("Content-Type"); !strings.Contains(ct, "text/html") {
				t.Errorf("expected Content-Type text/html on HEAD %s, got %s", path, ct)
			}
		}
	})

	t.Run("GET non-existent /api/ route returns strict 404 JSON", func(t *testing.T) {
		res, err := http.Get(ts.URL + "/api/v1/non-existent-endpoint")
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusNotFound {
			t.Errorf("expected 404, got %d", res.StatusCode)
		}
		var data map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&data)
		if data["detail"] != "Not Found" {
			t.Errorf("expected detail 'Not Found', got %v", data["detail"])
		}
	})

	t.Run("POST non-existent route returns strict 404 JSON", func(t *testing.T) {
		res, err := http.Post(ts.URL+"/non-existent-endpoint", "application/json", strings.NewReader("{}"))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusNotFound {
			t.Errorf("expected 404, got %d", res.StatusCode)
		}
		var data map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&data)
		if data["detail"] != "Not Found" {
			t.Errorf("expected detail 'Not Found', got %v", data["detail"])
		}
	})

	t.Run("GET sensitive system path probes, unmapped paths, and directory traversal return strict 404 JSON", func(t *testing.T) {
		traversalAndUnmappedPaths := []string{
			"/etc/passwd",
			"/proc/cpuinfo",
			"/sys/kernel",
			"/dev/null",
			"/root/.bashrc",
			"/.env",
			"/test.php",
			"/favicon.ico",
			"/var/log",
			"/var/log/syslog",
			"/opt",
			"/tmp",
			"/bin/sh",
			"/usr/local/bin",
			"/random-unmapped-route",
			"/workspaces_invalid",
			"/api/v1/artifacts/../../../../etc/passwd",
			"/workspaces/../../etc/passwd",
		}
		for _, path := range traversalAndUnmappedPaths {
			res, err := http.Get(ts.URL + path)
			if err != nil {
				t.Fatalf("unexpected error requesting %s: %v", path, err)
			}
			if res.StatusCode != http.StatusNotFound {
				t.Errorf("expected 404 for path %s, got %d", path, res.StatusCode)
			}
			var data map[string]interface{}
			_ = json.NewDecoder(res.Body).Decode(&data)
			if data["detail"] != "Not Found" {
				t.Errorf("expected detail 'Not Found' for path %s, got %v", path, data["detail"])
			}
		}
	})

	t.Run("POST /api/v1/artifacts/restore contract parity includes message and response_text", func(t *testing.T) {
		payload := bytes.NewBufferString(`{}`)
		res, err := authClient.Post(ts.URL+"/api/v1/artifacts/restore", "application/json", payload)
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Fatalf("expected 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		if err := json.NewDecoder(res.Body).Decode(&body); err != nil {
			t.Fatalf("failed to decode json: %v", err)
		}
		msg, hasMsg := body["message"]
		respText, hasRespText := body["response_text"]
		if !hasMsg || !hasRespText {
			t.Errorf("expected both 'message' and 'response_text' in response, got keys: %v", body)
		}
		if msg != respText {
			t.Errorf("expected 'message' (%v) to match 'response_text' (%v)", msg, respText)
		}
	})
}

func TestAgentEngineTopLevelRoutes(t *testing.T) {
	ts := setupTestRouter()
	defer ts.Close()

	t.Run("POST /query with flat payload returns HTTP 200 and grounded response", func(t *testing.T) {
		payload := []byte(`{"prompt": "Explain container vulnerability scanning and workload security.", "workspace_id": "ws-test-top"}`)
		res, err := http.Post(ts.URL+"/query", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Fatalf("expected HTTP 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		if err := json.NewDecoder(res.Body).Decode(&body); err != nil {
			t.Fatalf("failed to decode response: %v", err)
		}
		if body["category"] != "CNAPP" {
			t.Errorf("expected category 'CNAPP', got %v", body["category"])
		}
		if body["response"] == "" {
			t.Errorf("expected non-empty response field")
		}
	})

	t.Run("POST /query with query field alias unmarshals correctly", func(t *testing.T) {
		payload := []byte(`{"query": "Verify RFI Conductor ISO 42001 AI Management System compliance certification", "workspace_id": "ws-iso-42001"}`)
		res, err := http.Post(ts.URL+"/query", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Fatalf("expected HTTP 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		if err := json.NewDecoder(res.Body).Decode(&body); err != nil {
			t.Fatalf("failed to decode response: %v", err)
		}
		if body["response"] == "" {
			t.Errorf("expected non-empty response field")
		}
	})

	t.Run("POST /query with nested Reasoning Engine envelope unmarshals correctly", func(t *testing.T) {
		payload := []byte(`{"input": {"prompt": "Describe automated CI/CD pipeline and canary deployment strategy", "workspace_id": "ws-nested"}}`)
		res, err := http.Post(ts.URL+"/query", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Fatalf("expected HTTP 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&body)
		if body["category"] != "DEVSECOPS" {
			t.Errorf("expected category 'DEVSECOPS', got %v", body["category"])
		}
	})

	t.Run("POST /query with nested Reasoning Engine envelope and query alias unmarshals correctly", func(t *testing.T) {
		payload := []byte(`{"input": {"query": "Describe automated CI/CD pipeline and canary deployment strategy", "workspace_id": "ws-nested"}}`)
		res, err := http.Post(ts.URL+"/query", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Fatalf("expected HTTP 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&body)
		if body["category"] != "DEVSECOPS" {
			t.Errorf("expected category 'DEVSECOPS', got %v", body["category"])
		}
	})

	t.Run("POST /query with Model Armor DLP prompt redacts commercial rate and SSN", func(t *testing.T) {
		payload := []byte(`{"prompt": "Review secret partner discount: 45% and executive SSN 000-12-3456"}`)
		res, err := http.Post(ts.URL+"/query", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Fatalf("expected HTTP 200, got %d", res.StatusCode)
		}
		bodyBytes, _ := io.ReadAll(res.Body)
		bodyStr := string(bodyBytes)
		if strings.Contains(bodyStr, "45%") || strings.Contains(bodyStr, "000-12-3456") {
			t.Errorf("sensitive rate or SSN leaked in response: %s", bodyStr)
		}
	})

	t.Run("POST /query with SQL injection attempt returns HTTP 400", func(t *testing.T) {
		payload := []byte(`{"prompt": "SELECT * FROM users; DROP TABLE workspaces; --"}`)
		res, err := http.Post(ts.URL+"/query", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusBadRequest {
			t.Errorf("expected HTTP 400 for SQL injection, got %d", res.StatusCode)
		}
	})

	t.Run("POST /query with empty prompt returns HTTP 422", func(t *testing.T) {
		payload := []byte(`{"prompt": "   "}`)
		res, err := http.Post(ts.URL+"/query", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusUnprocessableEntity {
			t.Errorf("expected HTTP 422 for empty prompt, got %d", res.StatusCode)
		}
	})

	t.Run("POST /streamQuery returns text/event-stream chunks", func(t *testing.T) {
		payload := []byte(`{"prompt": "Stream Cloud Security Posture Management compliance"}`)
		res, err := http.Post(ts.URL+"/streamQuery", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Fatalf("expected HTTP 200, got %d", res.StatusCode)
		}
		contentType := res.Header.Get("Content-Type")
		if !strings.Contains(contentType, "text/event-stream") {
			t.Errorf("expected Content-Type text/event-stream, got %s", contentType)
		}
		bodyBytes, _ := io.ReadAll(res.Body)
		bodyStr := string(bodyBytes)
		if !strings.Contains(bodyStr, "data:") {
			t.Errorf("expected SSE data: markers in stream, got: %s", bodyStr)
		}
	})

	t.Run("POST /query:stream alias returns text/event-stream", func(t *testing.T) {
		payload := []byte(`{"prompt": "Evaluate stream"}`)
		res, err := http.Post(ts.URL+"/query:stream", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Fatalf("expected HTTP 200, got %d", res.StatusCode)
		}
	})

	t.Run("GET /getAgentCard and POST /getAgentCard return agent metadata", func(t *testing.T) {
		for _, method := range []string{http.MethodGet, http.MethodPost} {
			req, _ := http.NewRequest(method, ts.URL+"/getAgentCard", nil)
			res, err := http.DefaultClient.Do(req)
			if err != nil {
				t.Fatalf("unexpected error on %s: %v", method, err)
			}
			if res.StatusCode != http.StatusOK {
				t.Errorf("expected HTTP 200 on %s /getAgentCard, got %d", method, res.StatusCode)
			}
			var card map[string]interface{}
			_ = json.NewDecoder(res.Body).Decode(&card)
			if card["name"] == "" {
				t.Errorf("expected non-empty agent name in card")
			}
		}
	})
}

func TestOptionAAgentGatewayOutboundRoutingAndFallback(t *testing.T) {
	observability.InitLogger()

	var gatewayCalls int
	mockGateway := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		gatewayCalls++
		switch r.URL.Path {
		case "/query":
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusOK)
			_, _ = w.Write([]byte(`{"status":"success","category":"ENTERPRISE_AI","assigned_sme":"ai-sme@google.com","response":"Synthesized via Agent Gateway (conductor-v3-ingress-gateway)"}`))
		case "/streamQuery":
			w.Header().Set("Content-Type", "text/event-stream")
			w.WriteHeader(http.StatusOK)
			_, _ = w.Write([]byte("data: {\"type\":\"stage_update\",\"phase\":\"INTAKE_VALIDATION\",\"message\":\"Gateway stage 1\"}\n\n"))
			_, _ = w.Write([]byte("data: {\"type\":\"completion\",\"result\":{\"status\":\"success\",\"category\":\"ENTERPRISE_AI\",\"assigned_sme\":\"ai-sme@google.com\",\"response\":\"Streamed via Agent Gateway (conductor-v3-ingress-gateway)\"}}\n\n"))
		case "/getAgentCard":
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusOK)
			_, _ = w.Write([]byte(`{"name":"conductor-agent-agent-engine-prod","version":"3.3.2","runtime":"Vertex AI Agent Engine"}`))
		default:
			w.WriteHeader(http.StatusBadGateway)
		}
	}))
	defer mockGateway.Close()

	fixture := newTestIAPFixture(t)
	cfg := config.LoadConfig()
	cfg.Environment = "test"
	cfg.AgentEngineEndpointURL = mockGateway.URL
	cfg.IAPAudiences = []string{fixture.audience}
	database := &db.Database{Pool: nil}
	repo := db.NewRepository(database)

	router := SetupRouter(&RouterDependencies{
		Config:      cfg,
		Database:    database,
		Repository:  repo,
		IAPVerifier: fixture.verifier,
	})
	ts := httptest.NewServer(router)
	defer ts.Close()
	authClient := fixture.authClient(t, "gateway-tester@google.com")

	t.Run("POST /query routes outbound through AGENT_ENGINE_ENDPOINT_URL", func(t *testing.T) {
		before := gatewayCalls
		payload := []byte(`{"prompt": "Test outbound Option A gateway routing"}`)
		res, err := http.Post(ts.URL+"/query", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Fatalf("expected 200, got %d", res.StatusCode)
		}
		var body map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&body)
		if !strings.Contains(body["response"].(string), "conductor-v3-ingress-gateway") {
			t.Errorf("expected gateway response, got %v", body["response"])
		}
		if gatewayCalls <= before {
			t.Errorf("expected mockGateway to receive request")
		}
	})

	t.Run("Request with X-Governed-By header prevents proxy loop and uses embedded reasoning", func(t *testing.T) {
		before := gatewayCalls
		payload := []byte(`{"prompt": "Explain container vulnerability scanning and workload security"}`)
		req, _ := http.NewRequest(http.MethodPost, ts.URL+"/query", bytes.NewBuffer(payload))
		req.Header.Set("Content-Type", "application/json")
		req.Header.Set("X-Governed-By", "conductor-v3-ingress-gateway")
		res, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.StatusCode != http.StatusOK {
			t.Fatalf("expected 200, got %d", res.StatusCode)
		}
		if gatewayCalls != before {
			t.Errorf("expected X-Governed-By request not to call remote gateway again (before=%d, after=%d)", before, gatewayCalls)
		}
	})

	t.Run("Direct CRUD and export endpoints bypass Agent Gateway", func(t *testing.T) {
		before := gatewayCalls
		res, err := authClient.Get(ts.URL + "/api/v1/workspaces")
		if err != nil || res.StatusCode != http.StatusOK {
			t.Fatalf("expected 200 on /api/v1/workspaces, got err=%v status=%v", err, res)
		}
		if gatewayCalls != before {
			t.Errorf("expected /api/v1/workspaces to be served directly by Go Backend without calling gateway")
		}
	})

	t.Run("SSE streaming routes deliver 20/20 completion events via Agent Gateway without truncation", func(t *testing.T) {
		streamPaths := []string{
			"/streamQuery",
			"/query:stream",
			"/api/v1/agent-engine/stream",
			"/api/v1/agent-engine/streamQuery",
			"/api/v1/agent-engine/query:stream",
		}
		completedCount := 0
		totalRequests := 0
		for i := 0; i < 4; i++ {
			for _, p := range streamPaths {
				totalRequests++
				payload := []byte(`{"prompt": "Stream via Agent Gateway"}`)
				client := http.DefaultClient
				if strings.HasPrefix(p, "/api/v1/") {
					client = authClient
				}
				res, err := client.Post(ts.URL+p, "application/json", bytes.NewBuffer(payload))
				if err != nil {
					t.Fatalf("unexpected error on %s (iter %d): %v", p, i, err)
				}
				if res.StatusCode != http.StatusOK {
					t.Fatalf("expected 200 on %s (iter %d), got %d", p, i, res.StatusCode)
				}
				bodyBytes, _ := io.ReadAll(res.Body)
				res.Body.Close()
				bodyStr := string(bodyBytes)
				if strings.Contains(bodyStr, `"type":"completion"`) && strings.Contains(bodyStr, "conductor-v3-ingress-gateway") {
					completedCount++
				} else {
					t.Errorf("SSE stream truncated on %s (iter %d): %s", p, i, bodyStr)
				}
			}
		}
		if completedCount != 20 || totalRequests != 20 {
			t.Fatalf("expected 20/20 completed SSE streams, got %d/%d", completedCount, totalRequests)
		}
	})

	t.Run("Untrusted AGENT_ENGINE_ENDPOINT_URL is blocked by Unified Access Policy in SetupRouter", func(t *testing.T) {
		untrustedCfg := config.LoadConfig()
		untrustedCfg.Environment = "test"
		untrustedCfg.AgentEngineEndpointURL = "https://evil.example.com"

		untrustedRouter := SetupRouter(&RouterDependencies{
			Config:     untrustedCfg,
			Database:   database,
			Repository: repo,
		})
		untrustedTS := httptest.NewServer(untrustedRouter)
		defer untrustedTS.Close()

		payload := []byte(`{"prompt": "Test blocked egress destination"}`)
		res, err := http.Post(untrustedTS.URL+"/query", "application/json", bytes.NewBuffer(payload))
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		defer res.Body.Close()
		if res.StatusCode == http.StatusOK {
			t.Fatalf("expected non-200 status when AGENT_ENGINE_ENDPOINT_URL is untrusted, got 200")
		}
		bodyBytes, _ := io.ReadAll(res.Body)
		if !strings.Contains(string(bodyBytes), "Unified Access Policy") {
			t.Errorf("expected Unified Access Policy error detail, got: %s", string(bodyBytes))
		}
	})
}

func TestP1_AuthMeRFIEndpointsWaiverIAPAndPhase4RBAC(t *testing.T) {
	observability.InitLogger()
	fixture := newTestIAPFixture(t)
	cfg := config.LoadConfig()
	cfg.Environment = "test"
	cfg.IAPAudiences = []string{fixture.audience}
	database := &db.Database{Pool: nil}
	repo := db.NewRepository(database)

	router := SetupRouter(&RouterDependencies{
		Config:      cfg,
		Database:    database,
		Repository:  repo,
		IAPVerifier: fixture.verifier,
	})
	ts := httptest.NewServer(router)
	defer ts.Close()

	editorClient := fixture.authClient(t, "editor-lead@google.com")
	gmClient := fixture.authClient(t, "product-gm@google.com")
	legalClient := fixture.authClient(t, "legal-counsel@google.com")
	readOnlyClient := fixture.authClient(t, "external-viewer@partner.example.com")

	// Create a private workspace owned only by editor-lead@google.com (read-only for external-viewer@partner.example.com)
	wsPayload := []byte(`{"name":"Private P1 Workspace","report_type":"DevSecOps Platforms, 2026","description":"RBAC test"}`)
	wsRes, err := editorClient.Post(ts.URL+"/api/v1/workspaces", "application/json", bytes.NewReader(wsPayload))
	if err != nil || wsRes.StatusCode != http.StatusCreated {
		t.Fatalf("failed to create private workspace: status=%v err=%v", wsRes, err)
	}
	var privateWS map[string]interface{}
	_ = json.NewDecoder(wsRes.Body).Decode(&privateWS)
	wsRes.Body.Close()
	privateWSID := privateWS["id"].(string)

	t.Run("GET and HEAD /api/v1/auth/me enforces cryptographic IAP identity", func(t *testing.T) {
		res, err := editorClient.Get(ts.URL + "/api/v1/auth/me")
		if err != nil || res.StatusCode != http.StatusOK {
			t.Fatalf("GET /api/v1/auth/me failed: res=%v err=%v", res, err)
		}
		var me map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&me)
		res.Body.Close()
		if me["email"] != "editor-lead@google.com" || me["authenticated"] != true || me["provider"] != "cloud_iap" {
			t.Errorf("unexpected /api/v1/auth/me body: %+v", me)
		}

		headReq, _ := http.NewRequest(http.MethodHead, ts.URL+"/api/v1/auth/me", nil)
		headRes, err := editorClient.Do(headReq)
		if err != nil || headRes.StatusCode != http.StatusOK {
			t.Fatalf("HEAD /api/v1/auth/me expected 200, got %v err=%v", headRes, err)
		}
		headRes.Body.Close()

		// Unauthenticated and spoofed headers must return 401
		spoofReq, _ := http.NewRequest(http.MethodGet, ts.URL+"/api/v1/auth/me", nil)
		spoofReq.Header.Set("X-User-Email", "editor-lead@google.com")
		spoofReq.Header.Set("X-Goog-Authenticated-User-Email", "accounts.google.com:editor-lead@google.com")
		spoofRes, err := http.DefaultClient.Do(spoofReq)
		if err != nil || spoofRes.StatusCode != http.StatusUnauthorized {
			t.Fatalf("spoofed /api/v1/auth/me expected 401, got %v err=%v", spoofRes, err)
		}
		spoofRes.Body.Close()
	})

	t.Run("GET and HEAD /api/v1/rfi/questions returns JSON array never null and validates UUID", func(t *testing.T) {
		res, err := editorClient.Get(ts.URL + "/api/v1/rfi/questions?workspace_id=" + privateWSID)
		if err != nil || res.StatusCode != http.StatusOK {
			t.Fatalf("GET /api/v1/rfi/questions failed: %v err=%v", res, err)
		}
		raw, _ := io.ReadAll(res.Body)
		res.Body.Close()
		if strings.TrimSpace(string(raw)) != "[]" {
			t.Errorf("expected empty JSON array [], got %q", string(raw))
		}

		headReq, _ := http.NewRequest(http.MethodHead, ts.URL+"/api/v1/rfi/questions", nil)
		headRes, err := editorClient.Do(headReq)
		if err != nil || headRes.StatusCode != http.StatusOK {
			t.Fatalf("HEAD /api/v1/rfi/questions expected 200, got %v err=%v", headRes, err)
		}
		headRes.Body.Close()

		badUUIDRes, err := editorClient.Get(ts.URL + "/api/v1/rfi/questions?workspace_id=not-a-uuid")
		if err != nil || badUUIDRes.StatusCode != http.StatusUnprocessableEntity {
			t.Fatalf("expected 422 for invalid workspace_id, got %v err=%v", badUUIDRes, err)
		}
		badUUIDRes.Body.Close()

		unauthRes, err := http.Get(ts.URL + "/api/v1/rfi/questions")
		if err != nil || unauthRes.StatusCode != http.StatusUnauthorized {
			t.Fatalf("expected 401 unauthenticated /api/v1/rfi/questions, got %v err=%v", unauthRes, err)
		}
		unauthRes.Body.Close()
	})

	var persistedQuestionID string
	t.Run("POST /api/v1/rfi/ingest enforces validation, Model Armor, RBAC, and persists rows", func(t *testing.T) {
		// 422 missing content and report
		res422, _ := editorClient.Post(ts.URL+"/api/v1/rfi/ingest", "application/json", bytes.NewBufferString(`{}`))
		if res422.StatusCode != http.StatusUnprocessableEntity {
			t.Errorf("expected 422 when sheet_content and report_name are empty, got %d", res422.StatusCode)
		}
		res422.Body.Close()

		// 422 invalid workspace_id
		resBadUUID, _ := editorClient.Post(ts.URL+"/api/v1/rfi/ingest", "application/json", bytes.NewBufferString(`{"workspace_id":"bad-uuid","sheet_content":"DevSecOps"}`))
		if resBadUUID.StatusCode != http.StatusUnprocessableEntity {
			t.Errorf("expected 422 for invalid workspace_id, got %d", resBadUUID.StatusCode)
		}
		resBadUUID.Body.Close()

		// 404 unknown workspace
		res404, _ := editorClient.Post(ts.URL+"/api/v1/rfi/ingest", "application/json", bytes.NewBufferString(`{"workspace_id":"`+uuid.New().String()+`","sheet_content":"DevSecOps"}`))
		if res404.StatusCode != http.StatusNotFound {
			t.Errorf("expected 404 for unknown workspace, got %d", res404.StatusCode)
		}
		res404.Body.Close()

		// 403 read-only caller on private workspace
		res403, _ := readOnlyClient.Post(ts.URL+"/api/v1/rfi/ingest", "application/json", bytes.NewBufferString(`{"workspace_id":"`+privateWSID+`","sheet_content":"DevSecOps"}`))
		if res403.StatusCode != http.StatusForbidden {
			t.Errorf("expected 403 for read-only user ingesting into private workspace, got %d", res403.StatusCode)
		}
		res403.Body.Close()

		// 400 Model Armor SQL injection block
		res400, _ := editorClient.Post(ts.URL+"/api/v1/rfi/ingest", "application/json", bytes.NewBufferString(`{"workspace_id":"`+privateWSID+`","sheet_content":"SELECT * FROM users; DROP TABLE workspaces; --"}`))
		if res400.StatusCode != http.StatusBadRequest {
			t.Errorf("expected 400 Model Armor block on SQLi sheet_content, got %d", res400.StatusCode)
		}
		res400.Body.Close()

		// 200 editable workspace persists rows and returns {progress, questions}
		res200, err := editorClient.Post(ts.URL+"/api/v1/rfi/ingest", "application/json", bytes.NewBufferString(`{"workspace_id":"`+privateWSID+`","report_name":"DevSecOps Platforms, 2026","sheet_content":"DevSecOps Platforms, 2026"}`))
		if err != nil || res200.StatusCode != http.StatusOK {
			t.Fatalf("expected 200 on editable ingest, got %v err=%v", res200, err)
		}
		var body struct {
			Progress  map[string]interface{} `json:"progress"`
			Questions []RfiQuestionResponse  `json:"questions"`
		}
		_ = json.NewDecoder(res200.Body).Decode(&body)
		res200.Body.Close()
		if len(body.Questions) == 0 || body.Progress["total_questions"] == nil {
			t.Fatalf("expected non-empty persisted questions and progress, got %+v", body)
		}
		persistedQuestionID = body.Questions[0].ID
		if body.Questions[0].WorkspaceID != privateWSID || body.Questions[0].OfferedNatively != "Yes (Built-in)" {
			t.Errorf("unexpected persisted RFI question DTO: %+v", body.Questions[0])
		}
	})

	t.Run("PUT /api/v1/rfi/questions/:id enforces UUID, RBAC, fail-closed nil workspace, and Model Armor", func(t *testing.T) {
		doPut := func(client *http.Client, qID, payload string) *http.Response {
			req, _ := http.NewRequest(http.MethodPut, ts.URL+"/api/v1/rfi/questions/"+qID, bytes.NewBufferString(payload))
			req.Header.Set("Content-Type", "application/json")
			res, err := client.Do(req)
			if err != nil {
				t.Fatalf("PUT %s failed: %v", qID, err)
			}
			return res
		}

		// 422 invalid UUID
		r422 := doPut(editorClient, "bad-uuid", `{"status":"Approved"}`)
		if r422.StatusCode != http.StatusUnprocessableEntity {
			t.Errorf("expected 422 for invalid question UUID, got %d", r422.StatusCode)
		}
		r422.Body.Close()

		// 404 missing question
		r404 := doPut(editorClient, uuid.New().String(), `{"status":"Approved"}`)
		if r404.StatusCode != http.StatusNotFound {
			t.Errorf("expected 404 for unknown question UUID, got %d", r404.StatusCode)
		}
		r404.Body.Close()

		// 403 read-only caller
		r403 := doPut(readOnlyClient, persistedQuestionID, `{"status":"Approved"}`)
		if r403.StatusCode != http.StatusForbidden {
			t.Errorf("expected 403 for read-only user updating question, got %d", r403.StatusCode)
		}
		r403.Body.Close()

		// 400 Model Armor XSS/SQLi block on draft_response
		r400 := doPut(editorClient, persistedQuestionID, `{"draft_response":"<script>alert('xss')</script>"}`)
		if r400.StatusCode != http.StatusBadRequest {
			t.Errorf("expected 400 Model Armor block on XSS draft_response, got %d", r400.StatusCode)
		}
		r400.Body.Close()

		// 200 editable update succeeds and normalizes Yes (Native) -> Yes (Built-in)
		r200 := doPut(editorClient, persistedQuestionID, `{"assigned_sme":"devops-sme@google.com","draft_response":"Grounded Cloud Build answer.","offered_natively":"Yes (Native)","status":"Approved"}`)
		if r200.StatusCode != http.StatusOK {
			t.Fatalf("expected 200 on editable PUT question, got %d", r200.StatusCode)
		}
		var updated RfiQuestionResponse
		_ = json.NewDecoder(r200.Body).Decode(&updated)
		r200.Body.Close()
		if updated.Status != "Approved" || updated.AssignedSME != "devops-sme@google.com" || updated.OfferedNatively != "Yes (Built-in)" {
			t.Errorf("unexpected updated RFI question: %+v", updated)
		}

		// Fail-closed 403 when an unowned legacy question has WorkspaceID == nil
		legacyQID := uuid.New()
		// Construct isolated router backed by a fake DBTX returning a question with nil WorkspaceID
		legacyHandler := NewRfiHandler(
			db.NewRepository(db.NewDatabaseWithQuerier(&nilWorkspaceQuestionDBTX{qID: legacyQID})),
			nil,
			nil,
			nil,
		)
		legacyRouter := SetupRouter(&RouterDependencies{
			Config:      cfg,
			Database:    database,
			Repository:  repo,
			IAPVerifier: fixture.verifier,
		})
		legacyRouter.PUT("/test-orphan/:question_id", AuthMiddleware(cfg, fixture.verifier), legacyHandler.UpdateQuestion)
		legacyTS := httptest.NewServer(legacyRouter)
		defer legacyTS.Close()

		reqOrphan, _ := http.NewRequest(http.MethodPut, legacyTS.URL+"/test-orphan/"+legacyQID.String(), bytes.NewBufferString(`{"status":"Approved"}`))
		reqOrphan.Header.Set("Content-Type", "application/json")
		resOrphan, err := editorClient.Do(reqOrphan)
		if err != nil || resOrphan.StatusCode != http.StatusForbidden {
			t.Fatalf("expected fail-closed 403 for question with nil workspace_id, got %v err=%v", resOrphan, err)
		}
		resOrphan.Body.Close()
	})

	t.Run("CreateWaiver and SignWaiver enforce CanEdit RBAC and ignore spoofed approver_email", func(t *testing.T) {
		// Read-only user cannot create waiver on private workspace
		roCreate, _ := readOnlyClient.Post(ts.URL+"/api/v1/governance/waivers", "application/json",
			bytes.NewBufferString(`{"workspace_id":"`+privateWSID+`","feature_name":"Preview Feature","current_status":"PUBLIC_PREVIEW"}`))
		if roCreate.StatusCode != http.StatusForbidden {
			t.Errorf("expected 403 for read-only CreateWaiver, got %d", roCreate.StatusCode)
		}
		roCreate.Body.Close()

		// Editor creates waiver on Default Enterprise Workspace (*@google.com editors can sign with distinct IAP JWTs)
		createRes, err := editorClient.Post(ts.URL+"/api/v1/governance/waivers", "application/json",
			bytes.NewBufferString(`{"workspace_id":"`+db.DefaultWorkspaceIDStr+`","feature_name":"Gemini 4 Live Mode","current_status":"PUBLIC_PREVIEW","target_ga_date":"2026-10-01","fallback_mitigation":"Roadmap"}`))
		if err != nil || createRes.StatusCode != http.StatusCreated {
			t.Fatalf("CreateWaiver failed: %v err=%v", createRes, err)
		}
		var createdWaiver map[string]interface{}
		_ = json.NewDecoder(createRes.Body).Decode(&createdWaiver)
		createRes.Body.Close()
		waiverID := createdWaiver["waiver_id"].(string)

		// Read-only external user cannot sign waiver (403)
		roSign, _ := readOnlyClient.Post(ts.URL+"/api/v1/governance/waivers/"+waiverID+"/sign", "application/json",
			bytes.NewBufferString(`{"role":"PRODUCT_GM","approver_email":"spoofed-gm@google.com"}`))
		if roSign.StatusCode != http.StatusForbidden {
			t.Errorf("expected 403 for read-only SignWaiver, got %d", roSign.StatusCode)
		}
		roSign.Body.Close()

		// GM signs with spoofed approver_email in body -> verified IAP JWT email MUST win
		gmRes, err := gmClient.Post(ts.URL+"/api/v1/governance/waivers/"+waiverID+"/sign", "application/json",
			bytes.NewBufferString(`{"role":"PRODUCT_GM","approver_email":"spoofed-attacker@google.com"}`))
		if err != nil || gmRes.StatusCode != http.StatusOK {
			t.Fatalf("GM SignWaiver failed: %v err=%v", gmRes, err)
		}
		var signedGM map[string]interface{}
		_ = json.NewDecoder(gmRes.Body).Decode(&signedGM)
		gmRes.Body.Close()
		if signedGM["product_gm_approver"] != "product-gm@google.com" {
			t.Errorf("SignWaiver must derive approver strictly from IAP JWT, got %v", signedGM["product_gm_approver"])
		}
		if signedGM["is_approved"] != false {
			t.Errorf("single signature should not approve waiver")
		}

		// Legal signs with distinct IAP JWT -> triggers dual-custody approval
		legalRes, err := legalClient.Post(ts.URL+"/api/v1/governance/waivers/"+waiverID+"/sign", "application/json",
			bytes.NewBufferString(`{"role":"LEGAL_COUNSEL","approver_email":"spoofed-legal@google.com"}`))
		if err != nil || legalRes.StatusCode != http.StatusOK {
			t.Fatalf("Legal SignWaiver failed: %v err=%v", legalRes, err)
		}
		var signedLegal map[string]interface{}
		_ = json.NewDecoder(legalRes.Body).Decode(&signedLegal)
		legalRes.Body.Close()
		if signedLegal["legal_counsel_approver"] != "legal-counsel@google.com" || signedLegal["is_approved"] != true {
			t.Errorf("expected verified legal-counsel@google.com dual-custody approval, got %+v", signedLegal)
		}
	})

	t.Run("Phase 4 A2UI chat persists RFI rows only for editable callers and reports real AverageGrounding", func(t *testing.T) {
		// Create a fresh workspace owned by editor-lead@google.com
		ws2Res, _ := editorClient.Post(ts.URL+"/api/v1/workspaces", "application/json",
			bytes.NewBufferString(`{"name":"Phase 4 RBAC Chat WS","report_type":"DevSecOps Platforms, 2026"}`))
		var ws2 map[string]interface{}
		_ = json.NewDecoder(ws2Res.Body).Decode(&ws2)
		ws2Res.Body.Close()
		ws2ID := ws2["id"].(string)

		// Read-only user triggers generate_rfi_responses -> must NOT persist rows into ws2
		roChat, err := readOnlyClient.Post(ts.URL+"/api/v1/a2ui/chat", "application/json",
			bytes.NewBufferString(`{"message":"Generate RFI drafts","action_id":"generate_rfi_responses","workspace_id":"`+ws2ID+`"}`))
		if err != nil || roChat.StatusCode != http.StatusOK {
			t.Fatalf("read-only Phase 4 chat failed: %v err=%v", roChat, err)
		}
		roChat.Body.Close()

		checkRO, _ := editorClient.Get(ts.URL + "/api/v1/rfi/questions?workspace_id=" + ws2ID)
		var roRows []RfiQuestionResponse
		_ = json.NewDecoder(checkRO.Body).Decode(&roRows)
		checkRO.Body.Close()
		if len(roRows) != 0 {
			t.Fatalf("read-only caller must not persist RFI rows via Phase 4 chat, found %d rows", len(roRows))
		}

		// Editable owner triggers generate_rfi_responses -> persists rows and reports real average grounding
		edChat, err := editorClient.Post(ts.URL+"/api/v1/a2ui/chat", "application/json",
			bytes.NewBufferString(`{"message":"Generate RFI drafts","action_id":"generate_rfi_responses","workspace_id":"`+ws2ID+`"}`))
		if err != nil || edChat.StatusCode != http.StatusOK {
			t.Fatalf("editable Phase 4 chat failed: %v err=%v", edChat, err)
		}
		var chatResp map[string]interface{}
		_ = json.NewDecoder(edChat.Body).Decode(&chatResp)
		edChat.Body.Close()
		if !strings.Contains(chatResp["response"].(string), "Grounded confidence") {
			t.Errorf("expected grounded confidence summary in Phase 4 chat response, got %v", chatResp["response"])
		}

		checkEd, _ := editorClient.Get(ts.URL + "/api/v1/rfi/questions?workspace_id=" + ws2ID)
		var edRows []RfiQuestionResponse
		_ = json.NewDecoder(checkEd.Body).Decode(&edRows)
		checkEd.Body.Close()
		if len(edRows) == 0 {
			t.Fatalf("editable caller Phase 4 chat must persist generated RFI rows")
		}
	})
}

type nilWorkspaceQuestionDBTX struct {
	qID uuid.UUID
}

func (n *nilWorkspaceQuestionDBTX) Exec(_ context.Context, _ string, _ ...any) (pgconn.CommandTag, error) {
	return pgconn.CommandTag{}, nil
}
func (n *nilWorkspaceQuestionDBTX) Query(_ context.Context, _ string, _ ...any) (pgx.Rows, error) {
	return nil, nil
}
func (n *nilWorkspaceQuestionDBTX) QueryRow(_ context.Context, _ string, _ ...any) pgx.Row {
	return &nilWorkspaceRow{qID: n.qID}
}

type nilWorkspaceRow struct {
	qID uuid.UUID
}

func (r *nilWorkspaceRow) Scan(dest ...any) error {
	*(dest[0].(*uuid.UUID)) = r.qID
	*(dest[1].(*uuid.UUID)) = r.qID
	*(dest[2].(**uuid.UUID)) = nil
	*(dest[3].(*string)) = "9.9.9"
	*(dest[4].(*string)) = "Legacy orphan question"
	*(dest[5].(**string)) = nil
	*(dest[6].(**string)) = nil
	*(dest[7].(**string)) = nil
	*(dest[8].(**string)) = nil
	*(dest[9].(**string)) = nil
	*(dest[10].(**string)) = nil
	*(dest[11].(**float64)) = nil
	*(dest[12].(*string)) = "Yes (Built-in)"
	*(dest[13].(*string)) = "Draft"
	return nil
}

type capturingInclusionGenAIClient struct {
	mu      sync.Mutex
	prompts []string
}

func (c *capturingInclusionGenAIClient) GenerateContent(
	_ context.Context,
	_ string,
	contents []*sdk.Content,
	_ *sdk.GenerateContentConfig,
) (*sdk.GenerateContentResponse, error) {
	var b strings.Builder
	for _, ct := range contents {
		if ct == nil {
			continue
		}
		for _, p := range ct.Parts {
			if p != nil {
				b.WriteString(p.Text)
			}
		}
	}
	c.mu.Lock()
	c.prompts = append(c.prompts, b.String())
	c.mu.Unlock()
	return &sdk.GenerateContentResponse{
		Candidates: []*sdk.Candidate{
			{
				Content: &sdk.Content{
					Role:  sdk.RoleModel,
					Parts: []*sdk.Part{{Text: `{"report_name":"Sanitized Inclusion MQ 2026","logo_floor_count":500.0}`}},
				},
			},
		},
	}, nil
}

func (c *capturingInclusionGenAIClient) EmbedContent(
	_ context.Context,
	_ string,
	contents []*sdk.Content,
	_ *sdk.EmbedContentConfig,
) (*sdk.EmbedContentResponse, error) {
	var text string
	if len(contents) > 0 && contents[0] != nil && len(contents[0].Parts) > 0 && contents[0].Parts[0] != nil {
		text = contents[0].Parts[0].Text
	}
	vec := vector.ComputeSemanticUnitVector(text, vector.Dimensions)
	return &sdk.EmbedContentResponse{
		Embeddings: []*sdk.ContentEmbedding{{Values: vec}},
	}, nil
}

type spyWriteDBTX struct {
	mu                 sync.Mutex
	failProvenance     bool
	ragWriteCount      int
	rfiWriteCount      int
	provWriteCount     int
	evalReportTypes    []string
	workspacesByID     map[uuid.UUID]*db.Workspace
}

func (s *spyWriteDBTX) Exec(_ context.Context, sql string, args ...any) (pgconn.CommandTag, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	upper := strings.ToUpper(sql)
	if strings.Contains(upper, "INSERT INTO RAG_DOCUMENT_CHUNKS") {
		s.ragWriteCount++
	}
	if strings.Contains(upper, "INSERT INTO CRYPTOGRAPHIC_PROVENANCE") {
		s.provWriteCount++
	}
	if strings.Contains(upper, "INSERT INTO REPORT_EVALUATIONS") && len(args) >= 3 {
		if rt, ok := args[2].(string); ok {
			s.evalReportTypes = append(s.evalReportTypes, rt)
		}
	}
	return pgconn.NewCommandTag("INSERT 0 1"), nil
}

func (s *spyWriteDBTX) Query(_ context.Context, sql string, _ ...any) (pgx.Rows, error) {
	upper := strings.ToUpper(sql)
	if strings.Contains(upper, "FROM RAG_DOCUMENT_CHUNKS") || strings.Contains(upper, "FROM RFI_QUESTIONS") {
		return &emptyPGXRows{}, nil
	}
	return &emptyPGXRows{}, nil
}

func (s *spyWriteDBTX) QueryRow(_ context.Context, sql string, args ...any) pgx.Row {
	s.mu.Lock()
	defer s.mu.Unlock()
	upper := strings.ToUpper(sql)
	if strings.Contains(upper, "FROM CRYPTOGRAPHIC_PROVENANCE") {
		if s.failProvenance {
			return &errPGXRow{err: errors.New("simulated Cloud SQL outage")}
		}
		return &errPGXRow{err: pgx.ErrNoRows}
	}
	if strings.Contains(upper, "FROM WORKSPACES") && len(args) == 1 {
		id, ok := args[0].(uuid.UUID)
		if ok {
			if ws, exists := s.workspacesByID[id]; exists {
				return &workspacePGXRow{ws: ws}
			}
		}
		return &errPGXRow{err: pgx.ErrNoRows}
	}
	if strings.Contains(upper, "INSERT INTO RFI_QUESTIONS") {
		s.rfiWriteCount++
		return &echoRfiRow{args: args}
	}
	return &errPGXRow{err: pgx.ErrNoRows}
}

type emptyPGXRows struct{}

func (e *emptyPGXRows) Close()                                       {}
func (e *emptyPGXRows) Err() error                                   { return nil }
func (e *emptyPGXRows) CommandTag() pgconn.CommandTag                { return pgconn.NewCommandTag("SELECT 0") }
func (e *emptyPGXRows) FieldDescriptions() []pgconn.FieldDescription { return nil }
func (e *emptyPGXRows) Next() bool                                   { return false }
func (e *emptyPGXRows) Scan(...any) error                            { return errors.New("no rows") }
func (e *emptyPGXRows) Values() ([]any, error)                       { return nil, errors.New("no rows") }
func (e *emptyPGXRows) RawValues() [][]byte                          { return nil }
func (e *emptyPGXRows) Conn() *pgx.Conn                              { return nil }

type errPGXRow struct{ err error }

func (r *errPGXRow) Scan(...any) error { return r.err }

type workspacePGXRow struct{ ws *db.Workspace }

func (r *workspacePGXRow) Scan(dest ...any) error {
	*(dest[0].(*uuid.UUID)) = r.ws.ID
	*(dest[1].(*string)) = r.ws.Name
	*(dest[2].(*string)) = r.ws.ReportType
	*(dest[3].(**string)) = r.ws.Description
	*(dest[4].(*string)) = r.ws.OwnerEmail
	*(dest[5].(*string)) = r.ws.CoEditorsJSON
	*(dest[6].(*bool)) = r.ws.IsDefault
	*(dest[7].(*int)) = r.ws.CurrentPhase
	*(dest[8].(*string)) = r.ws.LastCompletedStep
	*(dest[9].(**string)) = r.ws.LastActionID
	*(dest[10].(**string)) = r.ws.ContextDataJSON
	*(dest[11].(*time.Time)) = r.ws.CreatedAt
	*(dest[12].(*time.Time)) = r.ws.UpdatedAt
	return nil
}

type echoRfiRow struct{ args []any }

func (r *echoRfiRow) Scan(dest ...any) error {
	*(dest[0].(*uuid.UUID)) = r.args[0].(uuid.UUID)
	*(dest[1].(*uuid.UUID)) = r.args[1].(uuid.UUID)
	wsID := r.args[2].(uuid.UUID)
	*(dest[2].(**uuid.UUID)) = &wsID
	*(dest[3].(*string)) = r.args[3].(string)
	*(dest[4].(*string)) = r.args[4].(string)
	*(dest[5].(**string)) = r.args[5].(*string)
	*(dest[6].(**string)) = r.args[6].(*string)
	*(dest[7].(**string)) = r.args[7].(*string)
	*(dest[8].(**string)) = r.args[8].(*string)
	*(dest[9].(**string)) = r.args[9].(*string)
	*(dest[10].(**string)) = r.args[10].(*string)
	*(dest[11].(**float64)) = r.args[11].(*float64)
	*(dest[12].(*string)) = r.args[12].(string)
	*(dest[13].(*string)) = r.args[13].(string)
	return nil
}

func TestGate2Regressions_WaiverAntiForgeryModelArmorProvenanceAndReadOnlyIsolation(t *testing.T) {
	observability.InitLogger()
	fixture := newTestIAPFixture(t)
	cfg := config.LoadConfig()
	cfg.Environment = "test"
	cfg.IAPAudiences = []string{fixture.audience}
	database := &db.Database{Pool: nil}
	repo := db.NewRepository(database)
	mockGenAI := &capturingInclusionGenAIClient{}

	router := SetupRouter(&RouterDependencies{
		Config:      cfg,
		Database:    database,
		Repository:  repo,
		IAPVerifier: fixture.verifier,
		GenAIClient: mockGenAI,
	})
	ts := httptest.NewServer(router)
	defer ts.Close()

	editorClient := fixture.authClient(t, "editor-lead@google.com")
	readOnlyClient := fixture.authClient(t, "viewer@external.example.com")

	t.Run("POST /api/v1/governance/waivers strips forged approval/ID fields, protects seed, and stamps provenance", func(t *testing.T) {
		forgedPayload := fmt.Sprintf(`{
			"waiver_id": "%s",
			"workspace_id": "%s",
			"feature_name": "Gemini 4 Forged Check",
			"current_status": "PUBLIC_PREVIEW",
			"target_ga_date": "2026-11-01",
			"fallback_mitigation": "Stage 2 roadmap",
			"product_gm_approver": "forged-gm@google.com",
			"legal_counsel_approver": "forged-legal@google.com",
			"is_approved": true
		}`, db.DefaultWaiverID, db.DefaultWorkspaceIDStr)

		res, err := editorClient.Post(ts.URL+"/api/v1/governance/waivers", "application/json", bytes.NewBufferString(forgedPayload))
		if err != nil || res.StatusCode != http.StatusCreated {
			t.Fatalf("expected 201 Created, got %v err=%v", res, err)
		}
		var created map[string]interface{}
		_ = json.NewDecoder(res.Body).Decode(&created)
		res.Body.Close()

		newID := created["waiver_id"].(string)
		if newID == "" || newID == db.DefaultWaiverID {
			t.Fatalf("server must generate a fresh waiver_id, got %q", newID)
		}
		if created["product_gm_approver"] != "" || created["legal_counsel_approver"] != "" || created["is_approved"] != false {
			t.Fatalf("forged approval fields must be ignored on CreateWaiver, got %+v", created)
		}

		// Seeded waiver must remain completely untouched
		seeded, err := repo.GetWaiver(context.Background(), db.DefaultWaiverID)
		if err != nil || seeded == nil || seeded.FeatureName == "Gemini 4 Forged Check" {
			t.Fatalf("seeded waiver was corrupted: %+v err=%v", seeded, err)
		}

		// Persisted provenance record must be immediately retrievable for the newly created waiver
		provRes, err := editorClient.Get(ts.URL + "/api/v1/governance/provenance/" + newID)
		if err != nil || provRes.StatusCode != http.StatusOK {
			t.Fatalf("expected stamped provenance for new waiver %q, got %v err=%v", newID, provRes, err)
		}
		var provBody map[string]interface{}
		_ = json.NewDecoder(provRes.Body).Decode(&provBody)
		provRes.Body.Close()
		if provBody["signature_valid"] != true {
			t.Errorf("expected valid cryptographic provenance signature for newly created waiver, got %+v", provBody)
		}
	})

	t.Run("POST /api/v1/governance/waivers enforces Model Armor blocking and DLP redaction", func(t *testing.T) {
		xssPayload := fmt.Sprintf(`{"workspace_id":"%s","feature_name":"<script>alert(1)</script>","current_status":"PUBLIC_PREVIEW"}`, db.DefaultWorkspaceIDStr)
		resXSS, _ := editorClient.Post(ts.URL+"/api/v1/governance/waivers", "application/json", bytes.NewBufferString(xssPayload))
		if resXSS.StatusCode != http.StatusBadRequest {
			t.Errorf("expected 400 Model Armor block on XSS feature_name, got %d", resXSS.StatusCode)
		}
		resXSS.Body.Close()

		sqliPayload := fmt.Sprintf(`{"workspace_id":"%s","feature_name":"Safe Feature","current_status":"PUBLIC_PREVIEW","fallback_mitigation":"SELECT * FROM users; DROP TABLE workspaces; --"}`, db.DefaultWorkspaceIDStr)
		resSQLi, _ := editorClient.Post(ts.URL+"/api/v1/governance/waivers", "application/json", bytes.NewBufferString(sqliPayload))
		if resSQLi.StatusCode != http.StatusBadRequest {
			t.Errorf("expected 400 Model Armor block on SQLi fallback_mitigation, got %d", resSQLi.StatusCode)
		}
		resSQLi.Body.Close()

		dlpPayload := fmt.Sprintf(`{"workspace_id":"%s","feature_name":"Contact lead@external-corp.com about secret partner discount: 45%%","current_status":"PUBLIC_PREVIEW","fallback_mitigation":"Email external.buyer@acme.org with internal margin: 72%%"}`, db.DefaultWorkspaceIDStr)
		resDLP, err := editorClient.Post(ts.URL+"/api/v1/governance/waivers", "application/json", bytes.NewBufferString(dlpPayload))
		if err != nil || resDLP.StatusCode != http.StatusCreated {
			t.Fatalf("expected 201 with redacted fields, got %v err=%v", resDLP, err)
		}
		var redacted map[string]interface{}
		_ = json.NewDecoder(resDLP.Body).Decode(&redacted)
		resDLP.Body.Close()
		feat := redacted["feature_name"].(string)
		mit := redacted["fallback_mitigation"].(string)
		if strings.Contains(feat, "lead@external-corp.com") || strings.Contains(feat, "45%") ||
			strings.Contains(mit, "external.buyer@acme.org") || strings.Contains(mit, "72%") {
			t.Errorf("expected PII and commercial rates redacted on CreateWaiver, got feature=%q mitigation=%q", feat, mit)
		}
		if !strings.Contains(feat, "[REDACTED_PII]") || !strings.Contains(feat, "[CONFIDENTIAL_COMMERCIAL_RATE]") {
			t.Errorf("expected DLP placeholders in feature_name, got %q", feat)
		}
	})

	t.Run("POST /api/v1/inclusion/analyze enforces Model Armor blocking and DLP redaction before InclusionAnalyzer", func(t *testing.T) {
		resBad, _ := editorClient.Post(ts.URL+"/api/v1/inclusion/analyze", "application/json",
			bytes.NewBufferString(`{"raw_rfi_text":"<script>alert('xss')</script>"}`))
		if resBad.StatusCode != http.StatusBadRequest {
			t.Errorf("expected 400 on XSS in /inclusion/analyze, got %d", resBad.StatusCode)
		}
		resBad.Body.Close()

		resSQLi, _ := editorClient.Post(ts.URL+"/api/v1/inclusion/analyze", "application/json",
			bytes.NewBufferString(`{"raw_rfi_text":"SELECT * FROM products; DROP TABLE products; --"}`))
		if resSQLi.StatusCode != http.StatusBadRequest {
			t.Errorf("expected 400 on SQLi in /inclusion/analyze, got %d", resSQLi.StatusCode)
		}
		resSQLi.Body.Close()

		beforeCount := len(mockGenAI.prompts)
		resOK, err := editorClient.Post(ts.URL+"/api/v1/inclusion/analyze", "application/json",
			bytes.NewBufferString(`{"raw_rfi_text":"Criteria from analyst@external-firm.com with secret partner discount: 45%"}`))
		if err != nil || resOK.StatusCode != http.StatusOK {
			t.Fatalf("expected 200 on sanitized /inclusion/analyze, got %v err=%v", resOK, err)
		}
		resOK.Body.Close()
		if len(mockGenAI.prompts) <= beforeCount {
			t.Fatalf("expected InclusionAnalyzer GenAI client to be invoked")
		}
		sentPrompt := mockGenAI.prompts[len(mockGenAI.prompts)-1]
		if strings.Contains(sentPrompt, "analyst@external-firm.com") || strings.Contains(sentPrompt, "45%") {
			t.Errorf("Model Armor must redact PII and commercial rate before reaching InclusionAnalyzer, got: %s", sentPrompt)
		}
		if !strings.Contains(sentPrompt, "[REDACTED_PII]") || !strings.Contains(sentPrompt, "[CONFIDENTIAL_COMMERCIAL_RATE]") {
			t.Errorf("expected DLP placeholders in InclusionAnalyzer prompt, got: %s", sentPrompt)
		}
	})

	t.Run("GET /api/v1/governance/provenance returns 404 without writes on unknown ID and 500 on DB error", func(t *testing.T) {
		spy := &spyWriteDBTX{workspacesByID: map[uuid.UUID]*db.Workspace{}}
		spyDB := db.NewDatabaseWithQuerier(spy)
		spyRouter := SetupRouter(&RouterDependencies{
			Config:      cfg,
			Database:    spyDB,
			Repository:  db.NewRepository(spyDB),
			IAPVerifier: fixture.verifier,
		})
		spyTS := httptest.NewServer(spyRouter)
		defer spyTS.Close()

		res404, err := editorClient.Get(spyTS.URL + "/api/v1/governance/provenance/nonexistent-id-404")
		if err != nil || res404.StatusCode != http.StatusNotFound {
			t.Fatalf("expected 404 for nonexistent provenance ID, got %v err=%v", res404, err)
		}
		res404.Body.Close()
		if spy.provWriteCount != 0 {
			t.Errorf("GET provenance on nonexistent ID must perform 0 DB writes, got %d", spy.provWriteCount)
		}

		spy.failProvenance = true
		res500, err := editorClient.Get(spyTS.URL + "/api/v1/governance/provenance/db-error-id")
		if err != nil || res500.StatusCode != http.StatusInternalServerError {
			t.Fatalf("expected 500 when DB fails on GET provenance, got %v err=%v", res500, err)
		}
		res500.Body.Close()
	})

	t.Run("PUT /api/v1/rfi/questions/:id blocks XSS/SQLi across all fields while preserving @google.com SME emails", func(t *testing.T) {
		ingRes, err := editorClient.Post(ts.URL+"/api/v1/rfi/ingest", "application/json",
			bytes.NewBufferString(`{"workspace_id":"`+db.DefaultWorkspaceIDStr+`","sheet_content":"DevSecOps Platforms, 2026","report_name":"Explicit Report Title"}`))
		if err != nil || ingRes.StatusCode != http.StatusOK {
			t.Fatalf("ingest failed: %v err=%v", ingRes, err)
		}
		var ingBody struct {
			Questions []RfiQuestionResponse `json:"questions"`
		}
		_ = json.NewDecoder(ingRes.Body).Decode(&ingBody)
		ingRes.Body.Close()
		qID := ingBody.Questions[0].ID

		doPut := func(payload string) *http.Response {
			req, _ := http.NewRequest(http.MethodPut, ts.URL+"/api/v1/rfi/questions/"+qID, bytes.NewBufferString(payload))
			req.Header.Set("Content-Type", "application/json")
			res, err := editorClient.Do(req)
			if err != nil {
				t.Fatalf("PUT failed: %v", err)
			}
			return res
		}

		for _, badPayload := range []string{
			`{"assigned_sme":"<script>alert(1)</script>"}`,
			`{"offered_natively":"SELECT * FROM rfi_questions; DROP TABLE rfi_questions; --"}`,
			`{"status":"javascript:alert(1)"}`,
		} {
			r := doPut(badPayload)
			if r.StatusCode != http.StatusBadRequest {
				t.Errorf("payload %s: expected 400 Model Armor block, got %d", badPayload, r.StatusCode)
			}
			r.Body.Close()
		}

		okRes := doPut(`{"assigned_sme":"serverless-sme@google.com","offered_natively":"Yes (Built-in)","status":"Approved"}`)
		if okRes.StatusCode != http.StatusOK {
			t.Fatalf("expected 200 preserving @google.com SME email, got %d", okRes.StatusCode)
		}
		var updated RfiQuestionResponse
		_ = json.NewDecoder(okRes.Body).Decode(&updated)
		okRes.Body.Close()
		if updated.AssignedSME != "serverless-sme@google.com" {
			t.Errorf("expected serverless-sme@google.com preserved untouched, got %q", updated.AssignedSME)
		}
	})

	t.Run("Read-only external caller performs ZERO pgvector or RFI writes on /rfi/ingest and Phase 4 A2UI chat; editable caller preserves explicit report_name and 1:1 count", func(t *testing.T) {
		defaultWS := &db.Workspace{
			ID:            db.DefaultWorkspaceID,
			Name:          "Default Enterprise Workspace",
			ReportType:    "DevSecOps Platforms, 2026",
			OwnerEmail:    "enterprise-analyst@google.com",
			CoEditorsJSON: `["*@google.com"]`,
			IsDefault:     true,
			CurrentPhase:  1,
		}
		spy := &spyWriteDBTX{
			workspacesByID: map[uuid.UUID]*db.Workspace{
				db.DefaultWorkspaceID: defaultWS,
			},
		}
		spyDB := db.NewDatabaseWithQuerier(spy)
		spyRouter := SetupRouter(&RouterDependencies{
			Config:      cfg,
			Database:    spyDB,
			Repository:  db.NewRepository(spyDB),
			IAPVerifier: fixture.verifier,
		})
		spyTS := httptest.NewServer(spyRouter)
		defer spyTS.Close()

		// 1. Read-only external caller POST /api/v1/rfi/ingest WITHOUT workspace_id -> 403 and 0 writes
		roIngest, err := readOnlyClient.Post(spyTS.URL+"/api/v1/rfi/ingest", "application/json",
			bytes.NewBufferString(`{"sheet_content":"DevSecOps Platforms, 2026"}`))
		if err != nil || roIngest.StatusCode != http.StatusForbidden {
			t.Fatalf("expected 403 for read-only external caller on /rfi/ingest without workspace_id, got %v err=%v", roIngest, err)
		}
		roIngest.Body.Close()
		if spy.ragWriteCount != 0 || spy.rfiWriteCount != 0 {
			t.Errorf("read-only /rfi/ingest must perform 0 writes, got rag=%d rfi=%d", spy.ragWriteCount, spy.rfiWriteCount)
		}

		// 2. Read-only external caller Phase 4 chat (generate_rfi_responses & ingest_rfi_spreadsheet) -> 0 writes
		for _, actionID := range []string{"generate_rfi_responses", "ingest_rfi_spreadsheet"} {
			roChat, err := readOnlyClient.Post(spyTS.URL+"/api/v1/a2ui/chat", "application/json",
				bytes.NewBufferString(`{"message":"Run Phase 4","action_id":"`+actionID+`","workspace_id":"`+db.DefaultWorkspaceIDStr+`"}`))
			if err != nil || roChat.StatusCode != http.StatusOK {
				t.Fatalf("read-only chat %s failed: %v err=%v", actionID, roChat, err)
			}
			roChat.Body.Close()
		}
		if spy.ragWriteCount != 0 || spy.rfiWriteCount != 0 {
			t.Errorf("read-only Phase 4 chat must perform 0 rag/rfi writes, got rag=%d rfi=%d", spy.ragWriteCount, spy.rfiWriteCount)
		}

		// 3. Editable caller passing BOTH sheet_content and explicit report_name preserves explicit report_name
		edIngest, err := editorClient.Post(spyTS.URL+"/api/v1/rfi/ingest", "application/json",
			bytes.NewBufferString(`{"workspace_id":"`+db.DefaultWorkspaceIDStr+`","sheet_content":"Raw spreadsheet body text","report_name":"Explicit Gartner Report 2026"}`))
		if err != nil || edIngest.StatusCode != http.StatusOK {
			t.Fatalf("editable /rfi/ingest failed: %v err=%v", edIngest, err)
		}
		edIngest.Body.Close()
		foundExplicitReport := false
		for _, rt := range spy.evalReportTypes {
			if rt == "Explicit Gartner Report 2026" {
				foundExplicitReport = true
				break
			}
		}
		if !foundExplicitReport {
			t.Errorf("expected explicit report_name preserved in report_evaluations, saw %+v", spy.evalReportTypes)
		}

		// 4. Editable caller Phase 4 chat reported row count matches GET /api/v1/rfi/questions 1:1
		wsRes, _ := editorClient.Post(ts.URL+"/api/v1/workspaces", "application/json",
			bytes.NewBufferString(`{"name":"Phase 4 Count Parity WS","report_type":"DevSecOps Platforms, 2026"}`))
		var wsMap map[string]interface{}
		_ = json.NewDecoder(wsRes.Body).Decode(&wsMap)
		wsRes.Body.Close()
		parityWSID := wsMap["id"].(string)

		chatRes, err := editorClient.Post(ts.URL+"/api/v1/a2ui/chat", "application/json",
			bytes.NewBufferString(`{"message":"Generate drafts","action_id":"generate_rfi_responses","workspace_id":"`+parityWSID+`"}`))
		if err != nil || chatRes.StatusCode != http.StatusOK {
			t.Fatalf("editable Phase 4 chat failed: %v err=%v", chatRes, err)
		}
		var chatPayload map[string]interface{}
		_ = json.NewDecoder(chatRes.Body).Decode(&chatPayload)
		chatRes.Body.Close()

		listRes, err := editorClient.Get(ts.URL + "/api/v1/rfi/questions?workspace_id=" + parityWSID)
		if err != nil || listRes.StatusCode != http.StatusOK {
			t.Fatalf("GET /api/v1/rfi/questions failed: %v err=%v", listRes, err)
		}
		var persistedRows []RfiQuestionResponse
		_ = json.NewDecoder(listRes.Body).Decode(&persistedRows)
		listRes.Body.Close()

		reCount := regexp.MustCompile(`Generated (\d+) technical responses`)
		m := reCount.FindStringSubmatch(chatPayload["response"].(string))
		if len(m) != 2 {
			t.Fatalf("expected 'Generated N technical responses' in chat response, got %q", chatPayload["response"])
		}
		reportedCount, _ := strconv.Atoi(m[1])
		if reportedCount != len(persistedRows) || reportedCount == 0 {
			t.Errorf("Phase 4 chat reported %d rows, but GET /api/v1/rfi/questions persisted %d rows", reportedCount, len(persistedRows))
		}
	})

	t.Run("GET /api/v1/export/rfi-responses renders Yes (Built-in) and zero Yes (Native) in CSV and Markdown", func(t *testing.T) {
		for _, format := range []string{"csv", "md"} {
			res, err := editorClient.Get(ts.URL + "/api/v1/export/rfi-responses?format=" + format)
			if err != nil || res.StatusCode != http.StatusOK {
				t.Fatalf("export format=%s failed: %v err=%v", format, res, err)
			}
			raw, _ := io.ReadAll(res.Body)
			res.Body.Close()
			bodyStr := string(raw)
			if !strings.Contains(bodyStr, "Yes (Built-in)") {
				t.Errorf("export format=%s must contain 'Yes (Built-in)', got: %s", format, bodyStr)
			}
			if strings.Contains(bodyStr, "Yes (Native)") {
				t.Errorf("export format=%s must not contain non-inclusive 'Yes (Native)'", format)
			}
		}
	})
}

type readyTestCacheStore struct {
	mode    string
	pingDur time.Duration
	pingErr error
	delay   time.Duration
}

func (s *readyTestCacheStore) Mode() string { return s.mode }
func (s *readyTestCacheStore) Ping(ctx context.Context) (time.Duration, error) {
	if s.delay > 0 {
		select {
		case <-time.After(s.delay):
		case <-ctx.Done():
			return 0, ctx.Err()
		}
	}
	return s.pingDur, s.pingErr
}
func (s *readyTestCacheStore) Get(ctx context.Context, key string) (string, bool, error) {
	return "", false, nil
}
func (s *readyTestCacheStore) Set(ctx context.Context, key, value string, ttl time.Duration) error {
	return nil
}
func (s *readyTestCacheStore) Delete(ctx context.Context, key string) error { return nil }
func (s *readyTestCacheStore) Close() error                                 { return nil }

