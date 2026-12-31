package services

import (
	"context"
	"encoding/json"
	"fmt"
	"log/slog"
	"math"
	"strings"
	"time"

	"github.com/google/uuid"
	sdk "google.golang.org/genai"

	"github.com/google/rficonductorv2/backend/internal/db"
	internalgenai "github.com/google/rficonductorv2/backend/internal/genai"
)

type InclusionCriteria struct {
	GACutoffDate        time.Time `json:"ga_cutoff_date"`
	RevenueFloorUSD     float64   `json:"revenue_floor_usd"`
	CAGRFloorPercentage float64   `json:"cagr_floor_percentage"`
	LogoFloorCount      int       `json:"logo_floor_count"`
	MarketDefinition    string    `json:"market_definition"`
	ExclusionCriteria   []string  `json:"exclusion_criteria,omitempty"`
}

type ProductEligibility struct {
	Name            string  `json:"product_name"`
	TotalRevenueUSD float64 `json:"total_revenue_usd"`
	CAGRPercentage  float64 `json:"cagr_percentage"`
	CustomerCount   int     `json:"customer_count"`
	GADate          string  `json:"ga_date"`
	IsEligible      bool    `json:"is_eligible"`
	OutcomeReason   string  `json:"outcome_reason"`
	RecommendedRole string  `json:"recommended_role"`
}

type InclusionMatrix struct {
	EvaluationID         uuid.UUID            `json:"evaluation_id"`
	ReportName           string               `json:"report_name"`
	StrategicAction      string               `json:"strategic_action"` // PROCEED WITH PARTICIPATION, DECLINE DUE TO SCORE RISK
	StrategicRationale   string               `json:"strategic_rationale,omitempty"`
	ModelUsed            string               `json:"model_used,omitempty"`
	LifecyclePolicy      string               `json:"lifecycle_policy,omitempty"`
	Criteria             InclusionCriteria    `json:"criteria"`
	EligibleProducts     []ProductEligibility `json:"eligible_products"`
	IneligibleProducts   []ProductEligibility `json:"ineligible_products"`
	TotalQualifyingCount int                  `json:"total_qualifying_count"`
}

type InclusionAnalyzer struct {
	repo            *db.Repository
	genaiClient     internalgenai.Client
	lifecyclePolicy string
}

func NewInclusionAnalyzer(repo *db.Repository) *InclusionAnalyzer {
	return NewInclusionAnalyzerWithGenAI(repo, nil, "")
}

// NewInclusionAnalyzerWithGenAI wires live Vertex AI Gemini 4 criteria extraction
// aligned with the 15-role ModelRouter alongside Cloud SQL product portfolio evaluation.
func NewInclusionAnalyzerWithGenAI(
	repo *db.Repository,
	client internalgenai.Client,
	lifecyclePolicy string,
) *InclusionAnalyzer {
	return &InclusionAnalyzer{
		repo:            repo,
		genaiClient:     client,
		lifecyclePolicy: strings.TrimSpace(lifecyclePolicy),
	}
}

type extractedCriteriaPayload struct {
	ReportName          *string  `json:"report_name"`
	GACutoffDate        *string  `json:"ga_cutoff_date"`
	RevenueFloorUSD     *float64 `json:"revenue_floor_usd"`
	CAGRFloorPercentage *float64 `json:"cagr_floor_percentage"`
	LogoFloorCount      *float64 `json:"logo_floor_count"`
	MarketDefinition    *string  `json:"market_definition"`
	ExclusionCriteria   []string `json:"exclusion_criteria"`
}

func defaultInclusionCriteria() (string, InclusionCriteria) {
	return "DevSecOps Platforms, 2026", InclusionCriteria{
		GACutoffDate:        time.Date(2026, 6, 1, 0, 0, 0, 0, time.UTC),
		RevenueFloorUSD:     25_000_000,
		CAGRFloorPercentage: 40.0,
		LogoFloorCount:      500,
		MarketDefinition:    "Universal AI Code Assistants & DevSecOps Platforms",
	}
}

func stripMarkdownJSONFence(raw string) string {
	trimmed := strings.TrimSpace(raw)
	if !strings.HasPrefix(trimmed, "```") {
		return trimmed
	}
	// Strip opening ``` or ```json line
	if idx := strings.Index(trimmed, "\n"); idx != -1 {
		trimmed = trimmed[idx+1:]
	} else {
		trimmed = strings.TrimPrefix(trimmed, "```json")
		trimmed = strings.TrimPrefix(trimmed, "```")
	}
	trimmed = strings.TrimSpace(trimmed)
	if strings.HasSuffix(trimmed, "```") {
		trimmed = strings.TrimSuffix(trimmed, "```")
	}
	return strings.TrimSpace(trimmed)
}

func parseCriteriaDate(raw string) (time.Time, bool) {
	trimmed := strings.TrimSpace(raw)
	if trimmed == "" {
		return time.Time{}, false
	}
	layouts := []string{"2006-01-02", time.RFC3339, "2006/01/02"}
	for _, layout := range layouts {
		if t, err := time.Parse(layout, trimmed); err == nil {
			utc := t.UTC()
			if utc.Year() >= 2000 && utc.Year() <= 2100 {
				return time.Date(utc.Year(), utc.Month(), utc.Day(), 0, 0, 0, 0, time.UTC), true
			}
		}
	}
	return time.Time{}, false
}

func (a *InclusionAnalyzer) extractCriteriaWithGenAI(
	ctx context.Context,
	rawText string,
	route ModelRoute,
	baseReport string,
	baseCriteria InclusionCriteria,
) (string, InclusionCriteria) {
	if a.genaiClient == nil {
		return baseReport, baseCriteria
	}

	prompt := fmt.Sprintf(`Extract structured analyst report inclusion criteria from the following welcome packet or evaluation notes.
Return ONLY a JSON object matching this exact schema:
{
  "report_name": "string",
  "ga_cutoff_date": "YYYY-MM-DD",
  "revenue_floor_usd": 25000000,
  "cagr_floor_percentage": 40.0,
  "logo_floor_count": 500,
  "market_definition": "string",
  "exclusion_criteria": ["string"]
}

Source text:
%s`, strings.TrimSpace(rawText))

	temp := float32(0.1)
	cfg := &sdk.GenerateContentConfig{
		ResponseMIMEType: "application/json",
		ThinkingConfig:   internalgenai.BuildThinkingConfig(route.ThinkingLevel),
		Temperature:      &temp,
	}

	resp, err := a.genaiClient.GenerateContent(ctx, route.ModelID, sdk.Text(prompt), cfg)
	if err != nil {
		slog.Warn("Gemini 4 criteria extraction failed; using baseline criteria defaults",
			"model", route.ModelID,
			"lifecycle_policy", route.LifecyclePolicy,
			"error", err,
		)
		return baseReport, baseCriteria
	}

	cleaned := stripMarkdownJSONFence(internalgenai.ExtractText(resp))
	if cleaned == "" {
		slog.Warn("Gemini 4 criteria extraction returned empty payload; using baseline criteria defaults",
			"model", route.ModelID,
		)
		return baseReport, baseCriteria
	}

	var parsed extractedCriteriaPayload
	if err := json.Unmarshal([]byte(cleaned), &parsed); err != nil {
		slog.Warn("Gemini 4 criteria extraction returned invalid JSON; using baseline criteria defaults",
			"model", route.ModelID,
			"error", err,
		)
		return baseReport, baseCriteria
	}

	reportName := baseReport
	criteria := baseCriteria

	if parsed.ReportName != nil && strings.TrimSpace(*parsed.ReportName) != "" {
		reportName = strings.TrimSpace(*parsed.ReportName)
	}
	if parsed.GACutoffDate != nil {
		if dt, ok := parseCriteriaDate(*parsed.GACutoffDate); ok {
			criteria.GACutoffDate = dt
		}
	}
	if parsed.RevenueFloorUSD != nil {
		v := *parsed.RevenueFloorUSD
		if !math.IsNaN(v) && !math.IsInf(v, 0) && v >= 0 && v <= 1e12 {
			criteria.RevenueFloorUSD = v
		}
	}
	if parsed.CAGRFloorPercentage != nil {
		v := *parsed.CAGRFloorPercentage
		if !math.IsNaN(v) && !math.IsInf(v, 0) && v >= 0 && v <= 1000 {
			criteria.CAGRFloorPercentage = v
		}
	}
	if parsed.LogoFloorCount != nil {
		v := *parsed.LogoFloorCount
		if !math.IsNaN(v) && !math.IsInf(v, 0) && v >= 0 && v <= 1_000_000 {
			criteria.LogoFloorCount = int(math.Round(v))
		}
	}
	if parsed.MarketDefinition != nil && strings.TrimSpace(*parsed.MarketDefinition) != "" {
		criteria.MarketDefinition = strings.TrimSpace(*parsed.MarketDefinition)
	}
	if len(parsed.ExclusionCriteria) > 0 {
		cleanExclusions := make([]string, 0, len(parsed.ExclusionCriteria))
		for _, item := range parsed.ExclusionCriteria {
			if trimmed := strings.TrimSpace(item); trimmed != "" {
				cleanExclusions = append(cleanExclusions, trimmed)
			}
		}
		if len(cleanExclusions) > 0 {
			criteria.ExclusionCriteria = cleanExclusions
		}
	}

	return reportName, criteria
}

func evaluateProductEligibility(p *db.Product, criteria InclusionCriteria, flagshipAssigned *bool) ProductEligibility {
	nameLower := strings.ToLower(p.Name)
	isPreview := strings.Contains(nameLower, "preview") || strings.Contains(nameLower, "pre-ga")
	isDeprecated := strings.Contains(nameLower, "deprecated") || strings.Contains(nameLower, "legacy")

	gaDateStr := "TBD"
	hasValidGADate := false
	if p.CurrentGADate != nil {
		gaUTC := p.CurrentGADate.UTC()
		gaDateStr = gaUTC.Format("2006-01-02")
		hasValidGADate = !gaUTC.After(criteria.GACutoffDate.UTC())
	}

	passesGAGate := !isPreview && !isDeprecated && hasValidGADate
	optionA := p.EnterpriseCustomerCount >= criteria.LogoFloorCount
	optionB := p.TotalRevenueUSD >= criteria.RevenueFloorUSD && p.CAGRPercentage >= criteria.CAGRFloorPercentage
	passesScale := optionA || optionB

	if passesGAGate && passesScale {
		reason := "Meets GA cutoff"
		switch {
		case optionA && optionB:
			reason = fmt.Sprintf("Meets GA cutoff, enterprise logo floor (>= %d logos), and revenue/CAGR floor (>= $%.0fM, >= %.1f%%)",
				criteria.LogoFloorCount, criteria.RevenueFloorUSD/1_000_000, criteria.CAGRFloorPercentage)
		case optionA:
			reason = fmt.Sprintf("Meets GA cutoff and Option A enterprise logo floor (%d >= %d logos)",
				p.EnterpriseCustomerCount, criteria.LogoFloorCount)
		case optionB:
			reason = fmt.Sprintf("Meets GA cutoff and Option B revenue/CAGR floor ($%.1fM >= $%.1fM, %.1f%% >= %.1f%%)",
				p.TotalRevenueUSD/1_000_000, criteria.RevenueFloorUSD/1_000_000, p.CAGRPercentage, criteria.CAGRFloorPercentage)
		}

		role := "Qualifying Core Offering"
		if !*flagshipAssigned && strings.Contains(nameLower, "gemini code assist enterprise") {
			role = "Primary Flagship Offering"
			*flagshipAssigned = true
		}

		return ProductEligibility{
			Name:            p.Name,
			TotalRevenueUSD: p.TotalRevenueUSD,
			CAGRPercentage:  p.CAGRPercentage,
			CustomerCount:   p.EnterpriseCustomerCount,
			GADate:          gaDateStr,
			IsEligible:      true,
			OutcomeReason:   reason,
			RecommendedRole: role,
		}
	}

	reasons := make([]string, 0, 3)
	if isPreview {
		reasons = append(reasons, "Pre-GA or Preview status")
	}
	if isDeprecated {
		reasons = append(reasons, "Deprecated or legacy lifecycle status")
	}
	if p.CurrentGADate == nil {
		reasons = append(reasons, "Missing GA release date")
	} else if !hasValidGADate {
		reasons = append(reasons, fmt.Sprintf("GA date %s exceeds analyst cutoff %s", gaDateStr, criteria.GACutoffDate.UTC().Format("2006-01-02")))
	}
	if !passesScale {
		reasons = append(reasons, fmt.Sprintf("Below Option A logo floor (%d < %d) and Option B revenue/CAGR floor ($%.1fM / %.1f%% vs $%.1fM / %.1f%%)",
			p.EnterpriseCustomerCount, criteria.LogoFloorCount, p.TotalRevenueUSD/1_000_000, p.CAGRPercentage, criteria.RevenueFloorUSD/1_000_000, criteria.CAGRFloorPercentage))
	}

	recommendedRole := "Exclude from Evaluation"
	if !isDeprecated && (isPreview || !hasValidGADate) {
		recommendedRole = "Waiver / Stage 2 Roadmap Module"
	}

	return ProductEligibility{
		Name:            p.Name,
		TotalRevenueUSD: p.TotalRevenueUSD,
		CAGRPercentage:  p.CAGRPercentage,
		CustomerCount:   p.EnterpriseCustomerCount,
		GADate:          gaDateStr,
		IsEligible:      false,
		OutcomeReason:   strings.Join(reasons, "; "),
		RecommendedRole: recommendedRole,
	}
}

func (a *InclusionAnalyzer) AnalyzeInclusion(ctx context.Context, rawText string) *InclusionMatrix {
	criteriaRoute := ResolveModelRoute("criteria_extraction", a.lifecyclePolicy, false)
	reportName, criteria := defaultInclusionCriteria()
	reportName, criteria = a.extractCriteriaWithGenAI(ctx, rawText, criteriaRoute, reportName, criteria)

	repo := a.repo
	if repo == nil {
		repo = db.NewRepository(&db.Database{Pool: nil})
	}
	products, err := repo.ListProducts(ctx)
	if err != nil {
		slog.Warn("Failed to load product portfolio from repository", "error", err)
		products = []*db.Product{}
	}

	eligible := make([]ProductEligibility, 0, len(products))
	ineligible := make([]ProductEligibility, 0)
	flagshipAssigned := false

	for _, p := range products {
		if p == nil {
			continue
		}
		eval := evaluateProductEligibility(p, criteria, &flagshipAssigned)
		if eval.IsEligible {
			eligible = append(eligible, eval)
		} else {
			ineligible = append(ineligible, eval)
		}
	}
	if !flagshipAssigned && len(eligible) > 0 {
		eligible[0].RecommendedRole = "Primary Flagship Offering"
	}

	strategicAction := "DECLINE DUE TO SCORE RISK"
	strategicRationale := fmt.Sprintf("No portfolio offerings currently meet the %s GA cutoff and scale thresholds.", criteria.GACutoffDate.UTC().Format("2006-01-02"))
	if len(eligible) > 0 {
		strategicAction = "PROCEED WITH PARTICIPATION"
		strategicRationale = fmt.Sprintf("%d GA portfolio offerings satisfy inclusion thresholds; %d offering(s) require exclusion or a deficit attestation waiver.", len(eligible), len(ineligible))
	}

	return &InclusionMatrix{
		EvaluationID:         uuid.New(),
		ReportName:           reportName,
		StrategicAction:      strategicAction,
		StrategicRationale:   strategicRationale,
		ModelUsed:            criteriaRoute.ModelID,
		LifecyclePolicy:      criteriaRoute.LifecyclePolicy,
		Criteria:             criteria,
		EligibleProducts:     eligible,
		IneligibleProducts:   ineligible,
		TotalQualifyingCount: len(eligible),
	}
}

// SynthesizeGovernanceRationale optionally calls the governance_go_no_go Gemini 4 route
// to produce a concise executive go/no-go rationale for an evaluated InclusionMatrix.
func (a *InclusionAnalyzer) SynthesizeGovernanceRationale(ctx context.Context, matrix *InclusionMatrix) (string, error) {
	if matrix == nil {
		return "", fmt.Errorf("inclusion matrix is required")
	}
	if a.genaiClient == nil {
		return matrix.StrategicRationale, nil
	}

	govRoute := ResolveModelRoute("governance_go_no_go", a.lifecyclePolicy, false)
	prompt := fmt.Sprintf(
		"Write a concise two-sentence executive go/no-go rationale for %s. Decision: %s. Qualifying GA offerings: %d. Ineligible offerings: %d. GA cutoff: %s.",
		matrix.ReportName,
		matrix.StrategicAction,
		len(matrix.EligibleProducts),
		len(matrix.IneligibleProducts),
		matrix.Criteria.GACutoffDate.UTC().Format("2006-01-02"),
	)
	temp := float32(0.2)
	cfg := &sdk.GenerateContentConfig{
		ThinkingConfig: internalgenai.BuildThinkingConfig(govRoute.ThinkingLevel),
		Temperature:    &temp,
	}

	resp, err := a.genaiClient.GenerateContent(ctx, govRoute.ModelID, sdk.Text(prompt), cfg)
	if err != nil {
		return matrix.StrategicRationale, err
	}
	text := internalgenai.ExtractText(resp)
	if text == "" {
		return matrix.StrategicRationale, nil
	}
	return text, nil
}
