package agent

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"math"
	"regexp"
	"sort"
	"strconv"
	"strings"

	"google.golang.org/genai"
)

const (
	defaultTaxonomyCategory = "CNAPP"
	defaultConfidenceValue  = 0.5
	engineVersion           = "3.2.0-adk-go"
	engineRuntime           = "vertex-ai-agent-engine-adk-go"
)

var (
	reDevSecOps          = regexp.MustCompile(`(?i)\b(pipeline|deploy|build|canary|slsa|ci/cd|cd|continuous delivery)\b`)
	reEnterpriseAI       = regexp.MustCompile(`(?i)\b(ai|llm|gemini|rag|vector|embedding|mcp|model|autonomous agent)\b`)
	reCNAPP              = regexp.MustCompile(`(?i)\b(cnapp|cwpp|cspm|ciem|vulnerability|agentless|workload|security|iam|encryption|kms)\b`)
	reMarkdownCodeFence  = regexp.MustCompile("(?s)```(?:[a-zA-Z0-9_-]+)?\\s*(.*?)\\s*```")
	reNonStandardFloat   = regexp.MustCompile(`(?i)("confidence"\s*:\s*)([+-]?(?:NaN|Infinity|Inf))\b`)
	_ GenAIModelsClient  = (*genai.Models)(nil)
)

// GenAIModelsClient defines the subset of *genai.Models used for live Gemini 4 inference.
type GenAIModelsClient interface {
	GenerateContent(ctx context.Context, model string, contents []*genai.Content, config *genai.GenerateContentConfig) (*genai.GenerateContentResponse, error)
}

// EngineOption configures optional dependencies and routing policies on ConductorAgentEngine.
type EngineOption func(*ConductorAgentEngine)

// WithModelsClient configures a live or test Vertex AI Gemini models client.
func WithModelsClient(client GenAIModelsClient) EngineOption {
	return func(e *ConductorAgentEngine) {
		e.modelsClient = client
	}
}

// WithLifecyclePolicy sets the ModelRouter lifecycle policy ("standard" or "long_ga_only").
func WithLifecyclePolicy(policy string) EngineOption {
	return func(e *ConductorAgentEngine) {
		e.router = NewModelRouter(policy)
	}
}

// TaxonomyCategory defines the metadata and rubrics for an analyst evaluation category.
type TaxonomyCategory struct {
	Name                string   `json:"name"`
	Rubrics             []string `json:"rubrics"`
	DefaultSME          string   `json:"default_sme"`
	ComplianceStandards []string `json:"compliance_standards"`
}

// ConductorAgentEngine manages enterprise analyst evaluations for Conductor v3.
// All fields are immutable after construction so Query and ClassifyPrompt are safe for concurrent use.
type ConductorAgentEngine struct {
	Version      string
	Taxonomies   map[string]TaxonomyCategory
	RoutingRules map[string]string

	modelsClient GenAIModelsClient
	router       *ModelRouter
}

// EvaluationResult represents the synthesized assessment response.
type EvaluationResult struct {
	Response            string   `json:"response"`
	Category            string   `json:"category"`
	AssignedSME         string   `json:"assigned_sme"`
	Confidence          float64  `json:"confidence"`
	Rubrics             []string `json:"rubrics"`
	ComplianceStandards []string `json:"compliance_standards"`
	Version             string   `json:"version"`
	Runtime             string   `json:"runtime"`
	ModelID             string   `json:"model_id,omitempty"`
	Role                string   `json:"role,omitempty"`
	ThinkingLevel       string   `json:"thinking_level,omitempty"`
	LifecyclePolicy     string   `json:"lifecycle_policy,omitempty"`
	Escalated           bool     `json:"escalated"`
}

// NewConductorAgentEngine instantiates the engine with default taxonomies, SME routing, and offline fallback.
func NewConductorAgentEngine() *ConductorAgentEngine {
	return NewConductorAgentEngineWithOptions()
}

// NewConductorAgentEngineWithOptions instantiates the engine with optional live GenAI and policy configuration.
func NewConductorAgentEngineWithOptions(opts ...EngineOption) *ConductorAgentEngine {
	engine := &ConductorAgentEngine{
		Version: engineVersion,
		Taxonomies: map[string]TaxonomyCategory{
			"CNAPP": {
				Name: "Cloud-Native Application Protection Platform (CNAPP)",
				Rubrics: []string{
					"Agentless Workload Scanning",
					"Container Vulnerability Lifecycle",
					"CI/CD Pipeline Security Gateways",
					"Cloud Security Posture Management (CSPM)",
					"Cloud Workload Protection (CWPP)",
					"Cloud Infrastructure Entitlement Management (CIEM)",
					"Real-Time Container Threat Detection",
				},
				DefaultSME:          "security-sme@google.com",
				ComplianceStandards: []string{"SOC2 Type II", "FedRAMP High", "ISO 27001", "NIST SP 800-53"},
			},
			"DEVSECOPS": {
				Name: "Enterprise DevSecOps & Continuous Delivery",
				Rubrics: []string{
					"Automated Multi-Stage Pipelines",
					"Canary & Blue/Green Deployments",
					"Artifact Provenance & SLSA Level 3",
					"Policy-as-Code & Open Policy Agent (OPA)",
					"Continuous Automated Verification Testing",
					"Automated Canary Rollback Verification",
				},
				DefaultSME:          "devops-sme@google.com",
				ComplianceStandards: []string{"SLSA v1.0 Level 3", "Supply-chain Levels for Software Artifacts"},
			},
			"ENTERPRISE_AI": {
				Name: "Enterprise AI & Autonomous Agent Platforms",
				Rubrics: []string{
					"Multi-Agent Orchestration & A2A Routing",
					"pgvector & Enterprise Knowledge Retrieval",
					"Model Context Protocol (MCP) Integration",
					"Agent Identity & IAM Governance",
					"Automated RAG Evaluation & Grounding",
					"Continuous Automated Governance",
				},
				DefaultSME:          "ai-sme@google.com",
				ComplianceStandards: []string{"Responsible AI Guardrails", "Enterprise Data Confidentiality"},
			},
		},
		RoutingRules: map[string]string{
			"pipeline":      "devops-sme@google.com",
			"cloud deploy":  "devops-sme@google.com",
			"canary":        "devops-sme@google.com",
			"slsa":          "devops-sme@google.com",
			"security":      "security-sme@google.com",
			"vulnerability": "security-sme@google.com",
			"ciem":          "security-sme@google.com",
			"cspm":          "security-sme@google.com",
			"gemini":        "ai-sme@google.com",
			"rag":           "ai-sme@google.com",
			"mcp":           "ai-sme@google.com",
			"agent":         "ai-sme@google.com",
		},
		router: NewModelRouter(""),
	}

	for _, opt := range opts {
		if opt != nil {
			opt(engine)
		}
	}
	if engine.router == nil {
		engine.router = NewModelRouter("")
	}
	return engine
}

// Router returns the engine's ModelRouter.
func (e *ConductorAgentEngine) Router() *ModelRouter {
	if e == nil || e.router == nil {
		return NewModelRouter("")
	}
	return e.router
}

// ClassifyPrompt categorizes a questionnaire prompt and determines the assigned SME.
func (e *ConductorAgentEngine) ClassifyPrompt(prompt string) (string, string, float64) {
	if strings.TrimSpace(prompt) == "" || e.modelsClient == nil {
		return e.classifyPromptDeterministic(prompt)
	}
	category, sme, confidence, err := e.classifyPromptContext(context.Background(), prompt)
	if err != nil {
		return e.classifyPromptDeterministic(prompt)
	}
	return category, sme, confidence
}

// Query performs a synchronous evaluation of an analyst questionnaire prompt.
func (e *ConductorAgentEngine) Query(ctx context.Context, prompt string) (*EvaluationResult, error) {
	if ctx == nil {
		ctx = context.Background()
	}
	if err := ctx.Err(); err != nil {
		return nil, err
	}

	router := e.Router()
	trimmedPrompt := strings.TrimSpace(prompt)
	if trimmedPrompt == "" {
		tax, exists := e.Taxonomies[defaultTaxonomyCategory]
		if !exists {
			return nil, fmt.Errorf("unknown taxonomy category: %s", defaultTaxonomyCategory)
		}
		route, err := router.Resolve(RoleGroundedSynthesis, false)
		if err != nil {
			return nil, err
		}
		return &EvaluationResult{
			Response:            "Provide an analyst questionnaire prompt to evaluate. Conductor v3 supports CNAPP, DEVSECOPS, and ENTERPRISE_AI rubrics.",
			Category:            defaultTaxonomyCategory,
			AssignedSME:         tax.DefaultSME,
			Confidence:          0.0,
			Rubrics:             copyStringSlice(tax.Rubrics),
			ComplianceStandards: copyStringSlice(tax.ComplianceStandards),
			Version:             e.version(),
			Runtime:             engineRuntime,
			ModelID:             route.ModelID,
			Role:                route.Role,
			ThinkingLevel:       route.ThinkingLevel,
			LifecyclePolicy:     route.LifecyclePolicy,
			Escalated:           route.Escalated,
		}, nil
	}

	category, sme, confidence, err := e.classifyPromptContext(ctx, trimmedPrompt)
	if err != nil {
		return nil, err
	}

	tax, exists := e.Taxonomies[category]
	if !exists {
		category = defaultTaxonomyCategory
		tax, exists = e.Taxonomies[category]
		if !exists {
			return nil, fmt.Errorf("unknown taxonomy category: %s", category)
		}
	}
	if strings.TrimSpace(sme) == "" {
		sme = tax.DefaultSME
	}
	confidence = ClampConfidence(confidence)

	baseRoute, err := router.Resolve(RoleGroundedSynthesis, false)
	if err != nil {
		return nil, err
	}
	threshold := baseRoute.EscalationConfidenceThreshold
	if threshold <= 0 {
		threshold = 0.85
	}
	shouldEscalate := confidence < threshold

	route := baseRoute
	if shouldEscalate {
		route, err = router.Resolve(RoleGroundedSynthesis, true)
		if err != nil {
			return nil, err
		}
	}

	var responseText string
	if e.modelsClient != nil {
		temp := float32(0.2)
		cfg := &genai.GenerateContentConfig{
			Temperature:       &temp,
			ThinkingConfig:    route.ThinkingConfig(),
			SystemInstruction: genai.NewContentFromText(e.buildSynthesisSystemInstruction(category, tax, sme), genai.RoleUser),
		}
		resp, genErr := e.modelsClient.GenerateContent(ctx, route.ModelID, genai.Text(trimmedPrompt), cfg)
		if genErr != nil {
			return nil, fmt.Errorf("grounded_synthesis generation failed (%s): %w", route.ModelID, genErr)
		}
		responseText = strings.TrimSpace(extractResponseText(resp))
		if responseText == "" {
			return nil, fmt.Errorf("grounded_synthesis returned empty response (%s)", route.ModelID)
		}
	} else {
		responseText = fmt.Sprintf(
			"Conductor v3 evaluates prompt under rubric '%s'. Compliance standards: %s. Assigned SME: %s.",
			tax.Name, strings.Join(tax.ComplianceStandards, ", "), sme,
		)
	}

	return &EvaluationResult{
		Response:            responseText,
		Category:            category,
		AssignedSME:         sme,
		Confidence:          confidence,
		Rubrics:             copyStringSlice(tax.Rubrics),
		ComplianceStandards: copyStringSlice(tax.ComplianceStandards),
		Version:             e.version(),
		Runtime:             engineRuntime,
		ModelID:             route.ModelID,
		Role:                route.Role,
		ThinkingLevel:       route.ThinkingLevel,
		LifecyclePolicy:     route.LifecyclePolicy,
		Escalated:           route.Escalated,
	}, nil
}

// ClampConfidence guards against NaN and Inf (defaulting invalid values to 0.5)
// and clamps valid scores to the inclusive [0.0, 1.0] range.
func ClampConfidence(v float64) float64 {
	if math.IsNaN(v) || math.IsInf(v, 0) {
		return defaultConfidenceValue
	}
	if v < 0.0 {
		return 0.0
	}
	if v > 1.0 {
		return 1.0
	}
	return v
}

func (e *ConductorAgentEngine) classifyPromptContext(ctx context.Context, prompt string) (string, string, float64, error) {
	if err := ctx.Err(); err != nil {
		return "", "", 0, err
	}

	trimmedPrompt := strings.TrimSpace(prompt)
	if trimmedPrompt == "" || e.modelsClient == nil {
		cat, sme, conf := e.classifyPromptDeterministic(trimmedPrompt)
		return cat, sme, conf, nil
	}

	route, err := e.Router().Resolve(RoleSMERouting, false)
	if err != nil {
		return "", "", 0, err
	}

	temp := float32(0.0)
	cfg := &genai.GenerateContentConfig{
		ResponseMIMEType:  "application/json",
		Temperature:       &temp,
		ThinkingConfig:    route.ThinkingConfig(),
		SystemInstruction: genai.NewContentFromText(e.buildClassificationSystemInstruction(), genai.RoleUser),
	}

	resp, err := e.modelsClient.GenerateContent(ctx, route.ModelID, genai.Text(trimmedPrompt), cfg)
	if err != nil {
		return "", "", 0, fmt.Errorf("sme_routing classification failed (%s): %w", route.ModelID, err)
	}
	if resp == nil {
		return "", "", 0, fmt.Errorf("sme_routing classification returned empty response (%s)", route.ModelID)
	}

	parsed, parseErr := parseClassificationPayload(extractResponseText(resp))
	if parseErr != nil {
		log.Printf("[WARN] sme_routing returned invalid JSON (%s), defaulting to %s with low confidence: %v", route.ModelID, defaultTaxonomyCategory, parseErr)
		tax := e.Taxonomies[defaultTaxonomyCategory]
		return defaultTaxonomyCategory, tax.DefaultSME, defaultConfidenceValue, nil
	}

	category := strings.ToUpper(strings.TrimSpace(parsed.Category))
	tax, exists := e.Taxonomies[category]
	if !exists {
		category = defaultTaxonomyCategory
		tax = e.Taxonomies[category]
	}

	sme := strings.TrimSpace(parsed.AssignedSME)
	if sme == "" {
		sme = tax.DefaultSME
	}

	confidence := defaultConfidenceValue
	if parsed.Confidence.Set {
		confidence = ClampConfidence(parsed.Confidence.Value)
	}

	return category, sme, confidence, nil
}

func (e *ConductorAgentEngine) classifyPromptDeterministic(prompt string) (string, string, float64) {
	if reDevSecOps.MatchString(prompt) {
		return "DEVSECOPS", e.Taxonomies["DEVSECOPS"].DefaultSME, 0.96
	}

	if reEnterpriseAI.MatchString(prompt) {
		return "ENTERPRISE_AI", e.Taxonomies["ENTERPRISE_AI"].DefaultSME, 0.94
	}

	if reCNAPP.MatchString(prompt) {
		return "CNAPP", e.Taxonomies["CNAPP"].DefaultSME, 0.92
	}

	return defaultTaxonomyCategory, e.Taxonomies[defaultTaxonomyCategory].DefaultSME, 0.85
}

func (e *ConductorAgentEngine) version() string {
	if strings.TrimSpace(e.Version) == "" {
		return engineVersion
	}
	return e.Version
}

func (e *ConductorAgentEngine) buildClassificationSystemInstruction() string {
	keys := make([]string, 0, len(e.Taxonomies))
	for k := range e.Taxonomies {
		keys = append(keys, k)
	}
	sort.Strings(keys)

	var b strings.Builder
	b.WriteString("Classify the analyst questionnaire prompt into one allowed taxonomy category and select the assigned SME.\n")
	b.WriteString("Return only a JSON object with keys: category, assigned_sme, and confidence (a number from 0.0 to 1.0).\n")
	b.WriteString("Allowed categories:\n")
	for _, k := range keys {
		tax := e.Taxonomies[k]
		fmt.Fprintf(&b, "- %s (%s), default_sme: %s\n", k, tax.Name, tax.DefaultSME)
	}
	return b.String()
}

func (e *ConductorAgentEngine) buildSynthesisSystemInstruction(category string, tax TaxonomyCategory, sme string) string {
	return fmt.Sprintf(
		"You are Conductor v3, an enterprise analyst response specialist for Google Cloud.\n"+
			"Category: %s (%s)\n"+
			"Assigned SME: %s\n"+
			"Rubrics: %s\n"+
			"Compliance standards: %s\n"+
			"Write a clear, direct, and grounded technical response. "+
			"Describe built-in Google Cloud capabilities accurately, use concise sentences, include serial commas, and avoid promotional hype.",
		category,
		tax.Name,
		sme,
		strings.Join(tax.Rubrics, "; "),
		strings.Join(tax.ComplianceStandards, ", "),
	)
}

type flexibleConfidence struct {
	Set   bool
	Value float64
}

func (f *flexibleConfidence) UnmarshalJSON(data []byte) error {
	raw := strings.TrimSpace(string(data))
	if raw == "" || raw == "null" {
		f.Set = false
		return nil
	}

	var num float64
	if err := json.Unmarshal(data, &num); err == nil {
		f.Set = true
		f.Value = num
		return nil
	}

	var str string
	if err := json.Unmarshal(data, &str); err == nil {
		parsed, parseErr := strconv.ParseFloat(strings.TrimSpace(str), 64)
		if parseErr != nil {
			f.Set = true
			f.Value = math.NaN()
			return nil
		}
		f.Set = true
		f.Value = parsed
		return nil
	}

	f.Set = true
	f.Value = math.NaN()
	return nil
}

type classificationPayload struct {
	Category    string             `json:"category"`
	AssignedSME string             `json:"assigned_sme"`
	Confidence  flexibleConfidence `json:"confidence"`
}

func parseClassificationPayload(raw string) (*classificationPayload, error) {
	cleaned := stripMarkdownCodeFences(raw)
	if cleaned == "" {
		return nil, fmt.Errorf("empty classification payload")
	}
	cleaned = reNonStandardFloat.ReplaceAllString(cleaned, `$1"$2"`)

	var payload classificationPayload
	if err := json.Unmarshal([]byte(cleaned), &payload); err != nil {
		return nil, err
	}
	return &payload, nil
}

func stripMarkdownCodeFences(raw string) string {
	trimmed := strings.TrimSpace(raw)
	if trimmed == "" {
		return ""
	}
	if match := reMarkdownCodeFence.FindStringSubmatch(trimmed); len(match) > 1 {
		return strings.TrimSpace(match[1])
	}
	return trimmed
}

// extractResponseText safely concatenates non-thought text parts from the first
// candidate with text content, skipping nil candidates, content, and parts.
func extractResponseText(resp *genai.GenerateContentResponse) string {
	if resp == nil {
		return ""
	}
	var b strings.Builder
	for _, cand := range resp.Candidates {
		if cand == nil || cand.Content == nil {
			continue
		}
		for _, part := range cand.Content.Parts {
			if part == nil || part.Thought || part.Text == "" {
				continue
			}
			b.WriteString(part.Text)
		}
		if b.Len() > 0 {
			break
		}
	}
	return b.String()
}

func copyStringSlice(in []string) []string {
	if len(in) == 0 {
		return []string{}
	}
	out := make([]string, len(in))
	copy(out, in)
	return out
}
