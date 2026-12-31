package agent

import (
	"context"
	"errors"
	"math"
	"strings"
	"sync"
	"testing"

	"google.golang.org/genai"
)

func TestClassification(t *testing.T) {
	engine := NewConductorAgentEngine()

	tests := []struct {
		prompt           string
		expectedCategory string
		expectedSME      string
	}{
		{
			prompt:           "How do we configure agentless workload scanning and CSPM policies?",
			expectedCategory: "CNAPP",
			expectedSME:      "security-sme@google.com",
		},
		{
			prompt:           "Describe your multi-tier canary deployment pipeline and SLSA provenance.",
			expectedCategory: "DEVSECOPS",
			expectedSME:      "devops-sme@google.com",
		},
		{
			prompt:           "Explain Gemini RAG grounding, vector retrieval, and MCP tools.",
			expectedCategory: "ENTERPRISE_AI",
			expectedSME:      "ai-sme@google.com",
		},
	}

	for _, tt := range tests {
		cat, sme, conf := engine.ClassifyPrompt(tt.prompt)
		if cat != tt.expectedCategory {
			t.Errorf("Prompt '%s': expected category %s, got %s", tt.prompt, tt.expectedCategory, cat)
		}
		if sme != tt.expectedSME {
			t.Errorf("Prompt '%s': expected SME %s, got %s", tt.prompt, tt.expectedSME, sme)
		}
		if conf < 0.90 {
			t.Errorf("Prompt '%s': expected confidence >= 0.90, got %f", tt.prompt, conf)
		}
	}
}

func TestQuery(t *testing.T) {
	engine := NewConductorAgentEngine()
	ctx := context.Background()

	res, err := engine.Query(ctx, "Evaluate our CI/CD pipeline and SLSA Level 3 security gateways.")
	if err != nil {
		t.Fatalf("Query failed: %v", err)
	}

	if res.Category != "DEVSECOPS" {
		t.Errorf("Expected category DEVSECOPS, got %s", res.Category)
	}
	if res.AssignedSME != "devops-sme@google.com" {
		t.Errorf("Expected devops-sme@google.com, got %s", res.AssignedSME)
	}
	if len(res.Rubrics) == 0 {
		t.Errorf("Expected non-empty rubrics list")
	}
	if res.Version != "3.2.0-adk-go" {
		t.Errorf("Expected version 3.2.0-adk-go, got %s", res.Version)
	}
	if res.Runtime != "vertex-ai-agent-engine-adk-go" {
		t.Errorf("Expected runtime vertex-ai-agent-engine-adk-go, got %s", res.Runtime)
	}

	// Verify new ENTERPRISE_AI validation rubric
	aiTax, ok := engine.Taxonomies["ENTERPRISE_AI"]
	if !ok {
		t.Fatalf("Missing ENTERPRISE_AI taxonomy")
	}
	hasGovernance := false
	for _, r := range aiTax.Rubrics {
		if r == "Continuous Automated Governance" {
			hasGovernance = true
			break
		}
	}
	if !hasGovernance {
		t.Errorf("Expected 'Continuous Automated Governance' in ENTERPRISE_AI rubrics, got %v", aiTax.Rubrics)
	}
}

type recordedGenAICall struct {
	model  string
	prompt string
	cfg    *genai.GenerateContentConfig
}

type mockGenAIModelsClient struct {
	mu      sync.Mutex
	calls   []recordedGenAICall
	handler func(ctx context.Context, model string, prompt string, cfg *genai.GenerateContentConfig) (*genai.GenerateContentResponse, error)
}

func (m *mockGenAIModelsClient) GenerateContent(
	ctx context.Context,
	model string,
	contents []*genai.Content,
	config *genai.GenerateContentConfig,
) (*genai.GenerateContentResponse, error) {
	var prompt strings.Builder
	for _, c := range contents {
		if c == nil {
			continue
		}
		for _, p := range c.Parts {
			if p != nil {
				prompt.WriteString(p.Text)
			}
		}
	}
	m.mu.Lock()
	m.calls = append(m.calls, recordedGenAICall{
		model:  model,
		prompt: prompt.String(),
		cfg:    config,
	})
	m.mu.Unlock()

	if m.handler != nil {
		return m.handler(ctx, model, prompt.String(), config)
	}
	return textResponse("default mock response"), nil
}

func (m *mockGenAIModelsClient) snapshotCalls() []recordedGenAICall {
	m.mu.Lock()
	defer m.mu.Unlock()
	out := make([]recordedGenAICall, len(m.calls))
	copy(out, m.calls)
	return out
}

func textResponse(text string) *genai.GenerateContentResponse {
	return &genai.GenerateContentResponse{
		Candidates: []*genai.Candidate{
			{
				Content: &genai.Content{
					Role:  genai.RoleModel,
					Parts: []*genai.Part{{Text: text}},
				},
			},
		},
	}
}

func TestModelRouter_All15RolesPoliciesAndOverrides(t *testing.T) {
	expected := []struct {
		role         AgentRole
		phase        int
		stdModel     string
		longGAModel  string
		thinking     string
		escStdModel  string
		escLongModel string
		escThinking  string
	}{
		{RoleRFIDocumentParser, 1, "gemini-4-hydrogen", "gemini-3.5-flash-lite", "LOW", "", "", ""},
		{RoleCriteriaExtraction, 1, "gemini-4-neon", "gemini-4-argon", "HIGH", "", "", ""},
		{RolePortfolioMapping, 1, "gemini-4-neon", "gemini-4-argon", "MEDIUM", "", "", ""},
		{RoleGovernanceGoNoGo, 1, "gemini-4-neon", "gemini-4-argon", "HIGH", "", "", ""},
		{RoleSMERouting, 2, "gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "MINIMAL", "gemini-decision-1", "gemini-3.5-flash-lite", "MINIMAL"},
		{RoleNarrativeStrategy, 2, "gemini-4-neon", "gemini-4-argon", "HIGH", "", "", ""},
		{RoleCharterSynthesis, 3, "gemini-4-hydrogen", "gemini-3.5-flash-lite", "MEDIUM", "", "", ""},
		{RoleTimelineWorkback, 3, "deterministic", "deterministic", "", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "MINIMAL"},
		{RoleWorkbookClassifier, 4, "gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "MINIMAL", "", "", ""},
		{RoleVectorRetrieval, 4, "gemini-embedding-2", "gemini-embedding-2", "", "", "", ""},
		{RoleGroundedSynthesis, 4, "gemini-4-hydrogen", "gemini-3.5-flash-lite", "MEDIUM", "gemini-4-neon", "gemini-4-argon", "HIGH"},
		{RoleComplianceAudit, 4, "gemini-decision-1", "gemini-3.5-flash-lite", "", "gemini-4-neon", "gemini-4-argon", "HIGH"},
		{RoleDemoScriptArchitect, 5, "gemini-4-neon", "gemini-4-argon", "HIGH", "", "", ""},
		{RoleExecutiveReview, 6, "gemini-4-carbon", "gemini-4-argon", "HIGH", "", "", ""},
		{RoleOrchestratorChat, 7, "gemini-4-hydrogen", "gemini-3.5-flash-lite", "LOW", "", "", ""},
	}

	stdRouter := NewModelRouter(LifecyclePolicyStandard)
	allRoutes := stdRouter.ListAllRoutes()
	if len(allRoutes) != 15 {
		t.Fatalf("expected 15 canonical routes, got %d", len(allRoutes))
	}

	for _, tc := range expected {
		t.Run("standard/"+string(tc.role), func(t *testing.T) {
			r, err := stdRouter.Resolve(tc.role, false)
			if err != nil {
				t.Fatalf("Resolve(%s) failed: %v", tc.role, err)
			}
			if r.Phase != tc.phase || r.ModelID != tc.stdModel || r.ThinkingLevel != tc.thinking || r.LifecyclePolicy != LifecyclePolicyStandard {
				t.Errorf("unexpected standard route for %s: %+v", tc.role, r)
			}
			if tc.escStdModel != "" {
				re, err := stdRouter.Resolve(tc.role, true)
				if err != nil {
					t.Fatalf("Resolve(%s, escalate=true) failed: %v", tc.role, err)
				}
				if !re.Escalated || re.ModelID != tc.escStdModel || re.ThinkingLevel != tc.escThinking {
					t.Errorf("unexpected escalated standard route for %s: %+v", tc.role, re)
				}
			}
		})

		for _, alias := range []string{"long_ga_only", "long_ga", "regulated"} {
			t.Run(alias+"/"+string(tc.role), func(t *testing.T) {
				lr := NewModelRouter(alias)
				r, err := lr.Resolve(tc.role, false)
				if err != nil {
					t.Fatalf("Resolve(%s, %s) failed: %v", tc.role, alias, err)
				}
				if r.ModelID != tc.longGAModel || r.LifecyclePolicy != LifecyclePolicyLongGAOnly {
					t.Errorf("policy %s role %s: got model=%q policy=%q, want model=%q", alias, tc.role, r.ModelID, r.LifecyclePolicy, tc.longGAModel)
				}
				if tc.escLongModel != "" {
					re, err := lr.Resolve(tc.role, true)
					if err != nil {
						t.Fatalf("Resolve(%s, %s, escalate=true) failed: %v", tc.role, alias, err)
					}
					if !re.Escalated || re.ModelID != tc.escLongModel || re.ThinkingLevel != tc.escThinking {
						t.Errorf("policy %s escalated role %s: got %+v, want model=%q thinking=%q", alias, tc.role, re, tc.escLongModel, tc.escThinking)
					}
				}
			})
		}
	}

	t.Run("MODEL_OVERRIDE_<ROLE> overrides model selection", func(t *testing.T) {
		t.Setenv("MODEL_OVERRIDE_GROUNDED_SYNTHESIS", "gemini-4-carbon-custom")
		r, err := ResolveModelRoute("grounded_synthesis", "standard", true)
		if err != nil {
			t.Fatalf("ResolveModelRoute failed: %v", err)
		}
		if r.ModelID != "gemini-4-carbon-custom" || r.Lifecycle != "override" || !r.Escalated || r.ThinkingLevel != "HIGH" {
			t.Errorf("unexpected overridden route: %+v", r)
		}
	})

	t.Run("unknown role returns error", func(t *testing.T) {
		if _, err := stdRouter.ResolveByName("nonexistent_role", false); err == nil {
			t.Errorf("expected error for unknown role")
		}
	})
}

func TestConductorAgent_LiveGemini4RoutingAndEscalation(t *testing.T) {
	t.Run("high confidence routes sme_routing to Flash-Lite MINIMAL and grounded_synthesis to Hydrogen MEDIUM", func(t *testing.T) {
		mock := &mockGenAIModelsClient{
			handler: func(_ context.Context, model string, _ string, cfg *genai.GenerateContentConfig) (*genai.GenerateContentResponse, error) {
				if cfg != nil && cfg.ResponseMIMEType == "application/json" {
					// Include markdown fences to verify stripping.
					return textResponse("```json\n{\"category\": \"devsecops\", \"assigned_sme\": \"release-sme@google.com\", \"confidence\": 0.94}\n```"), nil
				}
				return textResponse("Google Cloud Build and Cloud Deploy provide SLSA Level 3 provenance and automated canary verification."), nil
			},
		}

		engine := NewConductorAgentEngineWithOptions(
			WithModelsClient(mock),
			WithLifecyclePolicy("standard"),
		)
		res, err := engine.Query(context.Background(), "Describe SLSA Level 3 attestation and automated canary rollbacks.")
		if err != nil {
			t.Fatalf("Query failed: %v", err)
		}

		if res.Category != "DEVSECOPS" || res.AssignedSME != "release-sme@google.com" || res.Confidence != 0.94 {
			t.Errorf("unexpected classification result: %+v", res)
		}
		if res.ModelID != "gemini-4-hydrogen" || res.Role != "grounded_synthesis" || res.ThinkingLevel != "MEDIUM" || res.Escalated {
			t.Errorf("expected non-escalated gemini-4-hydrogen MEDIUM route, got %+v", res)
		}
		if res.LifecyclePolicy != "standard" {
			t.Errorf("expected lifecycle_policy 'standard', got %q", res.LifecyclePolicy)
		}

		calls := mock.snapshotCalls()
		if len(calls) != 2 {
			t.Fatalf("expected 2 GenAI calls (sme_routing + grounded_synthesis), got %d", len(calls))
		}
		if calls[0].model != "gemini-3.5-flash-lite" || calls[0].cfg.ThinkingConfig == nil || calls[0].cfg.ThinkingConfig.ThinkingLevel != genai.ThinkingLevelMinimal {
			t.Errorf("unexpected sme_routing call: model=%q cfg=%+v", calls[0].model, calls[0].cfg)
		}
		if calls[1].model != "gemini-4-hydrogen" || calls[1].cfg.ThinkingConfig == nil || calls[1].cfg.ThinkingConfig.ThinkingLevel != genai.ThinkingLevelMedium {
			t.Errorf("unexpected grounded_synthesis call: model=%q cfg=%+v", calls[1].model, calls[1].cfg)
		}
	})

	t.Run("confidence below 0.85 auto-escalates to Neon HIGH (standard) and Argon HIGH (long_ga_only)", func(t *testing.T) {
		policies := []struct {
			policy    string
			wantModel string
		}{
			{policy: "standard", wantModel: "gemini-4-neon"},
			{policy: "long_ga_only", wantModel: "gemini-4-argon"},
			{policy: "regulated", wantModel: "gemini-4-argon"},
		}
		for _, tc := range policies {
			t.Run(tc.policy, func(t *testing.T) {
				mock := &mockGenAIModelsClient{
					handler: func(_ context.Context, _ string, _ string, cfg *genai.GenerateContentConfig) (*genai.GenerateContentResponse, error) {
						if cfg != nil && cfg.ResponseMIMEType == "application/json" {
							return textResponse(`{"category": "ENTERPRISE_AI", "assigned_sme": "", "confidence": 0.72}`), nil
						}
						return textResponse("Escalated synthesis grounded in Vertex AI Agent Engine documentation."), nil
					},
				}

				engine := NewConductorAgentEngineWithOptions(
					WithModelsClient(mock),
					WithLifecyclePolicy(tc.policy),
				)
				res, err := engine.Query(context.Background(), "How do multi-agent workflows enforce IAM boundaries?")
				if err != nil {
					t.Fatalf("Query failed: %v", err)
				}
				if !res.Escalated || res.ModelID != tc.wantModel || res.ThinkingLevel != "HIGH" {
					t.Errorf("policy=%s: expected escalated model %q HIGH, got %+v", tc.policy, tc.wantModel, res)
				}
				if res.AssignedSME != "ai-sme@google.com" {
					t.Errorf("blank assigned_sme should fall back to default SME 'ai-sme@google.com', got %q", res.AssignedSME)
				}
				calls := mock.snapshotCalls()
				if len(calls) != 2 || calls[1].model != tc.wantModel || calls[1].cfg.ThinkingConfig.ThinkingLevel != genai.ThinkingLevelHigh {
					t.Errorf("expected synthesis call on %q HIGH, got %+v", tc.wantModel, calls)
				}
			})
		}
	})

	t.Run("sanitizes unknown category, NaN/Inf, out-of-range confidence, and malformed JSON", func(t *testing.T) {
		cases := []struct {
			name          string
			rawJSON       string
			wantCategory  string
			wantConf      float64
			wantEscalated bool
		}{
			{
				name:          "unknown category falls back to CNAPP",
				rawJSON:       `{"category": "UNKNOWN_DOMAIN", "assigned_sme": "custom@google.com", "confidence": 0.91}`,
				wantCategory:  "CNAPP",
				wantConf:      0.91,
				wantEscalated: false,
			},
			{
				name:          "NaN confidence defaults to 0.5 and escalates",
				rawJSON:       `{"category": "CNAPP", "assigned_sme": "security-sme@google.com", "confidence": NaN}`,
				wantCategory:  "CNAPP",
				wantConf:      0.5,
				wantEscalated: true,
			},
			{
				name:          "Infinity string confidence defaults to 0.5 and escalates",
				rawJSON:       `{"category": "CNAPP", "assigned_sme": "security-sme@google.com", "confidence": "Infinity"}`,
				wantCategory:  "CNAPP",
				wantConf:      0.5,
				wantEscalated: true,
			},
			{
				name:          "confidence above 1.0 clamps to 1.0",
				rawJSON:       `{"category": "DEVSECOPS", "assigned_sme": "devops-sme@google.com", "confidence": 4.2}`,
				wantCategory:  "DEVSECOPS",
				wantConf:      1.0,
				wantEscalated: false,
			},
			{
				name:          "negative confidence clamps to 0.0 and escalates",
				rawJSON:       `{"category": "DEVSECOPS", "assigned_sme": "devops-sme@google.com", "confidence": -0.75}`,
				wantCategory:  "DEVSECOPS",
				wantConf:      0.0,
				wantEscalated: true,
			},
			{
				name:          "malformed JSON falls back to CNAPP at 0.5 and escalates",
				rawJSON:       `not-valid-json{{{`,
				wantCategory:  "CNAPP",
				wantConf:      0.5,
				wantEscalated: true,
			},
		}

		for _, tc := range cases {
			t.Run(tc.name, func(t *testing.T) {
				mock := &mockGenAIModelsClient{
					handler: func(_ context.Context, _ string, _ string, cfg *genai.GenerateContentConfig) (*genai.GenerateContentResponse, error) {
						if cfg != nil && cfg.ResponseMIMEType == "application/json" {
							return textResponse(tc.rawJSON), nil
						}
						return textResponse("Grounded response."), nil
					},
				}
				engine := NewConductorAgentEngineWithOptions(WithModelsClient(mock), WithLifecyclePolicy("standard"))
				res, err := engine.Query(context.Background(), "Evaluate workload security.")
				if err != nil {
					t.Fatalf("Query failed: %v", err)
				}
				if res.Category != tc.wantCategory || res.Confidence != tc.wantConf || res.Escalated != tc.wantEscalated {
					t.Errorf("got category=%q conf=%v escalated=%v; want category=%q conf=%v escalated=%v",
						res.Category, res.Confidence, res.Escalated, tc.wantCategory, tc.wantConf, tc.wantEscalated)
				}
			})
		}

		// Direct ClampConfidence NaN/Inf bounds verification
		if ClampConfidence(math.NaN()) != 0.5 || ClampConfidence(math.Inf(1)) != 0.5 || ClampConfidence(math.Inf(-1)) != 0.5 {
			t.Errorf("ClampConfidence must normalize NaN/Inf to 0.5")
		}
	})

	t.Run("empty prompts, context cancellation, and API errors", func(t *testing.T) {
		mock := &mockGenAIModelsClient{
			handler: func(_ context.Context, _ string, _ string, _ *genai.GenerateContentConfig) (*genai.GenerateContentResponse, error) {
				return nil, errors.New("upstream vertex 503 unavailable")
			},
		}
		engine := NewConductorAgentEngineWithOptions(WithModelsClient(mock), WithLifecyclePolicy("standard"))

		// Empty prompt returns safe guidance without calling modelsClient
		emptyRes, err := engine.Query(context.Background(), "   \t\n ")
		if err != nil {
			t.Fatalf("empty prompt returned error: %v", err)
		}
		if emptyRes.Category != "CNAPP" || emptyRes.Confidence != 0.0 || emptyRes.Response == "" {
			t.Errorf("unexpected empty prompt result: %+v", emptyRes)
		}
		if len(mock.snapshotCalls()) != 0 {
			t.Errorf("empty prompt must not invoke GenAI client")
		}

		// Context cancellation propagates cleanly
		canceledCtx, cancel := context.WithCancel(context.Background())
		cancel()
		if _, err := engine.Query(canceledCtx, "Evaluate CNAPP controls"); !errors.Is(err, context.Canceled) {
			t.Errorf("expected context.Canceled, got %v", err)
		}

		// Live API error propagates cleanly
		if _, err := engine.Query(context.Background(), "Evaluate CNAPP controls"); err == nil || !strings.Contains(err.Error(), "upstream vertex 503") {
			t.Errorf("expected propagated upstream error, got %v", err)
		}
	})

	t.Run("concurrent Query execution is race-safe", func(t *testing.T) {
		mock := &mockGenAIModelsClient{
			handler: func(_ context.Context, _ string, prompt string, cfg *genai.GenerateContentConfig) (*genai.GenerateContentResponse, error) {
				if cfg != nil && cfg.ResponseMIMEType == "application/json" {
					if strings.Contains(prompt, "low-conf") {
						return textResponse(`{"category": "CNAPP", "assigned_sme": "security-sme@google.com", "confidence": 0.60}`), nil
					}
					return textResponse(`{"category": "DEVSECOPS", "assigned_sme": "devops-sme@google.com", "confidence": 0.95}`), nil
				}
				return textResponse("Concurrent response for: " + prompt), nil
			},
		}
		engine := NewConductorAgentEngineWithOptions(WithModelsClient(mock), WithLifecyclePolicy("standard"))

		var wg sync.WaitGroup
		errCh := make(chan error, 16)
		for i := 0; i < 16; i++ {
			wg.Add(1)
			go func(idx int) {
				defer wg.Done()
				prompt := "high-conf pipeline check"
				wantEsc := false
				if idx%2 == 0 {
					prompt = "low-conf security check"
					wantEsc = true
				}
				res, err := engine.Query(context.Background(), prompt)
				if err != nil {
					errCh <- err
					return
				}
				if res.Escalated != wantEsc {
					errCh <- errors.New("unexpected escalation state under concurrency")
				}
			}(i)
		}
		wg.Wait()
		close(errCh)
		for err := range errCh {
			t.Fatalf("concurrent Query failure: %v", err)
		}
	})

	t.Run("malformed nil candidate/content/part and thought parts never panic in sme_routing or grounded_synthesis", func(t *testing.T) {
		malformedCases := []struct {
			name string
			resp *genai.GenerateContentResponse
		}{
			{name: "nil candidate", resp: &genai.GenerateContentResponse{Candidates: []*genai.Candidate{nil}}},
			{name: "nil content", resp: &genai.GenerateContentResponse{Candidates: []*genai.Candidate{{Content: nil}}}},
			{name: "nil part", resp: &genai.GenerateContentResponse{Candidates: []*genai.Candidate{{Content: &genai.Content{Parts: []*genai.Part{nil}}}}}},
			{name: "thought-only part", resp: &genai.GenerateContentResponse{Candidates: []*genai.Candidate{{Content: &genai.Content{Parts: []*genai.Part{{Text: "hidden thinking", Thought: true}}}}}}},
		}

		// 1. Malformed responses during sme_routing fall back cleanly without panic; synthesis succeeds.
		for _, tc := range malformedCases {
			t.Run("sme_routing/"+tc.name, func(t *testing.T) {
				mock := &mockGenAIModelsClient{
					handler: func(_ context.Context, _ string, _ string, cfg *genai.GenerateContentConfig) (*genai.GenerateContentResponse, error) {
						if cfg != nil && cfg.ResponseMIMEType == "application/json" {
							return tc.resp, nil
						}
						return textResponse("Safe grounded synthesis response."), nil
					},
				}
				engine := NewConductorAgentEngineWithOptions(WithModelsClient(mock), WithLifecyclePolicy("standard"))
				res, err := engine.Query(context.Background(), "Evaluate workload scanning.")
				if err != nil {
					t.Fatalf("expected graceful fallback on malformed sme_routing response, got err: %v", err)
				}
				if res.Category != "CNAPP" || !res.Escalated || res.Response != "Safe grounded synthesis response." {
					t.Errorf("unexpected fallback result: %+v", res)
				}
			})
		}

		// 2. Malformed responses during grounded_synthesis return clean error without panic.
		for _, tc := range malformedCases {
			t.Run("grounded_synthesis/"+tc.name, func(t *testing.T) {
				mock := &mockGenAIModelsClient{
					handler: func(_ context.Context, _ string, _ string, cfg *genai.GenerateContentConfig) (*genai.GenerateContentResponse, error) {
						if cfg != nil && cfg.ResponseMIMEType == "application/json" {
							return textResponse(`{"category":"DEVSECOPS","assigned_sme":"devops-sme@google.com","confidence":0.95}`), nil
						}
						return tc.resp, nil
					},
				}
				engine := NewConductorAgentEngineWithOptions(WithModelsClient(mock), WithLifecyclePolicy("standard"))
				_, err := engine.Query(context.Background(), "Evaluate SLSA pipelines.")
				if err == nil || !strings.Contains(err.Error(), "empty response") {
					t.Errorf("expected clean empty-response error on malformed synthesis payload, got: %v", err)
				}
			})
		}

		// 3. Mixed [nil, Thought, validText] works cleanly in BOTH sme_routing and grounded_synthesis.
		t.Run("mixed_nil_thought_and_valid_parts", func(t *testing.T) {
			mock := &mockGenAIModelsClient{
				handler: func(_ context.Context, _ string, _ string, cfg *genai.GenerateContentConfig) (*genai.GenerateContentResponse, error) {
					if cfg != nil && cfg.ResponseMIMEType == "application/json" {
						return &genai.GenerateContentResponse{
							Candidates: []*genai.Candidate{
								nil,
								{Content: nil},
								{
									Content: &genai.Content{
										Parts: []*genai.Part{
											nil,
											{Text: `{"category":"WRONG"}`, Thought: true},
											{Text: `{"category":"ENTERPRISE_AI","assigned_sme":"ai-sme@google.com","confidence":0.93}`},
										},
									},
								},
							},
						}, nil
					}
					return &genai.GenerateContentResponse{
						Candidates: []*genai.Candidate{
							nil,
							{
								Content: &genai.Content{
									Parts: []*genai.Part{
										nil,
										{Text: "internal scratchpad", Thought: true},
										{Text: "Verified Gemini 4 grounded synthesis."},
									},
								},
							},
						},
					}, nil
				},
			}
			engine := NewConductorAgentEngineWithOptions(WithModelsClient(mock), WithLifecyclePolicy("standard"))
			res, err := engine.Query(context.Background(), "Describe RAG grounding.")
			if err != nil {
				t.Fatalf("unexpected error with mixed valid/nil/thought parts: %v", err)
			}
			if res.Category != "ENTERPRISE_AI" || res.Response != "Verified Gemini 4 grounded synthesis." {
				t.Errorf("unexpected mixed-part response: %+v", res)
			}
		})
	})
}
