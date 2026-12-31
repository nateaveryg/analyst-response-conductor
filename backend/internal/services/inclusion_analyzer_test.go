package services

import (
	"context"
	"errors"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/google/uuid"
	sdk "google.golang.org/genai"

	"github.com/google/rficonductorv2/backend/internal/db"
)

type recordedGenAIRequest struct {
	model string
	cfg   *sdk.GenerateContentConfig
}

type mockInclusionGenAIClient struct {
	mu      sync.Mutex
	calls   []recordedGenAIRequest
	handler func(ctx context.Context, model string, contents []*sdk.Content, cfg *sdk.GenerateContentConfig) (*sdk.GenerateContentResponse, error)
}

func (m *mockInclusionGenAIClient) GenerateContent(
	ctx context.Context,
	model string,
	contents []*sdk.Content,
	cfg *sdk.GenerateContentConfig,
) (*sdk.GenerateContentResponse, error) {
	m.mu.Lock()
	m.calls = append(m.calls, recordedGenAIRequest{model: model, cfg: cfg})
	m.mu.Unlock()
	if m.handler != nil {
		return m.handler(ctx, model, contents, cfg)
	}
	return nil, errors.New("no handler configured")
}

func (m *mockInclusionGenAIClient) EmbedContent(
	_ context.Context,
	_ string,
	_ []*sdk.Content,
	_ *sdk.EmbedContentConfig,
) (*sdk.EmbedContentResponse, error) {
	return nil, errors.New("EmbedContent not expected in InclusionAnalyzer")
}

func genaiTextResp(text string) *sdk.GenerateContentResponse {
	return &sdk.GenerateContentResponse{
		Candidates: []*sdk.Candidate{
			{
				Content: &sdk.Content{
					Role:  sdk.RoleModel,
					Parts: []*sdk.Part{{Text: text}},
				},
			},
		},
	}
}

func TestInclusionAnalyzer_LiveGemini4CriteriaRoutingAndParsing(t *testing.T) {
	ctx := context.Background()
	repo := db.NewRepository(&db.Database{Pool: nil})

	t.Run("standard policy routes criteria_extraction to gemini-4-neon HIGH and strips markdown fences", func(t *testing.T) {
		mockClient := &mockInclusionGenAIClient{
			handler: func(_ context.Context, _ string, _ []*sdk.Content, _ *sdk.GenerateContentConfig) (*sdk.GenerateContentResponse, error) {
				return genaiTextResp("```json\n" + `{
					"report_name": "Gartner Magic Quadrant for AI Code Assistants 2026",
					"ga_cutoff_date": "2025-12-31",
					"revenue_floor_usd": 40000000,
					"cagr_floor_percentage": 50.0,
					"logo_floor_count": 700,
					"market_definition": "Enterprise AI Coding & DevSecOps Suites",
					"exclusion_criteria": ["Preview-only offerings", "Deprecated tools"]
				}` + "\n```"), nil
			},
		}

		analyzer := NewInclusionAnalyzerWithGenAI(repo, mockClient, "standard")
		matrix := analyzer.AnalyzeInclusion(ctx, "Welcome packet: GA cutoff 2025-12-31, >= 700 logos or >= $40M ARR with 50% CAGR.")

		if len(mockClient.calls) != 1 {
			t.Fatalf("expected 1 GenerateContent call, got %d", len(mockClient.calls))
		}
		call := mockClient.calls[0]
		if call.model != "gemini-4-neon" {
			t.Errorf("expected standard model 'gemini-4-neon', got %q", call.model)
		}
		if call.cfg == nil || call.cfg.ResponseMIMEType != "application/json" {
			t.Errorf("expected ResponseMIMEType application/json, got %+v", call.cfg)
		}
		if call.cfg.ThinkingConfig == nil || call.cfg.ThinkingConfig.ThinkingLevel != sdk.ThinkingLevelHigh {
			t.Errorf("expected ThinkingLevel HIGH, got %+v", call.cfg.ThinkingConfig)
		}

		if matrix.ModelUsed != "gemini-4-neon" || matrix.LifecyclePolicy != "standard" {
			t.Errorf("unexpected ModelUsed/LifecyclePolicy: %q / %q", matrix.ModelUsed, matrix.LifecyclePolicy)
		}
		if matrix.ReportName != "Gartner Magic Quadrant for AI Code Assistants 2026" {
			t.Errorf("unexpected ReportName: %q", matrix.ReportName)
		}
		if matrix.Criteria.GACutoffDate.Format("2006-01-02") != "2025-12-31" ||
			matrix.Criteria.LogoFloorCount != 700 ||
			matrix.Criteria.RevenueFloorUSD != 40_000_000 ||
			matrix.Criteria.CAGRFloorPercentage != 50.0 {
			t.Errorf("extracted criteria mismatch: %+v", matrix.Criteria)
		}
		if len(matrix.Criteria.ExclusionCriteria) != 2 {
			t.Errorf("expected 2 exclusion criteria, got %+v", matrix.Criteria.ExclusionCriteria)
		}
		if matrix.StrategicAction != "PROCEED WITH PARTICIPATION" || matrix.TotalQualifyingCount == 0 {
			t.Errorf("expected qualifying GA offerings, got action=%q count=%d", matrix.StrategicAction, matrix.TotalQualifyingCount)
		}
	})

	t.Run("long_ga_only policy routes criteria_extraction to gemini-4-argon", func(t *testing.T) {
		mockClient := &mockInclusionGenAIClient{
			handler: func(_ context.Context, _ string, _ []*sdk.Content, _ *sdk.GenerateContentConfig) (*sdk.GenerateContentResponse, error) {
				return genaiTextResp(`{"report_name": "Regulated Cloud MQ 2026"}`), nil
			},
		}

		analyzer := NewInclusionAnalyzerWithGenAI(repo, mockClient, "long_ga_only")
		matrix := analyzer.AnalyzeInclusion(ctx, "Regulated Cloud MQ packet")

		if len(mockClient.calls) != 1 || mockClient.calls[0].model != "gemini-4-argon" {
			t.Fatalf("expected gemini-4-argon under long_ga_only, got %+v", mockClient.calls)
		}
		if matrix.ModelUsed != "gemini-4-argon" || matrix.LifecyclePolicy != "long_ga_only" {
			t.Errorf("expected argon/long_ga_only metadata, got %q/%q", matrix.ModelUsed, matrix.LifecyclePolicy)
		}
	})

	t.Run("MODEL_OVERRIDE_CRITERIA_EXTRACTION overrides criteria model", func(t *testing.T) {
		t.Setenv("MODEL_OVERRIDE_CRITERIA_EXTRACTION", "gemini-4-carbon-override")
		mockClient := &mockInclusionGenAIClient{
			handler: func(_ context.Context, _ string, _ []*sdk.Content, _ *sdk.GenerateContentConfig) (*sdk.GenerateContentResponse, error) {
				return genaiTextResp(`{"report_name": "Override Test MQ"}`), nil
			},
		}
		analyzer := NewInclusionAnalyzerWithGenAI(repo, mockClient, "standard")
		matrix := analyzer.AnalyzeInclusion(ctx, "Override packet")
		if len(mockClient.calls) != 1 || mockClient.calls[0].model != "gemini-4-carbon-override" {
			t.Fatalf("expected env override model, got %+v", mockClient.calls)
		}
		if matrix.ModelUsed != "gemini-4-carbon-override" {
			t.Errorf("expected ModelUsed 'gemini-4-carbon-override', got %q", matrix.ModelUsed)
		}
	})

	t.Run("validates out-of-range fields and falls back cleanly on API error or invalid JSON", func(t *testing.T) {
		// Out-of-bounds values should keep baseline defaults
		boundsMock := &mockInclusionGenAIClient{
			handler: func(_ context.Context, _ string, _ []*sdk.Content, _ *sdk.GenerateContentConfig) (*sdk.GenerateContentResponse, error) {
				return genaiTextResp(`{
					"ga_cutoff_date": "1850-01-01",
					"revenue_floor_usd": -500,
					"cagr_floor_percentage": 99999,
					"logo_floor_count": -10
				}`), nil
			},
		}
		mBounds := NewInclusionAnalyzerWithGenAI(repo, boundsMock, "standard").AnalyzeInclusion(ctx, "out of bounds")
		if mBounds.Criteria.GACutoffDate.Format("2006-01-02") != "2026-06-01" ||
			mBounds.Criteria.RevenueFloorUSD != 25_000_000 ||
			mBounds.Criteria.CAGRFloorPercentage != 40.0 ||
			mBounds.Criteria.LogoFloorCount != 500 {
			t.Errorf("out-of-bounds fields should retain defaults, got %+v", mBounds.Criteria)
		}

		// API error fallback
		errMock := &mockInclusionGenAIClient{
			handler: func(_ context.Context, _ string, _ []*sdk.Content, _ *sdk.GenerateContentConfig) (*sdk.GenerateContentResponse, error) {
				return nil, errors.New("vertex 503 unavailable")
			},
		}
		mErr := NewInclusionAnalyzerWithGenAI(repo, errMock, "standard").AnalyzeInclusion(ctx, "api error")
		if mErr.ReportName != "DevSecOps Platforms, 2026" || mErr.TotalQualifyingCount == 0 {
			t.Errorf("API error should fall back gracefully to baseline criteria and evaluate products, got %+v", mErr)
		}

		// Malformed JSON fallback
		badJSONMock := &mockInclusionGenAIClient{
			handler: func(_ context.Context, _ string, _ []*sdk.Content, _ *sdk.GenerateContentConfig) (*sdk.GenerateContentResponse, error) {
				return genaiTextResp("{broken json"), nil
			},
		}
		mBad := NewInclusionAnalyzerWithGenAI(repo, badJSONMock, "standard").AnalyzeInclusion(ctx, "bad json")
		if mBad.ReportName != "DevSecOps Platforms, 2026" || mBad.Criteria.LogoFloorCount != 500 {
			t.Errorf("malformed JSON should fall back to baseline criteria, got %+v", mBad.Criteria)
		}
	})
}

func TestInclusionAnalyzer_DynamicEligibilityOptionAOptionBAndGAGates(t *testing.T) {
	criteria := InclusionCriteria{
		GACutoffDate:        time.Date(2026, 6, 1, 0, 0, 0, 0, time.UTC),
		RevenueFloorUSD:     25_000_000,
		CAGRFloorPercentage: 40.0,
		LogoFloorCount:      500,
	}
	gaBefore := time.Date(2025, 1, 15, 0, 0, 0, 0, time.UTC)
	gaAfter := time.Date(2026, 9, 1, 0, 0, 0, 0, time.UTC)

	tests := []struct {
		name         string
		product      *db.Product
		wantEligible bool
		wantRole     string
	}{
		{
			name: "passes Option A logo floor only (low revenue/CAGR)",
			product: &db.Product{
				ID: uuid.New(), Name: "Option A Offering (Standard GA)",
				CurrentGADate: &gaBefore, TotalRevenueUSD: 5_000_000, CAGRPercentage: 10.0, EnterpriseCustomerCount: 600,
			},
			wantEligible: true,
			wantRole:     "Qualifying Core Offering",
		},
		{
			name: "passes Option B revenue+CAGR floor only (low logo count)",
			product: &db.Product{
				ID: uuid.New(), Name: "Option B Offering (Standard GA)",
				CurrentGADate: &gaBefore, TotalRevenueUSD: 30_000_000, CAGRPercentage: 55.0, EnterpriseCustomerCount: 150,
			},
			wantEligible: true,
			wantRole:     "Qualifying Core Offering",
		},
		{
			name: "fails Preview status despite strong scale -> Waiver role",
			product: &db.Product{
				ID: uuid.New(), Name: "Gemini Code Assist Agent Mode (Preview)",
				CurrentGADate: &gaBefore, TotalRevenueUSD: 80_000_000, CAGRPercentage: 120.0, EnterpriseCustomerCount: 1200,
			},
			wantEligible: false,
			wantRole:     "Waiver / Stage 2 Roadmap Module",
		},
		{
			name: "fails GA cutoff date after threshold -> Waiver role",
			product: &db.Product{
				ID: uuid.New(), Name: "Future GA Product",
				CurrentGADate: &gaAfter, TotalRevenueUSD: 60_000_000, CAGRPercentage: 80.0, EnterpriseCustomerCount: 900,
			},
			wantEligible: false,
			wantRole:     "Waiver / Stage 2 Roadmap Module",
		},
		{
			name: "fails Deprecated status -> Exclude role",
			product: &db.Product{
				ID: uuid.New(), Name: "Cloud Legacy Code Helper (Deprecated)",
				CurrentGADate: &gaBefore, TotalRevenueUSD: 90_000_000, CAGRPercentage: 50.0, EnterpriseCustomerCount: 900,
			},
			wantEligible: false,
			wantRole:     "Exclude from Evaluation",
		},
		{
			name: "fails both Option A and Option B scale floors -> Exclude role",
			product: &db.Product{
				ID: uuid.New(), Name: "Small Niche Tool (Standard GA)",
				CurrentGADate: &gaBefore, TotalRevenueUSD: 10_000_000, CAGRPercentage: 45.0, EnterpriseCustomerCount: 200,
			},
			wantEligible: false,
			wantRole:     "Exclude from Evaluation",
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			flagship := false
			got := evaluateProductEligibility(tc.product, criteria, &flagship)
			if got.IsEligible != tc.wantEligible {
				t.Errorf("IsEligible = %v, want %v (reason: %s)", got.IsEligible, tc.wantEligible, got.OutcomeReason)
			}
			if got.RecommendedRole != tc.wantRole {
				t.Errorf("RecommendedRole = %q, want %q", got.RecommendedRole, tc.wantRole)
			}
		})
	}

	// Verify full AnalyzeInclusion against seeded 16-product portfolio classifies 14 GA eligible + 2 ineligible (Preview + Deprecated)
	repo := db.NewRepository(&db.Database{Pool: nil})
	matrix := NewInclusionAnalyzer(repo).AnalyzeInclusion(context.Background(), "Baseline portfolio evaluation")
	if len(matrix.EligibleProducts) != 14 || len(matrix.IneligibleProducts) != 2 {
		t.Errorf("expected 14 eligible and 2 ineligible seeded products, got %d eligible / %d ineligible",
			len(matrix.EligibleProducts), len(matrix.IneligibleProducts))
	}
}

func TestInclusionAnalyzer_SynthesizeGovernanceRationale(t *testing.T) {
	ctx := context.Background()
	repo := db.NewRepository(&db.Database{Pool: nil})

	mockClient := &mockInclusionGenAIClient{
		handler: func(_ context.Context, model string, _ []*sdk.Content, cfg *sdk.GenerateContentConfig) (*sdk.GenerateContentResponse, error) {
			if model != "gemini-4-neon" || cfg.ThinkingConfig == nil || cfg.ThinkingConfig.ThinkingLevel != sdk.ThinkingLevelHigh {
				t.Errorf("governance_go_no_go expected gemini-4-neon HIGH, got model=%q cfg=%+v", model, cfg)
			}
			return genaiTextResp("Proceed with Gartner MQ participation using 14 GA offerings. Isolate Preview capabilities behind a dual-custody waiver."), nil
		},
	}

	analyzer := NewInclusionAnalyzerWithGenAI(repo, mockClient, "standard")
	matrix := NewInclusionAnalyzer(repo).AnalyzeInclusion(ctx, "Baseline")

	rationale, err := analyzer.SynthesizeGovernanceRationale(ctx, matrix)
	if err != nil {
		t.Fatalf("SynthesizeGovernanceRationale failed: %v", err)
	}
	if !strings.Contains(rationale, "Proceed with Gartner MQ participation") {
		t.Errorf("unexpected rationale: %q", rationale)
	}
	if _, err := analyzer.SynthesizeGovernanceRationale(ctx, nil); err == nil {
		t.Errorf("expected error for nil matrix")
	}
}

func TestInclusionAnalyzer_FloatLogoFloorCountAndProductCAGRReason(t *testing.T) {
	ctx := context.Background()
	repo := db.NewRepository(&db.Database{Pool: nil})

	t.Run("parses float JSON logo_floor_count (500.0) without discarding extracted criteria", func(t *testing.T) {
		mockClient := &mockInclusionGenAIClient{
			handler: func(_ context.Context, _ string, _ []*sdk.Content, _ *sdk.GenerateContentConfig) (*sdk.GenerateContentResponse, error) {
				return genaiTextResp(`{
					"report_name": "Forrester Wave Cloud Platforms 2026",
					"ga_cutoff_date": "2026-03-01",
					"revenue_floor_usd": 30000000.0,
					"cagr_floor_percentage": 45.0,
					"logo_floor_count": 500.0,
					"market_definition": "Enterprise Cloud Platforms"
				}`), nil
			},
		}

		matrix := NewInclusionAnalyzerWithGenAI(repo, mockClient, "standard").AnalyzeInclusion(ctx, "Float logo count test")
		if matrix.ReportName != "Forrester Wave Cloud Platforms 2026" {
			t.Fatalf("float logo_floor_count caused criteria payload to be discarded; got report %q", matrix.ReportName)
		}
		if matrix.Criteria.LogoFloorCount != 500 {
			t.Errorf("expected LogoFloorCount == 500, got %d", matrix.Criteria.LogoFloorCount)
		}
		if matrix.Criteria.GACutoffDate.Format("2006-01-02") != "2026-03-01" || matrix.Criteria.RevenueFloorUSD != 30_000_000 {
			t.Errorf("extracted criteria fields mismatch: %+v", matrix.Criteria)
		}
	})

	t.Run("ineligible product OutcomeReason reports actual product CAGR instead of criteria CAGR floor", func(t *testing.T) {
		criteria := InclusionCriteria{
			GACutoffDate:        time.Date(2026, 6, 1, 0, 0, 0, 0, time.UTC),
			RevenueFloorUSD:     25_000_000,
			CAGRFloorPercentage: 40.0,
			LogoFloorCount:      500,
		}
		gaDate := time.Date(2024, 1, 10, 0, 0, 0, 0, time.UTC)
		flagship := false
		eval := evaluateProductEligibility(&db.Product{
			ID:                      uuid.New(),
			Name:                    "Low Growth Offering (Standard GA)",
			CurrentGADate:           &gaDate,
			TotalRevenueUSD:         12_000_000,
			CAGRPercentage:          17.5,
			EnterpriseCustomerCount: 120,
		}, criteria, &flagship)

		if eval.IsEligible {
			t.Fatalf("expected offering to be ineligible")
		}
		if !strings.Contains(eval.OutcomeReason, "$12.0M / 17.5%") {
			t.Errorf("expected OutcomeReason to report actual product revenue/CAGR ($12.0M / 17.5%%), got: %q", eval.OutcomeReason)
		}
		if strings.Contains(eval.OutcomeReason, "$12.0M / 40.0%") {
			t.Errorf("OutcomeReason must not pair product revenue with criteria CAGRFloorPercentage (40.0%%): %q", eval.OutcomeReason)
		}
	})
}
