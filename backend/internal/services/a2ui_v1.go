package services

import (
	"encoding/json"
	"fmt"
	"regexp"
	"strings"
)

const (
	A2UIV1Version           = "1.0"
	A2UIV1StandardCatalogID = "https://a2ui.org/specification/v1_0/standard_catalog.json"
)

// ModelRoute mirrors app/core/model_router.py so Go and Python expose one unified routing contract.
type ModelRoute struct {
	Role           string `json:"role"`
	Phase          int    `json:"phase"`
	DisplayName    string `json:"display_name"`
	ModelID        string `json:"model_id"`
	Tier           string `json:"tier"`
	ThinkingLevel  string `json:"thinking_level,omitempty"`
	Lifecycle      string `json:"lifecycle"`
	LifecyclePolicy string `json:"lifecycle_policy"`
}

// GetModelRoutingMatrix returns the active Gemini 4 per-agent routing matrix.
func GetModelRoutingMatrix(policy string) map[string]interface{} {
	norm := strings.ToLower(strings.TrimSpace(policy))
	longGA := norm == "long_ga_only" || norm == "long_ga" || norm == "regulated"
	effectivePolicy := "standard"
	if longGA {
		effectivePolicy = "long_ga_only"
	}

	pick := func(std, lga string) string {
		if longGA {
			return lga
		}
		return std
	}
	lc := func(std string) string {
		if longGA && std != "deterministic" {
			return "long_ga"
		}
		return std
	}

	routes := []ModelRoute{
		{Role: "rfi_document_parser", Phase: 1, DisplayName: "RFI Document Parser Sub-Agent", ModelID: pick("gemini-4-hydrogen", "gemini-3.5-flash-lite"), Tier: "workhorse", ThinkingLevel: "LOW", Lifecycle: lc("short_ga"), LifecyclePolicy: effectivePolicy},
		{Role: "criteria_extraction", Phase: 1, DisplayName: "Criteria Extraction Sub-Agent", ModelID: pick("gemini-4-neon", "gemini-4-argon"), Tier: "frontier_pro", ThinkingLevel: "HIGH", Lifecycle: lc("short_ga"), LifecyclePolicy: effectivePolicy},
		{Role: "portfolio_mapping", Phase: 1, DisplayName: "Portfolio Mapping Sub-Agent", ModelID: pick("gemini-4-neon", "gemini-4-argon"), Tier: "frontier_pro", ThinkingLevel: "MEDIUM", Lifecycle: lc("short_ga"), LifecyclePolicy: effectivePolicy},
		{Role: "governance_go_no_go", Phase: 1, DisplayName: "Governance Go/No-Go Sub-Agent", ModelID: pick("gemini-4-neon", "gemini-4-argon"), Tier: "frontier_pro", ThinkingLevel: "HIGH", Lifecycle: lc("short_ga"), LifecyclePolicy: effectivePolicy},
		{Role: "sme_routing", Phase: 2, DisplayName: "SME Routing Engine", ModelID: "gemini-3.5-flash-lite", Tier: "fast", ThinkingLevel: "MINIMAL", Lifecycle: "long_ga", LifecyclePolicy: effectivePolicy},
		{Role: "narrative_strategy", Phase: 2, DisplayName: "AR Narrative Strategy Sub-Agent", ModelID: pick("gemini-4-neon", "gemini-4-argon"), Tier: "frontier_pro", ThinkingLevel: "HIGH", Lifecycle: lc("short_ga"), LifecyclePolicy: effectivePolicy},
		{Role: "charter_synthesis", Phase: 3, DisplayName: "Kickoff Charter Synthesis Sub-Agent", ModelID: pick("gemini-4-hydrogen", "gemini-3.5-flash-lite"), Tier: "workhorse", ThinkingLevel: "MEDIUM", Lifecycle: lc("short_ga"), LifecyclePolicy: effectivePolicy},
		{Role: "timeline_workback", Phase: 3, DisplayName: "Timeline Workback Engine", ModelID: "deterministic", Tier: "deterministic", Lifecycle: "deterministic", LifecyclePolicy: effectivePolicy},
		{Role: "workbook_classifier", Phase: 4, DisplayName: "Multi-Tab Workbook Classifier", ModelID: "gemini-3.5-flash-lite", Tier: "fast", ThinkingLevel: "MINIMAL", Lifecycle: "long_ga", LifecyclePolicy: effectivePolicy},
		{Role: "vector_retrieval", Phase: 4, DisplayName: "Vector Retrieval Sub-Agent", ModelID: "gemini-embedding-2", Tier: "embedding", Lifecycle: "long_ga", LifecyclePolicy: effectivePolicy},
		{Role: "grounded_synthesis", Phase: 4, DisplayName: "Grounded Synthesis Sub-Agent", ModelID: pick("gemini-4-hydrogen", "gemini-3.5-flash-lite"), Tier: "workhorse", ThinkingLevel: "MEDIUM", Lifecycle: lc("short_ga"), LifecyclePolicy: effectivePolicy},
		{Role: "compliance_audit", Phase: 4, DisplayName: "Compliance Audit Sub-Agent", ModelID: pick("gemini-decision-1", "gemini-3.5-flash-lite"), Tier: "decisions", Lifecycle: lc("preview"), LifecyclePolicy: effectivePolicy},
		{Role: "demo_script_architect", Phase: 5, DisplayName: "AI Demo Script Architect Sub-Agent", ModelID: pick("gemini-4-neon", "gemini-4-argon"), Tier: "frontier_pro", ThinkingLevel: "HIGH", Lifecycle: lc("short_ga"), LifecyclePolicy: effectivePolicy},
		{Role: "executive_review", Phase: 6, DisplayName: "VP/GM Executive Governance Sub-Agent", ModelID: pick("gemini-4-carbon", "gemini-4-argon"), Tier: "peak_audit", ThinkingLevel: "HIGH", Lifecycle: lc("short_ga"), LifecyclePolicy: effectivePolicy},
		{Role: "orchestrator_chat", Phase: 7, DisplayName: "Conductor Conversational Orchestrator", ModelID: pick("gemini-4-hydrogen", "gemini-3.5-flash-lite"), Tier: "workhorse", ThinkingLevel: "LOW", Lifecycle: lc("short_ga"), LifecyclePolicy: effectivePolicy},
	}

	phases := make(map[string]interface{})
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
	norm := strings.ToLower(strings.TrimSpace(policy))
	longGA := norm == "long_ga_only" || norm == "long_ga" || norm == "regulated"
	effectivePolicy := "standard"
	if longGA {
		effectivePolicy = "long_ga_only"
	}

	pick := func(std, lga string) string {
		if longGA {
			return lga
		}
		return std
	}

	primaryModel := pick("gemini-4-neon", "gemini-4-argon")
	primaryTier := "frontier_pro"
	thinking := "HIGH"
	switch phase {
	case 3:
		primaryModel = pick("gemini-4-hydrogen", "gemini-3.5-flash-lite")
		primaryTier = "workhorse"
		thinking = "MEDIUM"
	case 4:
		primaryModel = pick("gemini-4-hydrogen", "gemini-3.5-flash-lite")
		primaryTier = "workhorse"
		thinking = "MEDIUM"
	case 6:
		primaryModel = pick("gemini-4-carbon", "gemini-4-argon")
		primaryTier = "peak_audit"
		thinking = "HIGH"
	case 7:
		primaryModel = pick("gemini-4-hydrogen", "gemini-3.5-flash-lite")
		primaryTier = "workhorse"
		thinking = "LOW"
	}

	return map[string]interface{}{
		"phase":                  phase,
		"lifecycle_policy":       effectivePolicy,
		"primary_model":          primaryModel,
		"primary_tier":           primaryTier,
		"primary_thinking_level": thinking,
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
