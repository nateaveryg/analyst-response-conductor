package api

import (
	"context"
	"fmt"
	"math"
	"net/http"
	"strings"

	"github.com/gin-gonic/gin"
	"github.com/google/uuid"

	"github.com/google/rficonductorv2/backend/internal/db"
	"github.com/google/rficonductorv2/backend/internal/governance"
	"github.com/google/rficonductorv2/backend/internal/rag"
	"github.com/google/rficonductorv2/backend/internal/services"
)

// RfiQuestionResponse is the wire DTO returned by /api/v1/rfi/* endpoints.
type RfiQuestionResponse struct {
	ID                       string  `json:"id"`
	WorkspaceID              string  `json:"workspace_id,omitempty"`
	SectionID                string  `json:"section_id"`
	WorksheetTab             string  `json:"worksheet_tab"`
	QuestionText             string  `json:"question_text"`
	AssignedSME              string  `json:"assigned_sme"`
	SourceRfiTitle           string  `json:"source_rfi_title"`
	SourceQuestionText       string  `json:"source_question_text,omitempty"`
	GroundingConfidenceScore float64 `json:"grounding_confidence_score"`
	DraftResponse            string  `json:"draft_response"`
	OfferedNatively          string  `json:"offered_natively"`
	Status                   string  `json:"status"`
}

type RfiHandler struct {
	repo         *db.Repository
	ragSvc       *rag.RAGService
	workspaceSvc *services.WorkspaceService
	modelArmor   *governance.ModelArmorFilter
}

func NewRfiHandler(
	repo *db.Repository,
	ragSvc *rag.RAGService,
	workspaceSvc *services.WorkspaceService,
	modelArmor *governance.ModelArmorFilter,
) *RfiHandler {
	return &RfiHandler{
		repo:         repo,
		ragSvc:       ragSvc,
		workspaceSvc: workspaceSvc,
		modelArmor:   modelArmor,
	}
}

func (h *RfiHandler) inspectRfiField(ctx context.Context, raw string) (string, error) {
	if h.modelArmor == nil || raw == "" {
		return raw, nil
	}
	return h.modelArmor.InspectPrompt(ctx, raw)
}

func normalizeOfferedNatively(raw string) string {
	trimmed := strings.TrimSpace(raw)
	if trimmed == "" || strings.EqualFold(trimmed, "Yes (Native)") {
		return "Yes (Built-in)"
	}
	return trimmed
}

func sanitizeScore(v *float64) float64 {
	if v == nil || math.IsNaN(*v) || math.IsInf(*v, 0) {
		return 0.0
	}
	return *v
}

func derefString(p *string) string {
	if p == nil {
		return ""
	}
	return *p
}

func rfiQuestionToResponse(q *db.RfiQuestion) RfiQuestionResponse {
	wsID := ""
	if q.WorkspaceID != nil {
		wsID = q.WorkspaceID.String()
	}
	status := strings.TrimSpace(q.ResponseStatus)
	if status == "" {
		status = "Draft"
	}
	return RfiQuestionResponse{
		ID:                       q.ID.String(),
		WorkspaceID:              wsID,
		SectionID:                q.SectionIdentifier,
		WorksheetTab:             derefString(q.WorksheetTab),
		QuestionText:             q.QuestionText,
		AssignedSME:              derefString(q.AssignedSMEID),
		SourceRfiTitle:           derefString(q.SourceRfiTitle),
		SourceQuestionText:       derefString(q.SourceQuestionText),
		GroundingConfidenceScore: sanitizeScore(q.GroundingConfidenceScore),
		DraftResponse:            derefString(q.DraftResponse),
		OfferedNatively:          normalizeOfferedNatively(q.OfferedNatively),
		Status:                   status,
	}
}

// ListQuestions handles GET/HEAD /api/v1/rfi/questions.
func (h *RfiHandler) ListQuestions(c *gin.Context) {
	wsIDStr := strings.TrimSpace(c.Query("workspace_id"))
	var wsUUID *uuid.UUID
	if wsIDStr != "" {
		parsed, err := uuid.Parse(wsIDStr)
		if err != nil {
			c.JSON(http.StatusUnprocessableEntity, gin.H{
				"detail": []gin.H{
					{"loc": []string{"query", "workspace_id"}, "msg": "value is not a valid uuid: " + wsIDStr, "type": "type_error.uuid"},
				},
			})
			return
		}
		wsUUID = &parsed
	}

	items, err := h.repo.ListRfiQuestions(c.Request.Context(), wsUUID)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": err.Error()})
		return
	}

	resp := make([]RfiQuestionResponse, 0, len(items))
	for _, item := range items {
		if item != nil {
			resp = append(resp, rfiQuestionToResponse(item))
		}
	}
	c.JSON(http.StatusOK, resp)
}

// IngestQuestions handles POST /api/v1/rfi/ingest.
func (h *RfiHandler) IngestQuestions(c *gin.Context) {
	userEmail := strings.TrimSpace(c.GetString(CtxUserEmailKey))
	if userEmail == "" {
		c.JSON(http.StatusUnauthorized, gin.H{"detail": "Authentication required"})
		return
	}

	var req struct {
		WorkspaceID  string `json:"workspace_id"`
		SheetContent string `json:"sheet_content"`
		ReportName   string `json:"report_name"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusUnprocessableEntity, gin.H{
			"detail": []gin.H{
				{"loc": []string{"body"}, "msg": err.Error(), "type": "value_error.json"},
			},
		})
		return
	}

	wsIDStr := strings.TrimSpace(req.WorkspaceID)
	explicitWorkspace := wsIDStr != ""

	targetWSUUID := db.DefaultWorkspaceID
	if explicitWorkspace {
		parsed, err := uuid.Parse(wsIDStr)
		if err != nil {
			c.JSON(http.StatusUnprocessableEntity, gin.H{
				"detail": []gin.H{
					{"loc": []string{"body", "workspace_id"}, "msg": "value is not a valid uuid: " + wsIDStr, "type": "type_error.uuid"},
				},
			})
			return
		}
		targetWSUUID = parsed
	}

	if h.workspaceSvc == nil {
		c.JSON(http.StatusForbidden, gin.H{
			"detail": "Enterprise Read-Only Policy: Workspace authorization service unavailable.",
		})
		return
	}

	ctx := c.Request.Context()
	loadedWS, wsErr := h.workspaceSvc.GetWorkspace(ctx, targetWSUUID, userEmail)
	if wsErr != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": wsErr.Error()})
		return
	}
	if loadedWS == nil {
		if explicitWorkspace {
			c.JSON(http.StatusNotFound, gin.H{
				"detail": fmt.Sprintf("Workspace [%s] not found", wsIDStr),
			})
		} else {
			c.JSON(http.StatusForbidden, gin.H{
				"detail": "Enterprise Read-Only Policy: Default workspace permissions could not be verified.",
			})
		}
		return
	}
	if !loadedWS.CanEdit {
		c.JSON(http.StatusForbidden, gin.H{
			"detail": "Enterprise Read-Only Policy: You cannot ingest RFI questions into a read-only workspace.",
		})
		return
	}

	sheetContent := strings.TrimSpace(req.SheetContent)
	reportName := strings.TrimSpace(req.ReportName)
	if reportName == "" && explicitWorkspace {
		reportName = strings.TrimSpace(loadedWS.ReportType)
	}
	if sheetContent == "" && reportName == "" {
		c.JSON(http.StatusUnprocessableEntity, gin.H{
			"detail": []gin.H{
				{"loc": []string{"body", "sheet_content"}, "msg": "sheet_content, report_name, or a workspace with report_type is required", "type": "value_error.missing"},
			},
		})
		return
	}

	if sheetContent != "" {
		sanitized, armorErr := h.inspectRfiField(ctx, sheetContent)
		if armorErr != nil {
			c.JSON(http.StatusBadRequest, gin.H{"detail": armorErr.Error()})
			return
		}
		sheetContent = sanitized
	}
	if reportName != "" {
		sanitized, armorErr := h.inspectRfiField(ctx, reportName)
		if armorErr != nil {
			c.JSON(http.StatusBadRequest, gin.H{"detail": armorErr.Error()})
			return
		}
		reportName = sanitized
	}

	ingestInput := sheetContent
	if ingestInput == "" {
		ingestInput = reportName
	}

	wsIDForStore := ""
	var wsUUID *uuid.UUID
	if explicitWorkspace {
		wsIDForStore = targetWSUUID.String()
		wsCopy := targetWSUUID
		wsUUID = &wsCopy
	}

	// Preserve explicit report_name for report_evaluations.report_type instead of a raw sheet_content prefix.
	progress, err := h.ragSvc.IngestSpreadsheetParallelWithOptions(ctx, ingestInput, wsIDForStore, reportName, true)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": err.Error()})
		return
	}

	questions := make([]RfiQuestionResponse, 0)
	if wsUUID != nil {
		persisted, listErr := h.repo.ListRfiQuestions(ctx, wsUUID)
		if listErr != nil {
			c.JSON(http.StatusInternalServerError, gin.H{"detail": listErr.Error()})
			return
		}
		for _, item := range persisted {
			if item != nil {
				questions = append(questions, rfiQuestionToResponse(item))
			}
		}
	} else {
		for _, tab := range progress.TabResults {
			for _, d := range tab.GroundedDrafts {
				score := d.GroundingConfidenceScore
				if math.IsNaN(score) || math.IsInf(score, 0) {
					score = 0.0
				}
				questions = append(questions, RfiQuestionResponse{
					SectionID:                d.SectionID,
					WorksheetTab:             d.WorksheetTab,
					QuestionText:             d.QuestionText,
					AssignedSME:              d.AssignedSME,
					SourceRfiTitle:           d.SourceRfiTitle,
					SourceQuestionText:       d.SourceQuestionText,
					GroundingConfidenceScore: score,
					DraftResponse:            d.DraftResponse,
					OfferedNatively:          normalizeOfferedNatively(d.OfferedNatively),
					Status:                   "Draft",
				})
			}
		}
	}

	c.JSON(http.StatusOK, gin.H{
		"progress":  progress,
		"questions": questions,
	})
}

// UpdateQuestion handles PUT /api/v1/rfi/questions/:question_id.
func (h *RfiHandler) UpdateQuestion(c *gin.Context) {
	userEmail := strings.TrimSpace(c.GetString(CtxUserEmailKey))
	if userEmail == "" {
		c.JSON(http.StatusUnauthorized, gin.H{"detail": "Authentication required"})
		return
	}

	idStr := strings.TrimSpace(c.Param("question_id"))
	qID, err := uuid.Parse(idStr)
	if err != nil {
		c.JSON(http.StatusUnprocessableEntity, gin.H{
			"detail": []gin.H{
				{"loc": []string{"path", "question_id"}, "msg": "value is not a valid uuid: " + idStr, "type": "type_error.uuid"},
			},
		})
		return
	}

	var req struct {
		AssignedSME     *string `json:"assigned_sme"`
		AssignedSMEID   *string `json:"assigned_sme_id"`
		DraftResponse   *string `json:"draft_response"`
		OfferedNatively *string `json:"offered_natively"`
		Status          *string `json:"status"`
		ResponseStatus  *string `json:"response_status"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusUnprocessableEntity, gin.H{
			"detail": []gin.H{
				{"loc": []string{"body"}, "msg": err.Error(), "type": "value_error.json"},
			},
		})
		return
	}

	ctx := c.Request.Context()
	existing, err := h.repo.GetRfiQuestion(ctx, qID)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": err.Error()})
		return
	}
	if existing == nil {
		c.JSON(http.StatusNotFound, gin.H{
			"detail": fmt.Sprintf("RFI question [%s] not found", idStr),
		})
		return
	}

	// Fail closed: legacy rows without an owning workspace cannot be mutated.
	if existing.WorkspaceID == nil || h.workspaceSvc == nil {
		c.JSON(http.StatusForbidden, gin.H{
			"detail": "Enterprise Read-Only Policy: Questions without an editable workspace cannot be modified.",
		})
		return
	}

	ws, wsErr := h.workspaceSvc.GetWorkspace(ctx, *existing.WorkspaceID, userEmail)
	if wsErr != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": wsErr.Error()})
		return
	}
	if ws == nil || !ws.CanEdit {
		c.JSON(http.StatusForbidden, gin.H{
			"detail": "Enterprise Read-Only Policy: You cannot modify RFI questions in a read-only workspace.",
		})
		return
	}

	updates := make(map[string]interface{})
	if req.DraftResponse != nil {
		sanitized, armorErr := h.inspectRfiField(ctx, *req.DraftResponse)
		if armorErr != nil {
			c.JSON(http.StatusBadRequest, gin.H{"detail": armorErr.Error()})
			return
		}
		updates["draft_response"] = sanitized
	}

	smePtr := req.AssignedSME
	if smePtr == nil {
		smePtr = req.AssignedSMEID
	}
	if smePtr != nil {
		sanitized, armorErr := h.inspectRfiField(ctx, strings.TrimSpace(*smePtr))
		if armorErr != nil {
			c.JSON(http.StatusBadRequest, gin.H{"detail": armorErr.Error()})
			return
		}
		updates["assigned_sme"] = strings.TrimSpace(sanitized)
	}

	if req.OfferedNatively != nil {
		sanitized, armorErr := h.inspectRfiField(ctx, strings.TrimSpace(*req.OfferedNatively))
		if armorErr != nil {
			c.JSON(http.StatusBadRequest, gin.H{"detail": armorErr.Error()})
			return
		}
		updates["offered_natively"] = normalizeOfferedNatively(sanitized)
	}

	statusPtr := req.Status
	if statusPtr == nil {
		statusPtr = req.ResponseStatus
	}
	if statusPtr != nil {
		sanitized, armorErr := h.inspectRfiField(ctx, strings.TrimSpace(*statusPtr))
		if armorErr != nil {
			c.JSON(http.StatusBadRequest, gin.H{"detail": armorErr.Error()})
			return
		}
		updates["status"] = strings.TrimSpace(sanitized)
	}

	updated, err := h.repo.UpdateRfiQuestion(ctx, qID, updates)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": err.Error()})
		return
	}
	c.JSON(http.StatusOK, rfiQuestionToResponse(updated))
}
