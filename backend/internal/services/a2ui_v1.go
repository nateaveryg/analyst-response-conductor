package services

import (
	"encoding/json"
	"fmt"
	"os"
	"regexp"
	"strings"
)

const (
	A2UIV1Version           = "1.0"
	A2UIV1StandardCatalogID = "https://a2ui.org/specification/v1_0/standard_catalog.json"
)

// ModelRoute mirrors app/core/model_router.py so Go and Python expose one unified routing contract.
type ModelRoute struct {
	Role               string `json:"role"`
	Phase              int    `json:"phase"`
	DisplayName        string `json:"display_name"`
	ModelID            string `json:"model_id"`
	Tier               string `json:"tier"`
	ThinkingLevel      string `json:"thinking_level,omitempty"`
	Lifecycle          string `json:"lifecycle"`
	LifecyclePolicy    string `json:"lifecycle_policy"`
	Escalated          bool   `json:"escalated,omitempty"`
	EscalationModelID  string `json:"escalation_model_id,omitempty"`
	EscalationThinking string `json:"escalation_thinking_level,omitempty"`
}

type modelRouteSpec struct {
	role                    string
	phase                   int
	displayName             string
	standardModel           string
	longGAModel             string
	tier                    string
	thinkingLevel           string
	lifecycle               string
	escalationModel         string
	escalationLongGAModel   string
	escalationThinkingLevel string
}

var canonicalModelRoleOrder = []string{
	"rfi_document_parser",
	"criteria_extraction",
	"portfolio_mapping",
	"governance_go_no_go",
	"sme_routing",
	"narrative_strategy",
	"charter_synthesis",
	"timeline_workback",
	"workbook_classifier",
	"vector_retrieval",
	"grounded_synthesis",
	"compliance_audit",
	"demo_script_architect",
	"executive_review",
	"orchestrator_chat",
}

var canonicalModelRoutes = map[string]modelRouteSpec{
	"rfi_document_parser": {
		role:          "rfi_document_parser",
		phase:         1,
		displayName:   "RFI Document Parser Sub-Agent",
		standardModel: "gemini-4-hydrogen",
		longGAModel:   "gemini-3.5-flash-lite",
		tier:          "workhorse",
		thinkingLevel: "LOW",
		lifecycle:     "short_ga",
	},
	"criteria_extraction": {
		role:          "criteria_extraction",
		phase:         1,
		displayName:   "Criteria Extraction Sub-Agent",
		standardModel: "gemini-4-neon",
		longGAModel:   "gemini-4-argon",
		tier:          "frontier_pro",
		thinkingLevel: "HIGH",
		lifecycle:     "short_ga",
	},
	"portfolio_mapping": {
		role:          "portfolio_mapping",
		phase:         1,
		displayName:   "Portfolio Mapping Sub-Agent",
		standardModel: "gemini-4-neon",
		longGAModel:   "gemini-4-argon",
		tier:          "frontier_pro",
		thinkingLevel: "MEDIUM",
		lifecycle:     "short_ga",
	},
	"governance_go_no_go": {
		role:          "governance_go_no_go",
		phase:         1,
		displayName:   "Governance Go/No-Go Sub-Agent",
		standardModel: "gemini-4-neon",
		longGAModel:   "gemini-4-argon",
		tier:          "frontier_pro",
		thinkingLevel: "HIGH",
		lifecycle:     "short_ga",
	},
	"sme_routing": {
		role:                  "sme_routing",
		phase:                 2,
		displayName:           "SME Routing Engine",
		standardModel:         "gemini-3.5-flash-lite",
		longGAModel:           "gemini-3.5-flash-lite",
		tier:                  "fast",
		thinkingLevel:         "MINIMAL",
		lifecycle:             "long_ga",
		escalationModel:       "gemini-decision-1",
		escalationLongGAModel: "gemini-3.5-flash-lite",
	},
	"narrative_strategy": {
		role:          "narrative_strategy",
		phase:         2,
		displayName:   "AR Narrative Strategy Sub-Agent",
		standardModel: "gemini-4-neon",
		longGAModel:   "gemini-4-argon",
		tier:          "frontier_pro",
		thinkingLevel: "HIGH",
		lifecycle:     "short_ga",
	},
	"charter_synthesis": {
		role:          "charter_synthesis",
		phase:         3,
		displayName:   "Kickoff Charter Synthesis Sub-Agent",
		standardModel: "gemini-4-hydrogen",
		longGAModel:   "gemini-3.5-flash-lite",
		tier:          "workhorse",
		thinkingLevel: "MEDIUM",
		lifecycle:     "short_ga",
	},
	"timeline_workback": {
		role:                    "timeline_workback",
		phase:                   3,
		displayName:             "Timeline Workback Engine",
		standardModel:           "deterministic",
		longGAModel:             "deterministic",
		tier:                    "deterministic",
		thinkingLevel:           "",
		lifecycle:               "deterministic",
		escalationModel:         "gemini-3.5-flash-lite",
		escalationLongGAModel:   "gemini-3.5-flash-lite",
		escalationThinkingLevel: "MINIMAL",
	},
	"workbook_classifier": {
		role:          "workbook_classifier",
		phase:         4,
		displayName:   "Multi-Tab Workbook Classifier",
		standardModel: "gemini-3.5-flash-lite",
		longGAModel:   "gemini-3.5-flash-lite",
		tier:          "fast",
		thinkingLevel: "MINIMAL",
		lifecycle:     "long_ga",
	},
	"vector_retrieval": {
		role:          "vector_retrieval",
		phase:         4,
		displayName:   "Vector Retrieval Sub-Agent",
		standardModel: "gemini-embedding-2",
		longGAModel:   "gemini-embedding-2",
		tier:          "embedding",
		thinkingLevel: "",
		lifecycle:     "long_ga",
	},
	"grounded_synthesis": {
		role:                    "grounded_synthesis",
		phase:                   4,
		displayName:             "Grounded Synthesis Sub-Agent",
		standardModel:           "gemini-4-hydrogen",
		longGAModel:             "gemini-3.5-flash-lite",
		tier:                    "workhorse",
		thinkingLevel:           "MEDIUM",
		lifecycle:               "short_ga",
		escalationModel:         "gemini-4-neon",
		escalationLongGAModel:   "gemini-4-argon",
		escalationThinkingLevel: "HIGH",
	},
	"compliance_audit": {
		role:                    "compliance_audit",
		phase:                   4,
		displayName:             "Compliance Audit Sub-Agent",
		standardModel:           "gemini-decision-1",
		longGAModel:             "gemini-3.5-flash-lite",
		tier:                    "decisions",
		thinkingLevel:           "",
		lifecycle:               "preview",
		escalationModel:         "gemini-4-neon",
		escalationLongGAModel:   "gemini-4-argon",
		escalationThinkingLevel: "HIGH",
	},
	"demo_script_architect": {
		role:          "demo_script_architect",
		phase:         5,
		displayName:   "AI Demo Script Architect Sub-Agent",
		standardModel: "gemini-4-neon",
		longGAModel:   "gemini-4-argon",
		tier:          "frontier_pro",
		thinkingLevel: "HIGH",
		lifecycle:     "short_ga",
	},
	"executive_review": {
		role:          "executive_review",
		phase:         6,
		displayName:   "VP/GM Executive Governance Sub-Agent",
		standardModel: "gemini-4-carbon",
		longGAModel:   "gemini-4-argon",
		tier:          "peak_audit",
		thinkingLevel: "HIGH",
		lifecycle:     "short_ga",
	},
	"orchestrator_chat": {
		role:          "orchestrator_chat",
		phase:         7,
		displayName:   "Conductor Conversational Orchestrator",
		standardModel: "gemini-4-hydrogen",
		longGAModel:   "gemini-3.5-flash-lite",
		tier:          "workhorse",
		thinkingLevel: "LOW",
		lifecycle:     "short_ga",
	},
}

// NormalizeLifecyclePolicy maps explicit overrides or MODEL_LIFECYCLE_POLICY to "standard" or "long_ga_only".
func NormalizeLifecyclePolicy(policy string) string {
	raw := strings.TrimSpace(policy)
	if raw == "" {
		raw = strings.TrimSpace(os.Getenv("MODEL_LIFECYCLE_POLICY"))
	}
	switch strings.ToLower(raw) {
	case "long_ga_only", "long_ga", "regulated":
		return "long_ga_only"
	default:
		return "standard"
	}
}

// ResolveModelRoute resolves the concrete Gemini 4 model, thinking level, lifecycle posture,
// and escalation target for one of the 15 canonical sub-agent roles, honoring
// MODEL_LIFECYCLE_POLICY and MODEL_OVERRIDE_<ROLE_UPPER>.
func ResolveModelRoute(role string, policy string, escalate bool) ModelRoute {
	normRole := strings.ToLower(strings.TrimSpace(role))
	spec, ok := canonicalModelRoutes[normRole]
	if !ok {
		spec = canonicalModelRoutes["orchestrator_chat"]
	}

	effectivePolicy := NormalizeLifecyclePolicy(policy)
	longGA := effectivePolicy == "long_ga_only"

	envKey := "MODEL_OVERRIDE_" + strings.ToUpper(spec.role)
	envOverride := strings.TrimSpace(os.Getenv(envKey))

	chosenModel := spec.standardModel
	chosenThinking := spec.thinkingLevel
	chosenLifecycle := spec.lifecycle
	chosenTier := spec.tier
	escalated := false

	escalationTarget := spec.escalationModel
	if longGA && spec.escalationLongGAModel != "" {
		escalationTarget = spec.escalationLongGAModel
	}

	switch {
	case envOverride != "":
		chosenModel = envOverride
		chosenLifecycle = "override"
		if escalate && spec.escalationThinkingLevel != "" {
			chosenThinking = spec.escalationThinkingLevel
			escalated = true
		}
	case escalate && spec.escalationModel != "":
		escalated = true
		if longGA {
			chosenModel = spec.escalationLongGAModel
			if chosenModel == "" {
				chosenModel = spec.longGAModel
			}
			chosenLifecycle = "long_ga"
		} else {
			chosenModel = spec.escalationModel
			if strings.HasPrefix(chosenModel, "gemini-4-") {
				chosenLifecycle = "short_ga"
			} else if chosenModel == "gemini-3.5-flash-lite" {
				chosenLifecycle = "long_ga"
			} else {
				chosenLifecycle = "preview"
			}
		}
		if spec.escalationThinkingLevel != "" {
			chosenThinking = spec.escalationThinkingLevel
		}
		if chosenModel == "gemini-4-neon" || chosenModel == "gemini-4-argon" {
			chosenTier = "frontier_pro"
		}
	case longGA:
		chosenModel = spec.longGAModel
		if chosenModel == "deterministic" {
			chosenLifecycle = "deterministic"
		} else {
			chosenLifecycle = "long_ga"
		}
	}

	return ModelRoute{
		Role:               spec.role,
		Phase:              spec.phase,
		DisplayName:        spec.displayName,
		ModelID:            chosenModel,
		Tier:               chosenTier,
		ThinkingLevel:      chosenThinking,
		Lifecycle:          chosenLifecycle,
		LifecyclePolicy:    effectivePolicy,
		Escalated:          escalated,
		EscalationModelID:  escalationTarget,
		EscalationThinking: spec.escalationThinkingLevel,
	}
}

// GetModelRoutingMatrix returns the active Gemini 4 per-agent routing matrix across all 15 roles.
func GetModelRoutingMatrix(policy string) map[string]interface{} {
	effectivePolicy := NormalizeLifecyclePolicy(policy)

	routes := make([]ModelRoute, 0, len(canonicalModelRoleOrder))
	for _, role := range canonicalModelRoleOrder {
		routes = append(routes, ResolveModelRoute(role, effectivePolicy, false))
	}

	phases := make(map[string]interface{}, 7)
	for p := 1; p <= 7; p++ {
		phases[fmt.Sprintf("%d", p)] = GetPhaseModelSummary(p, effectivePolicy)
	}

	return map[string]interface{}{
		"lifecycle_policy":      effectivePolicy,
		"a2ui_protocol_version": A2UIV1Version,
		"routes":                routes,
		"phases":                phases,
	}
}

// GetPhaseModelSummary returns the primary routed Gemini 4 model for a lifecycle phase.
func GetPhaseModelSummary(phase int, policy string) map[string]interface{} {
	effectivePolicy := NormalizeLifecyclePolicy(policy)

	headlineRole := "criteria_extraction"
	switch phase {
	case 1:
		headlineRole = "criteria_extraction"
	case 2:
		headlineRole = "narrative_strategy"
	case 3:
		headlineRole = "charter_synthesis"
	case 4:
		headlineRole = "grounded_synthesis"
	case 5:
		headlineRole = "demo_script_architect"
	case 6:
		headlineRole = "executive_review"
	case 7:
		headlineRole = "orchestrator_chat"
	}

	route := ResolveModelRoute(headlineRole, effectivePolicy, false)
	return map[string]interface{}{
		"phase":                  phase,
		"lifecycle_policy":       effectivePolicy,
		"primary_model":          route.ModelID,
		"primary_tier":           route.Tier,
		"primary_thinking_level": route.ThinkingLevel,
	}
}

// GetA2UIV1Catalog returns the machine-readable A2UI 1.0 standard catalog definition.
func GetA2UIV1Catalog() map[string]interface{} {
	return map[string]interface{}{
		"protocol":           "A2UI",
		"version":            A2UIV1Version,
		"catalogId":          A2UIV1StandardCatalogID,
		"supportedRenderers": []string{"web-core-v1", "flutter-a2ui-v1"},
		"allowedUrlSchemes":  []string{"http", "https", "mailto", "tel"},
		"components":         []string{"Badge", "Button", "Card", "Column", "Divider", "Row", "SectionBox", "Table", "Text", "TextField"},
		"operations":         []string{"createSurface", "updateComponents", "updateDataModel", "deleteSurface", "userAction"},
	}
}

var (
	reA2UIGoTag = regexp.MustCompile(`(?s)<a2ui-json>\s*(.*?)\s*</a2ui-json>`)
	reUnsafeID  = regexp.MustCompile(`[^A-Za-z0-9_]`)
)

func safeMapString(m map[string]interface{}, key, fallback string) string {
	val, exists := m[key]
	if !exists || val == nil {
		return fallback
	}
	str := strings.TrimSpace(fmt.Sprintf("%v", val))
	if str == "" || str == "<nil>" {
		return fallback
	}
	return str
}

func sanitizeGoNodeID(raw, fallback string) string {
	cleaned := strings.Trim(reUnsafeID.ReplaceAllString(raw, "_"), "_")
	if cleaned == "" || cleaned == "Surface" || (cleaned[0] >= '0' && cleaned[0] <= '9') {
		return fallback
	}
	return cleaned
}

// CompileLegacyPayloadToA2UIV1 translates a legacy Go `<a2ui-json>` string into canonical A2UI 1.0 messages.
func CompileLegacyPayloadToA2UIV1(rawPayload string, phase int, contextData map[string]interface{}, modelRouting map[string]interface{}) []map[string]interface{} {
	jsonStr := strings.TrimSpace(rawPayload)
	if m := reA2UIGoTag.FindStringSubmatch(rawPayload); len(m) > 1 {
		jsonStr = strings.TrimSpace(m[1])
	}

	var legacy map[string]interface{}
	if err := json.Unmarshal([]byte(jsonStr), &legacy); err != nil {
		return nil
	}

	rawSurfaceID := safeMapString(legacy, "surface_id", "")
	if rawSurfaceID == "" {
		rawSurfaceID = safeMapString(legacy, "surfaceId", "")
	}
	surfaceID := sanitizeGoNodeID(rawSurfaceID, fmt.Sprintf("phase_%d_surface", phase))

	flatComponents := []map[string]interface{}{}
	rootChildren := []string{}
	nodeSeq := 1

	if comps, ok := legacy["components"].([]interface{}); ok {
		for _, item := range comps {
			compMap, ok := item.(map[string]interface{})
			if !ok {
				continue
			}
			props, _ := compMap["properties"].(map[string]interface{})
			if props == nil {
				continue
			}

			if title, ok := props["title"].(string); ok && title != "" {
				id := fmt.Sprintf("n_title_%d", nodeSeq)
				nodeSeq++
				flatComponents = append(flatComponents, map[string]interface{}{
					"id":        id,
					"component": "Text",
					"text":      title,
					"usageHint": "h2",
				})
				rootChildren = append(rootChildren, id)
			}
			if subtitle, ok := props["subtitle"].(string); ok && subtitle != "" {
				id := fmt.Sprintf("n_sub_%d", nodeSeq)
				nodeSeq++
				flatComponents = append(flatComponents, map[string]interface{}{
					"id":        id,
					"component": "Text",
					"text":      subtitle,
					"usageHint": "caption",
				})
				rootChildren = append(rootChildren, id)
			}
			if desc, ok := props["description"].(string); ok && desc != "" {
				id := fmt.Sprintf("n_desc_%d", nodeSeq)
				nodeSeq++
				flatComponents = append(flatComponents, map[string]interface{}{
					"id":        id,
					"component": "Text",
					"text":      desc,
					"usageHint": "body",
				})
				rootChildren = append(rootChildren, id)
			}
			if md, ok := props["markdown_content"].(string); ok && md != "" {
				id := fmt.Sprintf("n_md_%d", nodeSeq)
				nodeSeq++
				flatComponents = append(flatComponents, map[string]interface{}{
					"id":        id,
					"component": "Text",
					"text":      md,
					"usageHint": "body",
				})
				rootChildren = append(rootChildren, id)
			}
			if guidelines, ok := props["guidelines"].([]interface{}); ok && len(guidelines) > 0 {
				items := make([]string, 0, len(guidelines))
				for _, gItem := range guidelines {
					if s, ok := gItem.(string); ok && strings.TrimSpace(s) != "" {
						items = append(items, s)
					}
				}
				if len(items) > 0 {
					id := fmt.Sprintf("n_sec_%d", nodeSeq)
					nodeSeq++
					flatComponents = append(flatComponents, map[string]interface{}{
						"id":        id,
						"component": "SectionBox",
						"header":    "Key Guidelines & Milestones",
						"items":     items,
					})
					rootChildren = append(rootChildren, id)
				}
			}
			if tables, ok := props["tables"].([]interface{}); ok {
				for _, tItem := range tables {
					tMap, ok := tItem.(map[string]interface{})
					if !ok {
						continue
					}
					headers := []string{}
					if rawHdrs, ok := tMap["headers"].([]interface{}); ok {
						for _, h := range rawHdrs {
							headers = append(headers, fmt.Sprintf("%v", h))
						}
					}
					rows := [][]string{}
					if rawRows, ok := tMap["rows"].([]interface{}); ok {
						for _, r := range rawRows {
							if rSlice, ok := r.([]interface{}); ok {
								rowStrs := make([]string, 0, len(rSlice))
								for _, cell := range rSlice {
									rowStrs = append(rowStrs, fmt.Sprintf("%v", cell))
								}
								rows = append(rows, rowStrs)
							}
						}
					}
					if len(headers) > 0 || len(rows) > 0 {
						id := fmt.Sprintf("n_tbl_%d", nodeSeq)
						nodeSeq++
						flatComponents = append(flatComponents, map[string]interface{}{
							"id":        id,
							"component": "Table",
							"headers":   headers,
							"rows":      rows,
						})
						rootChildren = append(rootChildren, id)
					}
				}
			}
			if fields, ok := props["fields"].([]interface{}); ok {
				for _, f := range fields {
					fMap, ok := f.(map[string]interface{})
					if !ok {
						continue
					}
					fieldName := safeMapString(fMap, "name", fmt.Sprintf("field_%d", nodeSeq))
					fid := sanitizeGoNodeID("f_"+fieldName, fmt.Sprintf("n_field_%d", nodeSeq))
					nodeSeq++
					flatComponents = append(flatComponents, map[string]interface{}{
						"id":          fid,
						"component":   "TextField",
						"label":       safeMapString(fMap, "label", "Input"),
						"placeholder": safeMapString(fMap, "placeholder", ""),
						"dataBinding": fmt.Sprintf("/intake/%s", sanitizeGoNodeID(fieldName, fid)),
						"multiline":   safeMapString(fMap, "type", "text") == "textarea",
					})
					rootChildren = append(rootChildren, fid)
				}
			}
			if actions, ok := props["actions"].([]interface{}); ok {
				rowChildIDs := []string{}
				for _, a := range actions {
					aMap, ok := a.(map[string]interface{})
					if !ok {
						continue
					}
					actID := safeMapString(aMap, "action_id", safeMapString(aMap, "id", ""))
					bid := fmt.Sprintf("n_btn_%d", nodeSeq)
					nodeSeq++
					flatComponents = append(flatComponents, map[string]interface{}{
						"id":        bid,
						"component": "Button",
						"label":     safeMapString(aMap, "label", "Action"),
						"primary":   aMap["primary"] != false,
						"action": map[string]interface{}{
							"name":    actID,
							"eventId": actID,
						},
					})
					rowChildIDs = append(rowChildIDs, bid)
				}
				if len(rowChildIDs) > 0 {
					rowID := fmt.Sprintf("n_row_%d", nodeSeq)
					nodeSeq++
					flatComponents = append(flatComponents, map[string]interface{}{
						"id":        rowID,
						"component": "Row",
						"children":  rowChildIDs,
					})
					rootChildren = append(rootChildren, rowID)
				}
			}
		}
	}

	allComponents := append([]map[string]interface{}{
		{
			"id":        "root",
			"component": "Column",
			"children":  rootChildren,
		},
	}, flatComponents...)

	messages := []map[string]interface{}{
		{
			"version": A2UIV1Version,
			"createSurface": map[string]interface{}{
				"surfaceId": surfaceID,
				"catalogId": A2UIV1StandardCatalogID,
				"theme": map[string]interface{}{
					"primaryColor": "#1A73E8",
					"surfaceTint":  "#F8FAFC",
				},
				"metadata": map[string]interface{}{
					"phase":        phase,
					"modelRouting": modelRouting,
				},
			},
		},
		{
			"version": A2UIV1Version,
			"updateComponents": map[string]interface{}{
				"surfaceId":  surfaceID,
				"components": allComponents,
			},
		},
	}

	if len(contextData) > 0 {
		safeCtx := make(map[string]interface{})
		for k, v := range contextData {
			if k == "__proto__" || k == "constructor" || k == "prototype" || strings.Contains(k, "..") {
				continue
			}
			safeCtx[k] = v
		}
		if len(safeCtx) > 0 {
			messages = append(messages, map[string]interface{}{
				"version": A2UIV1Version,
				"updateDataModel": map[string]interface{}{
					"surfaceId": surfaceID,
					"path":      "/intake",
					"value":     safeCtx,
				},
			})
		}
	}

	return messages
}
