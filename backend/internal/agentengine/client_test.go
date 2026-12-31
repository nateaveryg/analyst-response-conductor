package agentengine

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestVertexAgentEngineClient_Query(t *testing.T) {
	client := NewClient(ClientConfig{
		ProjectID: "riccardo-blog-test-v1",
		Location:  "us-central1",
		ModelName: "gemini-4-hydrogen",
	})

	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()

	t.Run("Query CNAPP questionnaire prompt", func(t *testing.T) {
		req := QueryRequest{
			Prompt:      "Explain container vulnerability scanning and agentless workload security.",
			WorkspaceID: "ws-cnap-001",
		}
		resp, err := client.Query(ctx, req)
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if resp.Category != "CNAPP" {
			t.Errorf("expected category CNAPP, got %s", resp.Category)
		}
		if resp.AssignedSME != "security-sme@google.com" {
			t.Errorf("expected security-sme, got %s", resp.AssignedSME)
		}
		if resp.ConfidenceScore < 0.80 {
			t.Errorf("expected confidence >= 0.80, got %f", resp.ConfidenceScore)
		}
		if !strings.Contains(resp.Response, "Google Cloud provides comprehensive enterprise-grade support") {
			t.Errorf("expected response text to contain solution capability, got %s", resp.Response)
		}
	})

	t.Run("Query DevSecOps continuous delivery prompt", func(t *testing.T) {
		req := QueryRequest{
			Prompt:      "Explain SLSA Level 3 automated build provenance in Cloud Build and Cloud Deploy pipelines.",
			WorkspaceID: "ws-devsecops-001",
		}
		resp, err := client.Query(ctx, req)
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if resp.Category != "DEVSECOPS" {
			t.Errorf("expected category DEVSECOPS, got %s", resp.Category)
		}
		if resp.AssignedSME != "devops-sme@google.com" {
			t.Errorf("expected devops-sme, got %s", resp.AssignedSME)
		}
	})

	t.Run("Query Enterprise AI agent prompt", func(t *testing.T) {
		req := QueryRequest{
			Prompt:      "Describe multi-agent orchestration, pgvector RAG retrieval, and Vertex AI Agent Engine.",
			WorkspaceID: "ws-ai-001",
		}
		resp, err := client.Query(ctx, req)
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if resp.Category != "ENTERPRISE_AI" {
			t.Errorf("expected category ENTERPRISE_AI, got %s", resp.Category)
		}
		if resp.AssignedSME != "ai-sme@google.com" {
			t.Errorf("expected ai-sme, got %s", resp.AssignedSME)
		}
	})
}

func TestVertexAgentEngineClient_StreamQuery(t *testing.T) {
	client := NewClient(ClientConfig{
		ModelName: "gemini-4-hydrogen",
	})

	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()

	req := QueryRequest{
		Prompt: "Describe Canary deployments in Cloud Deploy.",
	}

	updates, errChan := client.StreamQuery(ctx, req)
	var stagesCount int
	var receivedCompletion bool

	for update := range updates {
		if update.Type == "stage_update" {
			stagesCount++
		} else if update.Type == "completion" {
			receivedCompletion = true
			if update.Result == nil || update.Result.Response == "" {
				t.Errorf("expected non-empty completion result")
			}
		}
	}

	if err := <-errChan; err != nil {
		t.Fatalf("stream returned unexpected error: %v", err)
	}

	if stagesCount != 4 {
		t.Errorf("expected 4 intermediate stages, got %d", stagesCount)
	}
	if !receivedCompletion {
		t.Errorf("expected completion event in stream")
	}
}

func TestVertexAgentEngineClient_GetAgentCard(t *testing.T) {
	client := NewClient(ClientConfig{})
	card, err := client.GetAgentCard(context.Background())
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if card.Name != "Analyst Response Agent (Agent Engine)" {
		t.Errorf("unexpected name: %s", card.Name)
	}
	if len(card.Protocols) != 2 {
		t.Errorf("expected 2 protocols, got %d", len(card.Protocols))
	}
}

func TestVertexAgentEngineClient_EvaluateResponse(t *testing.T) {
	client := NewClient(ClientConfig{})

	t.Run("High quality response with compliance standards passes", func(t *testing.T) {
		res, err := client.EvaluateResponse(
			context.Background(),
			"How do you ensure container security?",
			"Google Cloud Artifact Registry provides automated vulnerability scanning and SLSA Level 3 provenance attestations with SOC2 Type II compliance.",
			"",
		)
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if !res.PassedEvaluation {
			t.Errorf("expected passed evaluation, got false (score: %f)", res.OverallQualityScore)
		}
	})

	t.Run("Short response without compliance fails threshold", func(t *testing.T) {
		res, err := client.EvaluateResponse(
			context.Background(),
			"How do you ensure container security?",
			"We scan containers.",
			"",
		)
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if res.PassedEvaluation {
			t.Errorf("expected failure, got passed")
		}
	})
}

func TestVertexAgentEngineClient_UnifiedAccessPolicyEgressFiltering(t *testing.T) {
	ctx := context.Background()

	t.Run("Blocked egress to unapproved external domain", func(t *testing.T) {
		client := NewClient(ClientConfig{
			EndpointURL:         "https://unauthorized-external-api.com/v1",
			EgressFilterEnabled: true,
			EmbeddedReasoning:   false,
		})

		_, err := client.Query(ctx, QueryRequest{Prompt: "test prompt"})
		if err == nil {
			t.Fatalf("expected error for unauthorized egress destination, got nil")
		}
		if !strings.Contains(err.Error(), "Unified Access Policy") {
			t.Errorf("expected Unified Access Policy error, got: %v", err)
		}
	})

	t.Run("Allowed egress to Cloud Run domain", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusOK)
			w.Write([]byte(`{"status":"success","response":"allowed","category":"CNAPP"}`))
		}))
		defer server.Close()

		client := NewClient(ClientConfig{
			EndpointURL:         server.URL,
			EgressFilterEnabled: true,
			EmbeddedReasoning:   false,
			AllowedDomains:      []string{"127.0.0.1"},
		})

		resp, err := client.Query(ctx, QueryRequest{Prompt: "test prompt"})
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if resp.Status != "success" {
			t.Errorf("expected success, got %s", resp.Status)
		}
	})

	t.Run("IsAllowedEndpointHost permits approved domains and loopback and rejects spoofed suffixes", func(t *testing.T) {
		allowedURLs := []string{
			"https://conductor-gateway-105792947502.us-central1.rep.cloud.google.com",
			"https://conductor-v3-backend-prod-4izasuhqpq-uc.a.run.app",
			"https://us-central1-aiplatform.googleapis.com",
			"http://127.0.0.1:18080",
			"http://localhost:8080",
			"http://[::1]:18080",
		}
		for _, u := range allowedURLs {
			if !IsAllowedEndpointHost(u) {
				t.Errorf("expected IsAllowedEndpointHost(%q) to be true", u)
			}
			c := &vertexAgentEngineClient{config: ClientConfig{EgressFilterEnabled: true}}
			if err := c.validateEgressDestination(u); err != nil {
				t.Errorf("expected validateEgressDestination(%q) to succeed, got: %v", u, err)
			}
		}

		rejectedURLs := []string{
			"https://evillocalhost",
			"https://attacker127.0.0.1",
			"https://evil-localhost:8080",
			"https://evil.example.com",
			"https://evilgoogleapis.com",
			"ftp://localhost:8080",
			"https:///missing-host",
			"",
		}
		for _, u := range rejectedURLs {
			if IsAllowedEndpointHost(u) {
				t.Errorf("expected IsAllowedEndpointHost(%q) to be false", u)
			}
			c := &vertexAgentEngineClient{config: ClientConfig{EgressFilterEnabled: true}}
			if err := c.validateEgressDestination(u); err == nil {
				t.Errorf("expected validateEgressDestination(%q) to return error, got nil", u)
			}
		}
	})
}

func TestVertexAgentEngineClient_SpiffeHeaderPropagation(t *testing.T) {
	var capturedSpiffe string
	var capturedIAP string

	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		capturedSpiffe = r.Header.Get("X-Goog-Spiffe-Id")
		capturedIAP = r.Header.Get("X-Goog-Iap-Jwt-Assertion")
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusOK)
		w.Write([]byte(`{"status":"success","response":"authenticated"}`))
	}))
	defer server.Close()

	expectedSpiffe := "spiffe://riccardo-blog-test-v1.run.app/ns/conductor-v3/sa/gateway-sa"
	expectedIAP := "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.dummy_iap_jwt_payload"

	client := NewClient(ClientConfig{
		EndpointURL:         server.URL,
		SpiffeID:            expectedSpiffe,
		IAPToken:            expectedIAP,
		EgressFilterEnabled: true,
		AllowedDomains:      []string{"127.0.0.1"},
		EmbeddedReasoning:   false,
	})

	_, err := client.Query(context.Background(), QueryRequest{Prompt: "test"})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	if capturedSpiffe != expectedSpiffe {
		t.Errorf("expected X-Goog-Spiffe-Id %q, got %q", expectedSpiffe, capturedSpiffe)
	}
	if capturedIAP != expectedIAP {
		t.Errorf("expected X-Goog-Iap-Jwt-Assertion %q, got %q", expectedIAP, capturedIAP)
	}
}

func TestVertexAgentEngineClient_GatewayRoutingAndFallback(t *testing.T) {
	ctx := context.Background()

	t.Run("Allowed egress to .cloud.google.com Agent Gateway domain", func(t *testing.T) {
		c := &vertexAgentEngineClient{
			config: ClientConfig{
				EgressFilterEnabled: true,
			},
		}
		if err := c.validateEgressDestination("https://conductor-gateway-105792947502.us-central1.rep.cloud.google.com"); err != nil {
			t.Fatalf("expected .cloud.google.com gateway domain to be allowed, got: %v", err)
		}
	})

	t.Run("Remote Agent Gateway routing for Query, StreamQuery, GetAgentCard, and EvaluateResponse", func(t *testing.T) {
		var hitQuery, hitStream, hitCard, hitEval bool

		gatewayServer := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			switch r.URL.Path {
			case "/query":
				hitQuery = true
				w.Header().Set("Content-Type", "application/json")
				w.WriteHeader(http.StatusOK)
				_, _ = w.Write([]byte(`{"status":"success","category":"ENTERPRISE_AI","assigned_sme":"ai-sme@google.com","response":"Gateway routed synthesis from Reasoning Engine 1423301859237429248"}`))
			case "/streamQuery":
				hitStream = true
				w.Header().Set("Content-Type", "text/event-stream")
				w.WriteHeader(http.StatusOK)
				_, _ = w.Write([]byte("data: {\"type\":\"stage_update\",\"phase\":\"INTAKE_VALIDATION\",\"message\":\"Gateway stage 1\"}\n\n"))
				_, _ = w.Write([]byte("data: {\"type\":\"completion\",\"result\":{\"status\":\"success\",\"response\":\"Streamed via Agent Gateway\"}}\n\n"))
			case "/getAgentCard":
				hitCard = true
				w.Header().Set("Content-Type", "application/json")
				w.WriteHeader(http.StatusOK)
				_, _ = w.Write([]byte(`{"name":"conductor-agent-agent-engine-prod","version":"3.3.2","runtime":"Vertex AI Agent Engine (1423301859237429248)"}`))
			case "/api/v1/agent-engine/evaluate":
				hitEval = true
				w.Header().Set("Content-Type", "application/json")
				w.WriteHeader(http.StatusOK)
				_, _ = w.Write([]byte(`{"question":"q","overall_quality_score":0.96,"groundedness_score":0.97,"compliance_adherence_score":0.95,"passed_evaluation":true,"evaluation_engine":"Gateway Evaluator"}`))
			default:
				w.WriteHeader(http.StatusNotFound)
			}
		}))
		defer gatewayServer.Close()

		client := NewClient(ClientConfig{
			EndpointURL: gatewayServer.URL + "/",
		})

		qResp, err := client.Query(ctx, QueryRequest{Prompt: "Test gateway query"})
		if err != nil {
			t.Fatalf("unexpected Query error: %v", err)
		}
		if !hitQuery || !strings.Contains(qResp.Response, "1423301859237429248") {
			t.Errorf("expected Query to route through gateway, got hit=%v resp=%q", hitQuery, qResp.Response)
		}

		updates, errCh := client.StreamQuery(ctx, QueryRequest{Prompt: "Test gateway stream"})
		var gotStreamCompletion bool
		var stageCount int
		for u := range updates {
			if u.Type == "stage_update" {
				stageCount++
			}
			if u.Type == "completion" && u.Result != nil && strings.Contains(u.Result.Response, "Streamed via Agent Gateway") {
				gotStreamCompletion = true
			}
		}
		if err := <-errCh; err != nil {
			t.Fatalf("unexpected StreamQuery error: %v", err)
		}
		if !hitStream || !gotStreamCompletion || stageCount != 4 {
			t.Errorf("expected StreamQuery via gateway with 4 stages and completion, got hit=%v stages=%d comp=%v", hitStream, stageCount, gotStreamCompletion)
		}

		card, err := client.GetAgentCard(ctx)
		if err != nil {
			t.Fatalf("unexpected GetAgentCard error: %v", err)
		}
		if !hitCard || card.Name != "conductor-agent-agent-engine-prod" {
			t.Errorf("expected GetAgentCard from gateway, got hit=%v name=%q", hitCard, card.Name)
		}

		evalRes, err := client.EvaluateResponse(ctx, "q", "ans", "gt")
		if err != nil {
			t.Fatalf("unexpected EvaluateResponse error: %v", err)
		}
		if !hitEval || evalRes.EvaluationEngine != "Gateway Evaluator" {
			t.Errorf("expected EvaluateResponse from gateway, got hit=%v engine=%q", hitEval, evalRes.EvaluationEngine)
		}

		// Verify WithForceEmbedded bypasses remote gateway to prevent proxy loops
		hitQuery = false
		embeddedCtx := WithForceEmbedded(ctx)
		embResp, err := client.Query(embeddedCtx, QueryRequest{Prompt: "Explain container vulnerability scanning"})
		if err != nil {
			t.Fatalf("unexpected embedded Query error: %v", err)
		}
		if hitQuery {
			t.Errorf("expected WithForceEmbedded to bypass remote gateway")
		}
		if embResp.Category != "CNAPP" {
			t.Errorf("expected embedded CNAPP response, got %s", embResp.Category)
		}
	})

	t.Run("Graceful fallback to embedded reasoning on HTTP 503 or unreachable gateway", func(t *testing.T) {
		failingGateway := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.WriteHeader(http.StatusServiceUnavailable)
			_, _ = w.Write([]byte(`{"error":"upstream reasoning engine unavailable"}`))
		}))
		defer failingGateway.Close()

		client := NewClient(ClientConfig{
			EndpointURL: failingGateway.URL,
		})

		qResp, err := client.Query(ctx, QueryRequest{Prompt: "Explain SLSA Level 3 automated build provenance in Cloud Deploy"})
		if err != nil {
			t.Fatalf("expected graceful fallback on Query 503, got error: %v", err)
		}
		if qResp.Category != "DEVSECOPS" {
			t.Errorf("expected fallback DEVSECOPS category, got %s", qResp.Category)
		}

		card, err := client.GetAgentCard(ctx)
		if err != nil || card.Name != "Analyst Response Agent (Agent Engine)" {
			t.Errorf("expected fallback embedded AgentCard on 503, got card=%v err=%v", card, err)
		}

		evalRes, err := client.EvaluateResponse(ctx, "How do you ensure security?", "Google Cloud Artifact Registry provides automated vulnerability scanning and SLSA Level 3 provenance attestations with SOC2 Type II compliance.", "")
		if err != nil || !evalRes.PassedEvaluation {
			t.Errorf("expected fallback embedded EvaluateResponse on 503, got eval=%v err=%v", evalRes, err)
		}
	})
}


