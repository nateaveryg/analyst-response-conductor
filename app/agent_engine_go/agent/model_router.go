package agent

import (
	"fmt"
	"os"
	"strings"

	"google.golang.org/genai"
)

const (
	// LifecyclePolicyStandard selects the default Gemini 4 routing table.
	LifecyclePolicyStandard = "standard"
	// LifecyclePolicyLongGAOnly restricts routing to 12-month Long-Term GA models.
	LifecyclePolicyLongGAOnly = "long_ga_only"
)

// AgentRole identifies one of the 15 canonical sub-agent roles across Phases 1 through 7.
type AgentRole string

const (
	RoleRFIDocumentParser   AgentRole = "rfi_document_parser"
	RoleCriteriaExtraction  AgentRole = "criteria_extraction"
	RolePortfolioMapping    AgentRole = "portfolio_mapping"
	RoleGovernanceGoNoGo    AgentRole = "governance_go_no_go"
	RoleSMERouting          AgentRole = "sme_routing"
	RoleNarrativeStrategy   AgentRole = "narrative_strategy"
	RoleCharterSynthesis    AgentRole = "charter_synthesis"
	RoleTimelineWorkback    AgentRole = "timeline_workback"
	RoleWorkbookClassifier  AgentRole = "workbook_classifier"
	RoleVectorRetrieval     AgentRole = "vector_retrieval"
	RoleGroundedSynthesis   AgentRole = "grounded_synthesis"
	RoleComplianceAudit     AgentRole = "compliance_audit"
	RoleDemoScriptArchitect AgentRole = "demo_script_architect"
	RoleExecutiveReview     AgentRole = "executive_review"
	RoleOrchestratorChat    AgentRole = "orchestrator_chat"
)

// ModelRouteSpec defines the static Gemini 4 routing configuration for a single role.
type ModelRouteSpec struct {
	Role                          AgentRole `json:"role"`
	Phase                         int       `json:"phase"`
	DisplayName                   string    `json:"display_name"`
	ModelID                       string    `json:"model_id"`
	LongGAModelID                 string    `json:"long_ga_model_id"`
	Tier                          string    `json:"tier"`
	ThinkingLevel                 string    `json:"thinking_level,omitempty"`
	Lifecycle                     string    `json:"lifecycle"`
	DeferredTierEligible          bool      `json:"deferred_tier_eligible"`
	ImplicitCachePrefix           bool      `json:"implicit_cache_prefix"`
	EscalationModelID             string    `json:"escalation_model_id,omitempty"`
	EscalationLongGAModelID       string    `json:"escalation_long_ga_model_id,omitempty"`
	EscalationThinkingLevel       string    `json:"escalation_thinking_level,omitempty"`
	EscalationConfidenceThreshold float64   `json:"escalation_confidence_threshold,omitempty"`
	MediaProcessing               string    `json:"media_processing,omitempty"`
	Rationale                     string    `json:"rationale"`
}

// ResolvedModelRoute captures the concrete runtime model selection for a role.
type ResolvedModelRoute struct {
	Role                          string  `json:"role"`
	Phase                         int     `json:"phase"`
	DisplayName                   string  `json:"display_name"`
	ModelID                       string  `json:"model_id"`
	Tier                          string  `json:"tier"`
	ThinkingLevel                 string  `json:"thinking_level,omitempty"`
	Lifecycle                     string  `json:"lifecycle"`
	LifecyclePolicy               string  `json:"lifecycle_policy"`
	Escalated                     bool    `json:"escalated"`
	EscalationConfidenceThreshold float64 `json:"escalation_confidence_threshold,omitempty"`
	DeferredTierEligible          bool    `json:"deferred_tier_eligible"`
	ImplicitCachePrefix           bool    `json:"implicit_cache_prefix"`
	MediaProcessing               string  `json:"media_processing,omitempty"`
	Rationale                     string  `json:"rationale"`
}

// ThinkingConfig returns a genai.ThinkingConfig for the route's ThinkingLevel,
// or nil when the route does not configure thinking tokens.
func (r ResolvedModelRoute) ThinkingConfig() *genai.ThinkingConfig {
	return ThinkingConfigForLevel(r.ThinkingLevel)
}

// ThinkingConfigForLevel converts a routing thinking level string into a genai.ThinkingConfig.
func ThinkingConfigForLevel(level string) *genai.ThinkingConfig {
	switch strings.ToUpper(strings.TrimSpace(level)) {
	case "MINIMAL":
		return &genai.ThinkingConfig{ThinkingLevel: genai.ThinkingLevelMinimal}
	case "LOW":
		return &genai.ThinkingConfig{ThinkingLevel: genai.ThinkingLevelLow}
	case "MEDIUM":
		return &genai.ThinkingConfig{ThinkingLevel: genai.ThinkingLevelMedium}
	case "HIGH":
		return &genai.ThinkingConfig{ThinkingLevel: genai.ThinkingLevelHigh}
	default:
		return nil
	}
}

// canonicalRoleOrder preserves the Phase 1 through Phase 7 ordering of all 15 roles.
var canonicalRoleOrder = []AgentRole{
	RoleRFIDocumentParser,
	RoleCriteriaExtraction,
	RolePortfolioMapping,
	RoleGovernanceGoNoGo,
	RoleSMERouting,
	RoleNarrativeStrategy,
	RoleCharterSynthesis,
	RoleTimelineWorkback,
	RoleWorkbookClassifier,
	RoleVectorRetrieval,
	RoleGroundedSynthesis,
	RoleComplianceAudit,
	RoleDemoScriptArchitect,
	RoleExecutiveReview,
	RoleOrchestratorChat,
}

// modelRouteSpecs is read-only after package initialization.
var modelRouteSpecs = map[AgentRole]ModelRouteSpec{
	RoleRFIDocumentParser: {
		Role:                RoleRFIDocumentParser,
		Phase:               1,
		DisplayName:         "RFI Document Parser Sub-Agent",
		ModelID:             "gemini-4-hydrogen",
		LongGAModelID:       "gemini-3.5-flash-lite",
		Tier:                "workhorse",
		ThinkingLevel:       "LOW",
		Lifecycle:           "short_ga",
		ImplicitCachePrefix: true,
		Rationale:           "Fast multimodal parsing over dense PDF welcome packets and embedded tables.",
	},
	RoleCriteriaExtraction: {
		Role:                RoleCriteriaExtraction,
		Phase:               1,
		DisplayName:         "Criteria Extraction Sub-Agent",
		ModelID:             "gemini-4-neon",
		LongGAModelID:       "gemini-4-argon",
		Tier:                "frontier_pro",
		ThinkingLevel:       "HIGH",
		Lifecycle:           "short_ga",
		ImplicitCachePrefix: true,
		Rationale:           "High-stakes extraction of GA cutoffs, revenue floors, and exclusion footnotes.",
	},
	RolePortfolioMapping: {
		Role:                RolePortfolioMapping,
		Phase:               1,
		DisplayName:         "Portfolio Mapping Sub-Agent",
		ModelID:             "gemini-4-neon",
		LongGAModelID:       "gemini-4-argon",
		Tier:                "frontier_pro",
		ThinkingLevel:       "MEDIUM",
		Lifecycle:           "short_ga",
		ImplicitCachePrefix: true,
		Rationale:           "Semantic multi-SKU capability attribution across GA Google Cloud offerings.",
	},
	RoleGovernanceGoNoGo: {
		Role:          RoleGovernanceGoNoGo,
		Phase:         1,
		DisplayName:   "Governance Go/No-Go Sub-Agent",
		ModelID:       "gemini-4-neon",
		LongGAModelID: "gemini-4-argon",
		Tier:          "frontier_pro",
		ThinkingLevel: "HIGH",
		Lifecycle:     "short_ga",
		Rationale:     "Pairs deterministic threshold math with risk and waiver trade-off synthesis.",
	},
	RoleSMERouting: {
		Role:                    RoleSMERouting,
		Phase:                   2,
		DisplayName:             "SME Routing Engine",
		ModelID:                 "gemini-3.5-flash-lite",
		LongGAModelID:           "gemini-3.5-flash-lite",
		Tier:                    "fast",
		ThinkingLevel:           "MINIMAL",
		Lifecycle:               "long_ga",
		EscalationModelID:       "gemini-decision-1",
		EscalationLongGAModelID: "gemini-3.5-flash-lite",
		Rationale:               "Sub-second closed-set routing across RFI questions with calibrated confidence.",
	},
	RoleNarrativeStrategy: {
		Role:                RoleNarrativeStrategy,
		Phase:               2,
		DisplayName:         "AR Narrative Strategy Sub-Agent",
		ModelID:             "gemini-4-neon",
		LongGAModelID:       "gemini-4-argon",
		Tier:                "frontier_pro",
		ThinkingLevel:       "HIGH",
		Lifecycle:           "short_ga",
		ImplicitCachePrefix: true,
		Rationale:           "High-judgment competitive positioning, caution rebuttals, and Leader framing.",
	},
	RoleCharterSynthesis: {
		Role:          RoleCharterSynthesis,
		Phase:         3,
		DisplayName:   "Kickoff Charter Synthesis Sub-Agent",
		ModelID:       "gemini-4-hydrogen",
		LongGAModelID: "gemini-3.5-flash-lite",
		Tier:          "workhorse",
		ThinkingLevel: "MEDIUM",
		Lifecycle:     "short_ga",
		Rationale:     "Concise executive kickoff charters and alignment summaries built from Phase 1 and 2 outputs.",
	},
	RoleTimelineWorkback: {
		Role:                    RoleTimelineWorkback,
		Phase:                   3,
		DisplayName:             "Timeline Workback Engine",
		ModelID:                 "deterministic",
		LongGAModelID:           "deterministic",
		Tier:                    "deterministic",
		ThinkingLevel:           "",
		Lifecycle:               "deterministic",
		EscalationModelID:       "gemini-3.5-flash-lite",
		EscalationLongGAModelID: "gemini-3.5-flash-lite",
		EscalationThinkingLevel: "MINIMAL",
		Rationale:               "Exact backward calendar arithmetic in code, with optional Flash-Lite blackout parsing.",
	},
	RoleWorkbookClassifier: {
		Role:          RoleWorkbookClassifier,
		Phase:         4,
		DisplayName:   "Multi-Tab Workbook Classifier",
		ModelID:       "gemini-3.5-flash-lite",
		LongGAModelID: "gemini-3.5-flash-lite",
		Tier:          "fast",
		ThinkingLevel: "MINIMAL",
		Lifecycle:     "long_ga",
		Rationale:     "Low-cost structural detection of instruction tabs, question columns, and scoring weights.",
	},
	RoleVectorRetrieval: {
		Role:          RoleVectorRetrieval,
		Phase:         4,
		DisplayName:   "Vector Retrieval Sub-Agent",
		ModelID:       "gemini-embedding-2",
		LongGAModelID: "gemini-embedding-2",
		Tier:          "embedding",
		ThinkingLevel: "",
		Lifecycle:     "long_ga",
		Rationale:     "Multimodal 768-d embeddings over historical RFI Q&As, PDFs, and slide decks.",
	},
	RoleGroundedSynthesis: {
		Role:                          RoleGroundedSynthesis,
		Phase:                         4,
		DisplayName:                   "Grounded Synthesis Sub-Agent",
		ModelID:                       "gemini-4-hydrogen",
		LongGAModelID:                 "gemini-3.5-flash-lite",
		Tier:                          "workhorse",
		ThinkingLevel:                 "MEDIUM",
		Lifecycle:                     "short_ga",
		DeferredTierEligible:          true,
		ImplicitCachePrefix:           true,
		EscalationModelID:             "gemini-4-neon",
		EscalationLongGAModelID:       "gemini-4-argon",
		EscalationThinkingLevel:       "HIGH",
		EscalationConfidenceThreshold: 0.85,
		Rationale:                     "Bulk drafting on Hydrogen; auto-escalates low-confidence items to Neon or Argon.",
	},
	RoleComplianceAudit: {
		Role:                          RoleComplianceAudit,
		Phase:                         4,
		DisplayName:                   "Compliance Audit Sub-Agent",
		ModelID:                       "gemini-decision-1",
		LongGAModelID:                 "gemini-3.5-flash-lite",
		Tier:                          "decisions",
		ThinkingLevel:                 "",
		Lifecycle:                     "preview",
		EscalationModelID:             "gemini-4-neon",
		EscalationLongGAModelID:       "gemini-4-argon",
		EscalationThinkingLevel:       "HIGH",
		EscalationConfidenceThreshold: 0.90,
		Rationale:                     "Single-pass Decisions API compliance sweep followed by Neon verification on flagged drafts.",
	},
	RoleDemoScriptArchitect: {
		Role:                RoleDemoScriptArchitect,
		Phase:               5,
		DisplayName:         "AI Demo Script Architect Sub-Agent",
		ModelID:             "gemini-4-neon",
		LongGAModelID:       "gemini-4-argon",
		Tier:                "frontier_pro",
		ThinkingLevel:       "HIGH",
		Lifecycle:           "short_ga",
		ImplicitCachePrefix: true,
		MediaProcessing:     "AGENTIC",
		Rationale:           "Storyboard design and agentic video quality checks over recorded demo sessions.",
	},
	RoleExecutiveReview: {
		Role:                RoleExecutiveReview,
		Phase:               6,
		DisplayName:         "VP/GM Executive Governance Sub-Agent",
		ModelID:             "gemini-4-carbon",
		LongGAModelID:       "gemini-4-argon",
		Tier:                "peak_audit",
		ThinkingLevel:       "HIGH",
		Lifecycle:           "short_ga",
		ImplicitCachePrefix: true,
		Rationale:           "Cross-document red-team review on Carbon, or 12-month Long-GA compliance on Argon.",
	},
	RoleOrchestratorChat: {
		Role:                RoleOrchestratorChat,
		Phase:               7,
		DisplayName:         "Conductor Conversational Orchestrator",
		ModelID:             "gemini-4-hydrogen",
		LongGAModelID:       "gemini-3.5-flash-lite",
		Tier:                "workhorse",
		ThinkingLevel:       "LOW",
		Lifecycle:           "short_ga",
		ImplicitCachePrefix: true,
		Rationale:           "Responsive interactive portal chat, publication packaging, and cross-phase coordination.",
	},
}

// ModelRouter resolves Gemini 4 model IDs, thinking levels, and escalation paths for all 15 roles.
// ModelRouter is immutable after construction and safe for concurrent use.
type ModelRouter struct {
	policyOverride string
}

// NewModelRouter creates a ModelRouter with an optional explicit lifecycle policy.
// When lifecyclePolicy is empty, MODEL_LIFECYCLE_POLICY is read from the environment at resolution time.
func NewModelRouter(lifecyclePolicy string) *ModelRouter {
	return &ModelRouter{
		policyOverride: strings.TrimSpace(lifecyclePolicy),
	}
}

// NormalizeLifecyclePolicy maps standard, long_ga_only, long_ga, and regulated values to canonical policy names.
func NormalizeLifecyclePolicy(policy string) string {
	raw := strings.ToLower(strings.TrimSpace(policy))
	if raw == "" {
		raw = strings.ToLower(strings.TrimSpace(os.Getenv("MODEL_LIFECYCLE_POLICY")))
	}
	switch raw {
	case LifecyclePolicyLongGAOnly, "long_ga", "regulated":
		return LifecyclePolicyLongGAOnly
	default:
		return LifecyclePolicyStandard
	}
}

// LifecyclePolicy returns the effective normalized policy ("standard" or "long_ga_only").
func (r *ModelRouter) LifecyclePolicy() string {
	if r == nil {
		return NormalizeLifecyclePolicy("")
	}
	return NormalizeLifecyclePolicy(r.policyOverride)
}

// Resolve resolves the active model route for a typed AgentRole.
func (r *ModelRouter) Resolve(role AgentRole, escalate bool) (ResolvedModelRoute, error) {
	return r.ResolveByName(string(role), escalate)
}

// ResolveByName resolves the active model route for a string role name.
func (r *ModelRouter) ResolveByName(role string, escalate bool) (ResolvedModelRoute, error) {
	roleKey := AgentRole(strings.ToLower(strings.TrimSpace(role)))
	spec, ok := modelRouteSpecs[roleKey]
	if !ok {
		return ResolvedModelRoute{}, fmt.Errorf("unknown model router role: %q", role)
	}

	policy := r.LifecyclePolicy()
	envKey := "MODEL_OVERRIDE_" + strings.ToUpper(string(roleKey))
	envOverride := strings.TrimSpace(os.Getenv(envKey))

	var (
		chosenModel     string
		chosenThinking  string
		chosenLifecycle string
		chosenTier      string
		effectiveEsc    bool
	)

	if envOverride != "" {
		chosenModel = envOverride
		chosenLifecycle = "override"
		effectiveEsc = escalate && spec.EscalationModelID != ""
		if effectiveEsc && spec.EscalationThinkingLevel != "" {
			chosenThinking = spec.EscalationThinkingLevel
		} else {
			chosenThinking = spec.ThinkingLevel
		}
		if effectiveEsc {
			chosenTier = escalatedTierForModel(chosenModel, spec.Tier)
		} else {
			chosenTier = spec.Tier
		}
	} else if escalate && spec.EscalationModelID != "" {
		effectiveEsc = true
		if policy == LifecyclePolicyLongGAOnly {
			chosenModel = spec.EscalationLongGAModelID
			if chosenModel == "" {
				chosenModel = spec.LongGAModelID
			}
			chosenLifecycle = "long_ga"
		} else {
			chosenModel = spec.EscalationModelID
			chosenLifecycle = lifecycleForEscalationModel(chosenModel)
		}
		if spec.EscalationThinkingLevel != "" {
			chosenThinking = spec.EscalationThinkingLevel
		} else {
			chosenThinking = spec.ThinkingLevel
		}
		chosenTier = escalatedTierForModel(chosenModel, spec.Tier)
	} else {
		effectiveEsc = false
		if policy == LifecyclePolicyLongGAOnly {
			chosenModel = spec.LongGAModelID
			if chosenModel == "deterministic" {
				chosenLifecycle = "deterministic"
			} else {
				chosenLifecycle = "long_ga"
			}
		} else {
			chosenModel = spec.ModelID
			chosenLifecycle = spec.Lifecycle
		}
		chosenThinking = spec.ThinkingLevel
		chosenTier = spec.Tier
	}

	return ResolvedModelRoute{
		Role:                          string(spec.Role),
		Phase:                         spec.Phase,
		DisplayName:                   spec.DisplayName,
		ModelID:                       chosenModel,
		Tier:                          chosenTier,
		ThinkingLevel:                 chosenThinking,
		Lifecycle:                     chosenLifecycle,
		LifecyclePolicy:               policy,
		Escalated:                     effectiveEsc,
		EscalationConfidenceThreshold: spec.EscalationConfidenceThreshold,
		DeferredTierEligible:          spec.DeferredTierEligible,
		ImplicitCachePrefix:           spec.ImplicitCachePrefix,
		MediaProcessing:               spec.MediaProcessing,
		Rationale:                     spec.Rationale,
	}, nil
}

// ListAllRoutes returns all 15 resolved routes in canonical Phase 1 through Phase 7 order.
func (r *ModelRouter) ListAllRoutes() []ResolvedModelRoute {
	routes := make([]ResolvedModelRoute, 0, len(canonicalRoleOrder))
	for _, role := range canonicalRoleOrder {
		resolved, err := r.Resolve(role, false)
		if err == nil {
			routes = append(routes, resolved)
		}
	}
	return routes
}

// ResolveModelRoute resolves a single route using the provided policy (or MODEL_LIFECYCLE_POLICY when blank).
func ResolveModelRoute(role string, lifecyclePolicy string, escalate bool) (ResolvedModelRoute, error) {
	return NewModelRouter(lifecyclePolicy).ResolveByName(role, escalate)
}

func lifecycleForEscalationModel(modelID string) string {
	switch {
	case strings.HasPrefix(modelID, "gemini-4-"):
		return "short_ga"
	case modelID == "gemini-3.5-flash-lite":
		return "long_ga"
	default:
		return "preview"
	}
}

func escalatedTierForModel(modelID, defaultTier string) string {
	switch modelID {
	case "gemini-decision-1":
		return "decisions"
	case "gemini-3.5-flash-lite":
		return "fast"
	case "gemini-4-neon", "gemini-4-argon":
		return "frontier_pro"
	case "gemini-4-carbon":
		return "peak_audit"
	default:
		if defaultTier == "" {
			return "frontier_pro"
		}
		return "frontier_pro"
	}
}
