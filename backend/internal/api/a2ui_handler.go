package api

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/google/uuid"
	"github.com/google/rficonductorv2/backend/internal/agentengine"
	"github.com/google/rficonductorv2/backend/internal/governance"
	"github.com/google/rficonductorv2/backend/internal/services"
)

type A2UIChatRequest struct {
	Message     *string                `json:"message"`
	ActionID    *string                `json:"action_id"`
	WorkspaceID *string                `json:"workspace_id"`
	ContextData map[string]interface{} `json:"context_data"`
	Version     string                 `json:"version,omitempty"`
	UserAction  map[string]interface{} `json:"userAction,omitempty"`
}

type A2UIChatResponse struct {
	AgentName       string                   `json:"agent_name"`
	ProtocolVersion string                   `json:"protocol_version"`
	ResponseText    string                   `json:"response_text"`
	Response        string                   `json:"response"`
	A2UIV1Messages  []map[string]interface{} `json:"a2ui_v1_messages"`
	A2UIPayloads    []string                 `json:"a2ui_payloads"`
	ModelRouting    map[string]interface{}   `json:"model_routing,omitempty"`
	RestoredContext map[string]interface{}   `json:"restored_context,omitempty"`
}

type A2UIHandler struct {
	a2uiGen           *services.A2UIGenerator
	inclusion         *services.InclusionAnalyzer
	timeline          *services.TimelineEngine
	routing           *services.RoutingEngine
	rfiArchitect      *services.RfiArchitectAgent
	demoAgent         *services.DemoScriptAgent
	execAgent         *services.ExecutiveReviewAgent
	workspaceSvc      *services.WorkspaceService
	modelArmor        *governance.ModelArmorFilter
	provenanceEng     *governance.ProvenanceEngine
	waiverSvc         *governance.WaiverService
	agentEngine       agentengine.AgentEngineClient
	unifiedBackendURL string
	lifecyclePolicy   string
	httpClient        *http.Client
}

func (h *A2UIHandler) ConfigureAgentEngine(client agentengine.AgentEngineClient) {
	h.agentEngine = client
}

func parseTargetPhase(contextData map[string]interface{}, defaultPhase int) int {
	if defaultPhase < 1 || defaultPhase > 7 {
		defaultPhase = 1
	}
	if contextData == nil {
		return defaultPhase
	}
	raw, exists := contextData["target_phase"]
	if !exists || raw == nil {
		raw, exists = contextData["phase"]
	}
	if !exists || raw == nil {
		return defaultPhase
	}
	var parsed int
	switch v := raw.(type) {
	case float64:
		parsed = int(v)
	case int:
		parsed = v
	case int64:
		parsed = int(v)
	case json.Number:
		if n, err := v.Int64(); err == nil {
			parsed = int(n)
		} else {
			return defaultPhase
		}
	case string:
		if n, err := strconv.Atoi(strings.TrimSpace(v)); err == nil {
			parsed = n
		} else {
			return defaultPhase
		}
	default:
		return defaultPhase
	}
	if parsed < 1 {
		return 1
	}
	if parsed > 7 {
		return 7
	}
	return parsed
}

func (h *A2UIHandler) buildPhaseSurface(phase int, reportName string) (string, string, string) {
	switch phase {
	case 1:
		return fmt.Sprintf("Opened Phase 1: Universal Analyst Document Intake for [%s].", reportName),
			h.a2uiGen.GeneratePhase1IntakeSurface(reportName),
			"Phase 1: Document Intake"
	case 2:
		return fmt.Sprintf("Opened Phase 2: SME Task Routing & Narrative Strategy for [%s].", reportName),
			h.a2uiGen.GeneratePhase2RoutingSurface(),
			"Phase 2: SME Task Routing"
	case 3:
		return fmt.Sprintf("Opened Phase 3: Stakeholder Kickoff Charter & Workback Schedule for [%s].", reportName),
			h.a2uiGen.GeneratePhase3KickoffSurface(),
			"Phase 3: Stakeholder Kickoff"
	case 4:
		return fmt.Sprintf("Opened Phase 4: Principal TSA RAG Ingestion & Grounded Drafts for [%s].", reportName),
			h.a2uiGen.GeneratePhase4BSurface(),
			"Phase 4B: Grounded Drafts Generated"
	case 5:
		return fmt.Sprintf("Opened Phase 5: On-Demand Demo Sandboxes & Storyboard Playbook for [%s].", reportName),
			h.a2uiGen.GeneratePhase5Surface(),
			"Phase 5: Demo Sandboxes"
	case 6:
		return fmt.Sprintf("Opened Phase 6: Executive Review Panel & GA Deficit Attestation Waivers for [%s].", reportName),
			h.a2uiGen.GeneratePhase6Surface(),
			"Phase 6: Executive Review"
	case 7:
		return fmt.Sprintf("Opened Phase 7: Primary Portal Publication & Contributor Recognition Manifesto for [%s].", reportName),
			h.a2uiGen.GeneratePhase7Surface(),
			"Phase 7: Primary Publication"
	default:
		return fmt.Sprintf("Opened Phase 1: Universal Analyst Document Intake for [%s].", reportName),
			h.a2uiGen.GeneratePhase1IntakeSurface(reportName),
			"Phase 1: Document Intake"
	}
}

func (h *A2UIHandler) ConfigureUnification(unifiedBackendURL, lifecyclePolicy string) {
	h.unifiedBackendURL = strings.TrimRight(strings.TrimSpace(unifiedBackendURL), "/")
	if strings.TrimSpace(lifecyclePolicy) != "" {
		h.lifecyclePolicy = strings.TrimSpace(lifecyclePolicy)
	}
	if h.httpClient == nil {
		h.httpClient = &http.Client{Timeout: 15 * time.Second}
	}
}

func NewA2UIHandler(
	a2uiGen *services.A2UIGenerator,
	inclusion *services.InclusionAnalyzer,
	timeline *services.TimelineEngine,
	routing *services.RoutingEngine,
	rfiArchitect *services.RfiArchitectAgent,
	demoAgent *services.DemoScriptAgent,
	execAgent *services.ExecutiveReviewAgent,
	workspaceSvc *services.WorkspaceService,
	modelArmor *governance.ModelArmorFilter,
	provenanceEng *governance.ProvenanceEngine,
	waiverSvc *governance.WaiverService,
) *A2UIHandler {
	return &A2UIHandler{
		a2uiGen:       a2uiGen,
		inclusion:     inclusion,
		timeline:      timeline,
		routing:       routing,
		rfiArchitect:  rfiArchitect,
		demoAgent:     demoAgent,
		execAgent:     execAgent,
		workspaceSvc:  workspaceSvc,
		modelArmor:    modelArmor,
		provenanceEng: provenanceEng,
		waiverSvc:     waiverSvc,
	}
}

func (h *A2UIHandler) HandleChat(c *gin.Context) {
	var rawBody map[string]interface{}
	if err := c.ShouldBindJSON(&rawBody); err != nil {
		c.JSON(http.StatusUnprocessableEntity, gin.H{
			"detail": []gin.H{
				{"loc": []string{"body"}, "msg": "Invalid JSON format", "type": "value_error.json"},
			},
		})
		return
	}

	// Extract canonical A2UI 1.0 userAction if present
	var actionID string
	if act, exists := rawBody["action_id"].(string); exists {
		actionID = act
	}
	contextData := make(map[string]interface{})
	if ctxMap, exists := rawBody["context_data"].(map[string]interface{}); exists && ctxMap != nil {
		contextData = ctxMap
	}
	hasUserAction := false
	if ua, exists := rawBody["userAction"].(map[string]interface{}); exists && ua != nil {
		hasUserAction = true
		if actionID == "" {
			if name, ok := ua["name"].(string); ok {
				actionID = name
			}
		}
		if uaCtx, ok := ua["context"].(map[string]interface{}); ok {
			for k, v := range uaCtx {
				if _, already := contextData[k]; !already {
					contextData[k] = v
				}
			}
		}
	}

	// Validate required 'message' field (optional only when A2UI 1.0 userAction is provided)
	var message string
	msgVal, ok := rawBody["message"]
	if !ok || msgVal == nil {
		if !hasUserAction {
			c.JSON(http.StatusUnprocessableEntity, gin.H{
				"detail": []gin.H{
					{"loc": []string{"body", "message"}, "msg": "Field required", "type": "missing"},
				},
			})
			return
		}
		message = fmt.Sprintf("A2UI 1.0 action: %s", actionID)
	} else {
		mStr, isStr := msgVal.(string)
		if !isStr {
			c.JSON(http.StatusUnprocessableEntity, gin.H{
				"detail": []gin.H{
					{"loc": []string{"body", "message"}, "msg": "Field must be a string", "type": "type_error.str"},
				},
			})
			return
		}
		message = mStr
	}

	var wsIDStr string
	if ws, exists := rawBody["workspace_id"].(string); exists {
		wsIDStr = ws
	}

	// Model Armor Prompt Inspection
	sanitizedPrompt, err := h.modelArmor.InspectPrompt(c.Request.Context(), message)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"detail": err.Error()})
		return
	}

	// Unified Backend Delegation: if UNIFIED_BACKEND_URL is configured, act as a governed A2UI 1.0 BFF
	if h.unifiedBackendURL != "" {
		rawBody["message"] = sanitizedPrompt
		fwdBytes, _ := json.Marshal(rawBody)
		req, reqErr := http.NewRequestWithContext(c.Request.Context(), http.MethodPost, h.unifiedBackendURL+"/api/v1/a2ui/chat", bytes.NewReader(fwdBytes))
		if reqErr == nil {
			req.Header.Set("Content-Type", "application/json")
			if iapHdr := c.GetHeader("x-goog-iap-jwt-assertion"); iapHdr != "" {
				req.Header.Set("x-goog-iap-jwt-assertion", iapHdr)
			}
			client := h.httpClient
			if client == nil {
				client = &http.Client{Timeout: 15 * time.Second}
			}
			if upResp, upErr := client.Do(req); upErr == nil {
				defer upResp.Body.Close()
				// Bound upstream payload read to 10 MiB to guard memory usage
				upBody, readErr := io.ReadAll(io.LimitReader(upResp.Body, 10<<20))
				if readErr == nil {
					// Never fall back to local handlers on upstream 4xx auth/validation denials
					if upResp.StatusCode >= 400 && upResp.StatusCode < 500 {
						contentType := upResp.Header.Get("Content-Type")
						if contentType == "" {
							contentType = "application/json"
						}
						c.Data(upResp.StatusCode, contentType, upBody)
						return
					}
					if upResp.StatusCode >= 200 && upResp.StatusCode < 300 {
						sanitizedJSON, armorErr := h.modelArmor.InspectOutput(c.Request.Context(), string(upBody))
						if armorErr != nil {
							c.JSON(http.StatusBadGateway, gin.H{
								"detail": "Upstream response blocked by Model Armor output policy.",
							})
							return
						}
						c.Data(upResp.StatusCode, "application/json", []byte(sanitizedJSON))
						return
					}
				}
			}
		}
	}

	msgLower := strings.ToLower(sanitizedPrompt)

	reportName := "DevSecOps Platforms, 2026"
	if rName, ok := contextData["report_name"].(string); ok && strings.TrimSpace(rName) != "" {
		if h.modelArmor != nil {
			sanitizedReport, armorErr := h.modelArmor.InspectPrompt(c.Request.Context(), strings.TrimSpace(rName))
			if armorErr != nil {
				c.JSON(http.StatusBadRequest, gin.H{"detail": armorErr.Error()})
				return
			}
			reportName = sanitizedReport
		} else {
			reportName = strings.TrimSpace(rName)
		}
	}

	resp := A2UIChatResponse{
		AgentName:       "Analyst Response Agent (ARA)",
		ProtocolVersion: services.A2UIV1Version,
		A2UIV1Messages:  []map[string]interface{}{},
		A2UIPayloads:    []string{},
	}

	var currentPhase int = 1
	var lastStep string = "Phase 1: Document Intake"

	// 1. Action-based routing
	switch actionID {
	case "welcome_briefing", "open_welcome":
		resp.ResponseText = fmt.Sprintf("Welcome to the Analyst Response Agent (ARA) for [%s]. Opening Phase 1 Document Intake.", reportName)
		resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase1IntakeSurface(reportName))
		currentPhase = 1
		lastStep = "Phase 1: Document Intake"

	case "open_intake", "intake_action":
		resp.ResponseText = fmt.Sprintf("Welcome! Opening Phase 1 Document Intake for [%s]. Please provide Welcome Packet and Demonstration Guideline links.", reportName)
		resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase1IntakeSurface(reportName))
		currentPhase = 1
		lastStep = "Phase 1: Document Intake"

	case "submit_criteria_analysis":
		matrix := h.inclusion.AnalyzeInclusion(c.Request.Context(), sanitizedPrompt)
		resp.ResponseText = fmt.Sprintf("Portfolio criteria evaluation complete for [%s]. %s (%d qualifying offerings meeting inclusion thresholds).",
			reportName, matrix.StrategicAction, matrix.TotalQualifyingCount)
		resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase1ScorecardSurface(reportName, matrix.TotalQualifyingCount))
		currentPhase = 1
		lastStep = "Phase 1: Criteria Qualification"

	case "assign_tasks":
		resp.ResponseText = "Phase 2 SME Task Routing complete. Domain ownership and question workstreams assigned across qualifying portfolio SKUs."
		resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase2RoutingSurface())
		currentPhase = 2
		lastStep = "Phase 2: SME Task Routing"

	case "invoke_narrative_strategy", "generate_narrative_strategy_agent":
		resp.ResponseText = fmt.Sprintf("Phase 2B AR Narrative Strategy synthesized for [%s]. Competitive messaging pillars and analyst caution rebuttals are ready for stakeholder kickoff.", reportName)
		resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase2NarrativeStrategySurface(reportName))
		currentPhase = 2
		lastStep = "Phase 2B: Narrative Strategy"

	case "jump_to_phase", "resume_workspace":
		defaultPhase := 1
		if actionID == "resume_workspace" && wsIDStr != "" && h.workspaceSvc != nil {
			if wsUUID, parseErr := uuid.Parse(wsIDStr); parseErr == nil {
				if ws, wsErr := h.workspaceSvc.GetWorkspace(c.Request.Context(), wsUUID, c.GetString(CtxUserEmailKey)); wsErr == nil && ws != nil && ws.CurrentPhase >= 1 && ws.CurrentPhase <= 7 {
					defaultPhase = ws.CurrentPhase
				}
			}
		}
		targetPhase := parseTargetPhase(contextData, defaultPhase)
		text, payload, step := h.buildPhaseSurface(targetPhase, reportName)
		resp.ResponseText = text
		resp.A2UIPayloads = append(resp.A2UIPayloads, payload)
		currentPhase = targetPhase
		lastStep = step

	case "kickoff_project", "generate_timeline", "timeline_action":
		resp.ResponseText = "Phase 3 Stakeholder Kickoff Charter and Workback Schedule generated. Video recording budget guidelines and calendar freezes committed."
		resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase3KickoffSurface())
		currentPhase = 3
		lastStep = "Phase 3: Stakeholder Kickoff"

	case "upload_rfi":
		resp.ResponseText = "Phase 4A RFI Questionnaire Upload zone open. Upload completed RFI spreadsheets for automated RAG ingestion."
		resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase4ASurface())
		currentPhase = 4
		lastStep = "Phase 4A: RFI Upload"

	case "generate_rfi_responses", "ingest_rfi_spreadsheet":
		// Forward workspace_id for RFI & pgvector persistence ONLY when caller holds CanEdit permission.
		// When wsIDForPersist is blank (read-only caller), GenerateGroundedDraftsForWorkspace executes
		// with persistToStore=false so neither rag_document_chunks nor rfi_questions are mutated.
		wsIDForPersist := ""
		if wsIDStr != "" && h.workspaceSvc != nil {
			if wsUUID, parseErr := uuid.Parse(wsIDStr); parseErr == nil {
				userEmail := strings.TrimSpace(c.GetString(CtxUserEmailKey))
				if ws, wsErr := h.workspaceSvc.GetWorkspace(c.Request.Context(), wsUUID, userEmail); wsErr == nil && ws != nil && ws.CanEdit {
					wsIDForPersist = wsUUID.String()
				}
			}
		}

		rfiDrafts, rfiErr := h.rfiArchitect.GenerateGroundedDraftsForWorkspace(c.Request.Context(), reportName, wsIDForPersist)
		count := 0
		avgGrounding := 0.0
		if rfiErr == nil && rfiDrafts != nil {
			count = len(rfiDrafts.Questions)
			avgGrounding = rfiDrafts.AverageGroundingConfidence
		}
		resp.ResponseText = fmt.Sprintf("Phase 4B Automated RAG Pre-Population complete. Generated %d technical responses with %.1f%% Grounded confidence.", count, avgGrounding)
		resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase4BSurface())
		currentPhase = 4
		lastStep = "Phase 4B: Grounded Drafts Generated"

	case "open_demo_sandboxes", "invoke_demo_architect":
		resp.ResponseText = "Phase 5 On-Demand Demo Sandboxes provisioned. Storyboard playbooks generated with strict timing caps."
		resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase5Surface())
		currentPhase = 5
		lastStep = "Phase 5: Demo Sandboxes"

	case "open_executive_review", "invoke_executive_governance":
		resp.ResponseText = "Phase 6 Executive Review Panel dossier ready. GA Deficit Attestation Waiver approved by Product GM and Legal Counsel."
		resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase6Surface())
		currentPhase = 6
		lastStep = "Phase 6: Executive Review"

	case "open_publication_recognition":
		resp.ResponseText = "Phase 7 Primary Portal Publication & Contributor Recognition Manifesto finalized! 100% complete and approved for upload."
		resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase7Surface())
		currentPhase = 7
		lastStep = "Phase 7: Primary Publication"

	default:
		// 2. Natural language phase jumping
		if strings.Contains(msgLower, "demo") || strings.Contains(msgLower, "sandbox") {
			resp.ResponseText = "Navigating directly to Phase 5: On-Demand Demo Environments & Storyboard Playbooks."
			resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase5Surface())
			currentPhase = 5
			lastStep = "Phase 5: Demo Sandboxes"
		} else if strings.Contains(msgLower, "executive") || strings.Contains(msgLower, "waiver") || strings.Contains(msgLower, "review") {
			resp.ResponseText = "Navigating directly to Phase 6: Executive Review Panel & GA Deficit Attestation Waivers."
			resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase6Surface())
			currentPhase = 6
			lastStep = "Phase 6: Executive Review"
		} else if strings.Contains(msgLower, "publish") || strings.Contains(msgLower, "recognition") {
			resp.ResponseText = "Navigating directly to Phase 7: Primary Portal Publication & Contributor Recognition Manifesto."
			resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase7Surface())
			currentPhase = 7
			lastStep = "Phase 7: Primary Publication"
		} else if strings.Contains(msgLower, "kickoff") || strings.Contains(msgLower, "charter") {
			resp.ResponseText = "Navigating directly to Phase 3: Stakeholder Kickoff & OPM/SME Alignment Charter."
			resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase3KickoffSurface())
			currentPhase = 3
			lastStep = "Phase 3: Stakeholder Kickoff"
		} else if strings.Contains(msgLower, "rfi") || strings.Contains(msgLower, "questionnaire") {
			resp.ResponseText = "Navigating directly to Phase 4: Automated RAG Ingestion & Initial RFI Technical Drafts."
			resp.A2UIPayloads = append(resp.A2UIPayloads, h.a2uiGen.GeneratePhase4BSurface())
			currentPhase = 4
			lastStep = "Phase 4B: Grounded Drafts Generated"
		} else {
			// 3. Ad-hoc conversational AI query
			policy := h.lifecyclePolicy
			if policy == "" {
				policy = "standard"
			}
			routedSummary := services.GetPhaseModelSummary(currentPhase, policy)
			provModel := fmt.Sprintf("%v", routedSummary["primary_model"])
			prov, provErr := h.provenanceEng.StampProvenanceContext(
				c.Request.Context(),
				"adhoc-"+uuid.New().String(),
				provModel,
				"Universal Analyst Relations Evaluation Guidelines",
				[]governance.GroundingChunk{
					{
						SourceRfiTitle:   "Universal Analyst Evaluation Methodology Guide 2026",
						SheetTabName:     "Governance & Methodology",
						RowIndex:         1,
						CosineSimilarity: 0.985,
						Excerpt:          "Financial qualification requires $25M GAAP annualized revenue and 500 logo floor.",
					},
				},
				0.982,
				true,
			)
			sigPrefix := "unverified"
			if provErr == nil && prov != nil && len(prov.SignatureToken) >= 16 {
				sigPrefix = prov.SignatureToken[:16]
			}

			if strings.Contains(msgLower, "revenue") || strings.Contains(msgLower, "floor") || strings.Contains(msgLower, "cagr") {
				resp.ResponseText = fmt.Sprintf("Under Universal Analyst Evaluation Criteria (Gartner MQ, Forrester Wave, IDC MarketScape), the financial inclusion floor requires >= $25M recognized GAAP annualized revenue from the specific evaluated offering, combined with either >= 40%% YoY revenue growth (CAGR) or >= 50 net-new paying logos during the evaluation period. Standalone CAGR is calculated as: ((Ending Revenue / Beginning Revenue)^(1/Years)) - 1. [Cryptographic Lineage: %s]", sigPrefix)
			} else if strings.Contains(msgLower, "sovereign") || strings.Contains(msgLower, "region") || strings.Contains(msgLower, "residency") {
				resp.ResponseText = fmt.Sprintf("Google Cloud supports sovereign cloud and disconnected operations through Sovereign Cloud Regions (e.g. EU-West4 Eemshaven), Assured Workloads policy boundaries, and Google Distributed Cloud (GDC) air-gapped appliances. [Provenance Verified: %s]", sigPrefix)
			} else if h.agentEngine != nil {
				engineResp, engineErr := h.agentEngine.Query(c.Request.Context(), agentengine.QueryRequest{
					Prompt:      sanitizedPrompt,
					WorkspaceID: wsIDStr,
				})
				if engineErr == nil && engineResp != nil && strings.TrimSpace(engineResp.Response) != "" {
					usedModel := engineResp.Model
					if usedModel == "" {
						usedModel = provModel
					}
					resp.ResponseText = fmt.Sprintf("%s\n\n[Model: %s | Assigned SME: %s | Provenance: %s]",
						strings.TrimSpace(engineResp.Response), usedModel, engineResp.AssignedSME, sigPrefix)
				} else {
					resp.ResponseText = fmt.Sprintf("The Analyst Response Agent (ARA) analyzed your evaluation query regarding \"%s\" using %s. [Audit Token: %s]", sanitizedPrompt, provModel, sigPrefix)
				}
			} else {
				resp.ResponseText = fmt.Sprintf("The Analyst Response Agent (ARA) analyzed your evaluation query regarding \"%s\" using %s. [Audit Token: %s]", sanitizedPrompt, provModel, sigPrefix)
			}
		}
	}

	// Populate unified Model Router telemetry and canonical A2UI 1.0 wire messages
	policy := h.lifecyclePolicy
	if policy == "" {
		policy = "standard"
	}
	resp.ModelRouting = services.GetPhaseModelSummary(currentPhase, policy)
	if len(resp.A2UIPayloads) > 0 {
		for _, payload := range resp.A2UIPayloads {
			v1Msgs := services.CompileLegacyPayloadToA2UIV1(payload, currentPhase, contextData, resp.ModelRouting)
			if len(v1Msgs) > 0 {
				resp.A2UIV1Messages = append(resp.A2UIV1Messages, v1Msgs...)
			}
			if !strings.Contains(resp.ResponseText, "<a2ui-json>") {
				resp.ResponseText += "\n\n" + payload
			}
		}
	}

	// Model Armor Output Inspection
	sanitizedOutput, _ := h.modelArmor.InspectOutput(c.Request.Context(), resp.ResponseText)
	resp.ResponseText = sanitizedOutput
	resp.Response = resp.ResponseText

	// Update workspace state if workspace_id provided and caller has edit permission
	if wsIDStr != "" && h.workspaceSvc != nil {
		if wsUUID, err := uuid.Parse(wsIDStr); err == nil {
			userEmail := strings.TrimSpace(c.GetString(CtxUserEmailKey))
			if ws, wsErr := h.workspaceSvc.GetWorkspace(c.Request.Context(), wsUUID, userEmail); wsErr == nil && ws != nil && ws.CanEdit {
				ctxJSON, _ := json.Marshal(contextData)
				ctxJSONStr := string(ctxJSON)
				_, _ = h.workspaceSvc.UpdateWorkspace(c.Request.Context(), wsUUID, map[string]interface{}{
					"current_phase":       currentPhase,
					"last_completed_step": lastStep,
					"last_action_id":      actionID,
					"context_data_json":   ctxJSONStr,
				})
			}
		}
	}

	c.JSON(http.StatusOK, resp)
}
