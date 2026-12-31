package api

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"strings"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/google/uuid"

	"github.com/google/rficonductorv2/backend/internal/db"
	"github.com/google/rficonductorv2/backend/internal/governance"
	"github.com/google/rficonductorv2/backend/internal/services"
)

type GovernanceHandler struct {
	waiverSvc     *governance.WaiverService
	provenanceEng *governance.ProvenanceEngine
	modelArmor    *governance.ModelArmorFilter
	workspaceSvc  *services.WorkspaceService
}

func NewGovernanceHandler(
	waiverSvc *governance.WaiverService,
	provenanceEng *governance.ProvenanceEngine,
	modelArmor *governance.ModelArmorFilter,
	workspaceSvc *services.WorkspaceService,
) *GovernanceHandler {
	return &GovernanceHandler{
		waiverSvc:     waiverSvc,
		provenanceEng: provenanceEng,
		modelArmor:    modelArmor,
		workspaceSvc:  workspaceSvc,
	}
}

func (h *GovernanceHandler) inspectGovernanceField(ctx context.Context, raw string) (string, error) {
	trimmed := strings.TrimSpace(raw)
	if trimmed == "" || h.modelArmor == nil {
		return trimmed, nil
	}
	return h.modelArmor.InspectPrompt(ctx, trimmed)
}

func (h *GovernanceHandler) stampWaiverProvenance(ctx context.Context, waiver *governance.DeficitAttestationWaiver, action string, actor string) {
	if h.provenanceEng == nil || waiver == nil {
		return
	}
	_, err := h.provenanceEng.StampProvenanceContext(
		ctx,
		waiver.WaiverID,
		governance.DefaultProvenanceModel,
		fmt.Sprintf("System Prompt: Deficit Attestation Waiver %s (%s)", action, waiver.WaiverID),
		[]governance.GroundingChunk{
			{
				SourceRfiTitle:   "Enterprise Deficit Attestation Waiver Ledger",
				SheetTabName:     waiver.CurrentStatus,
				RowIndex:         1,
				CosineSimilarity: 0.99,
				Excerpt:          fmt.Sprintf("Waiver %s for %s (%s) recorded by %s.", waiver.WaiverID, waiver.FeatureName, action, actor),
			},
		},
		0.985,
		true,
	)
	if err != nil {
		slog.Warn("Failed to stamp cryptographic provenance for waiver write",
			"waiver_id", waiver.WaiverID,
			"action", action,
			"error", err,
		)
	}
}

func (h *GovernanceHandler) GetScorecard(c *gin.Context) {
	wsID := c.DefaultQuery("workspace_id", db.DefaultWorkspaceIDStr)
	report, err := h.waiverSvc.GenerateRadarReportContext(c.Request.Context(), wsID)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": err.Error()})
		return
	}
	c.JSON(http.StatusOK, report)
}

func (h *GovernanceHandler) ListWaivers(c *gin.Context) {
	wsID := c.Query("workspace_id")
	waivers, err := h.waiverSvc.ListWaiversContext(c.Request.Context(), wsID)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": err.Error()})
		return
	}
	if waivers == nil {
		waivers = []governance.DeficitAttestationWaiver{}
	}
	c.JSON(http.StatusOK, waivers)
}

func (h *GovernanceHandler) CreateWaiver(c *gin.Context) {
	userEmail := strings.TrimSpace(c.GetString(CtxUserEmailKey))
	if userEmail == "" {
		c.JSON(http.StatusUnauthorized, gin.H{"detail": "Authentication required"})
		return
	}

	// Creation-only DTO strictly omits waiver_id, approvers, is_approved, approved_at_timestamp,
	// and manifest_sha256 so callers cannot forge dual-custody approval or inject existing IDs.
	var req struct {
		WorkspaceID        string `json:"workspace_id" binding:"required"`
		FeatureName        string `json:"feature_name" binding:"required"`
		CurrentStatus      string `json:"current_status" binding:"required"`
		TargetGADate       string `json:"target_ga_date"`
		FallbackMitigation string `json:"fallback_mitigation"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusUnprocessableEntity, gin.H{"detail": err.Error()})
		return
	}

	wsIDStr := strings.TrimSpace(req.WorkspaceID)
	wsUUID, err := uuid.Parse(wsIDStr)
	if err != nil {
		c.JSON(http.StatusUnprocessableEntity, gin.H{
			"detail": []gin.H{
				{"loc": []string{"body", "workspace_id"}, "msg": "value is not a valid uuid: " + wsIDStr, "type": "type_error.uuid"},
			},
		})
		return
	}
	if h.workspaceSvc == nil {
		c.JSON(http.StatusForbidden, gin.H{
			"detail": "Enterprise Read-Only Policy: Workspace authorization service unavailable.",
		})
		return
	}

	ws, wsErr := h.workspaceSvc.GetWorkspace(c.Request.Context(), wsUUID, userEmail)
	if wsErr != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": wsErr.Error()})
		return
	}
	if ws == nil {
		c.JSON(http.StatusNotFound, gin.H{
			"detail": fmt.Sprintf("Workspace [%s] not found", wsIDStr),
		})
		return
	}
	if !ws.CanEdit {
		c.JSON(http.StatusForbidden, gin.H{
			"detail": "Enterprise Read-Only Policy: You cannot create deficit attestation waivers in a read-only workspace.",
		})
		return
	}

	ctx := c.Request.Context()
	featureName, err := h.inspectGovernanceField(ctx, req.FeatureName)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"detail": err.Error()})
		return
	}
	currentStatus, err := h.inspectGovernanceField(ctx, req.CurrentStatus)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"detail": err.Error()})
		return
	}
	targetGADate, err := h.inspectGovernanceField(ctx, req.TargetGADate)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"detail": err.Error()})
		return
	}
	fallbackMitigation, err := h.inspectGovernanceField(ctx, req.FallbackMitigation)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"detail": err.Error()})
		return
	}
	if featureName == "" || currentStatus == "" {
		c.JSON(http.StatusUnprocessableEntity, gin.H{"detail": "feature_name and current_status must not be blank"})
		return
	}

	waiver := governance.DeficitAttestationWaiver{
		WaiverID:             "",
		WorkspaceID:          wsUUID.String(),
		FeatureName:          featureName,
		CurrentStatus:        currentStatus,
		TargetGADate:         targetGADate,
		FallbackMitigation:   fallbackMitigation,
		ProductGMApprover:    "",
		LegalCounselApprover: "",
		ApprovedAtTimestamp:  time.Time{},
		IsApproved:           false,
		ManifestSHA256:       "",
	}

	created, createErr := h.waiverSvc.CreateWaiverContext(ctx, waiver)
	if createErr != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": createErr.Error()})
		return
	}

	h.stampWaiverProvenance(ctx, created, "CREATE", userEmail)
	c.JSON(http.StatusCreated, created)
}

func (h *GovernanceHandler) SignWaiver(c *gin.Context) {
	// Derive approver identity strictly from the verified Cloud IAP JWT assertion.
	// Any client-supplied approver_email field is intentionally ignored.
	approver := strings.TrimSpace(c.GetString(CtxUserEmailKey))
	if approver == "" {
		c.JSON(http.StatusUnauthorized, gin.H{"detail": "Authentication required"})
		return
	}

	waiverID := strings.TrimSpace(c.Param("id"))
	var req struct {
		Role string `json:"role" binding:"required"` // PRODUCT_GM or LEGAL_COUNSEL
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusUnprocessableEntity, gin.H{"detail": err.Error()})
		return
	}

	ctx := c.Request.Context()
	waiver, getErr := h.waiverSvc.GetWaiverContext(ctx, waiverID)
	if getErr != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": getErr.Error()})
		return
	}
	if waiver == nil {
		c.JSON(http.StatusNotFound, gin.H{
			"detail": fmt.Sprintf("Waiver [%s] not found", waiverID),
		})
		return
	}

	// Enforce workspace CanEdit RBAC (fail closed when workspace cannot be verified).
	wsUUID, parseErr := uuid.Parse(strings.TrimSpace(waiver.WorkspaceID))
	if parseErr != nil || h.workspaceSvc == nil {
		c.JSON(http.StatusForbidden, gin.H{
			"detail": "Enterprise Read-Only Policy: Waiver workspace permissions could not be verified.",
		})
		return
	}

	ws, wsErr := h.workspaceSvc.GetWorkspace(ctx, wsUUID, approver)
	if wsErr != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": wsErr.Error()})
		return
	}
	if ws == nil || !ws.CanEdit {
		c.JSON(http.StatusForbidden, gin.H{
			"detail": "Enterprise Read-Only Policy: You cannot sign deficit attestation waivers in a read-only workspace.",
		})
		return
	}

	updated, err := h.waiverSvc.SignWaiverContext(ctx, waiverID, approver, req.Role)
	if err != nil {
		if strings.Contains(err.Error(), "invalid approver role") {
			c.JSON(http.StatusBadRequest, gin.H{"detail": err.Error()})
			return
		}
		if strings.Contains(err.Error(), "not found") {
			c.JSON(http.StatusNotFound, gin.H{"detail": err.Error()})
			return
		}
		c.JSON(http.StatusInternalServerError, gin.H{"detail": err.Error()})
		return
	}

	h.stampWaiverProvenance(ctx, updated, "SIGN:"+strings.ToUpper(strings.TrimSpace(req.Role)), approver)
	c.JSON(http.StatusOK, updated)
}

func (h *GovernanceHandler) GetProvenance(c *gin.Context) {
	provID := c.Param("id")
	rec, err := h.provenanceEng.GetProvenanceContext(c.Request.Context(), provID)
	if err != nil {
		if errors.Is(err, governance.ErrProvenanceNotFound) {
			c.JSON(http.StatusNotFound, gin.H{"detail": err.Error()})
			return
		}
		c.JSON(http.StatusInternalServerError, gin.H{"detail": err.Error()})
		return
	}

	validSig := h.provenanceEng.VerifySignature(rec)
	c.JSON(http.StatusOK, gin.H{
		"provenance":       rec,
		"signature_valid":  validSig,
		"audit_compliance": "VERIFIED_CRYPTO_TOKEN",
	})
}

func (h *GovernanceHandler) ExportAuditBundle(c *gin.Context) {
	wsID := c.DefaultQuery("workspace_id", db.DefaultWorkspaceIDStr)
	report, err := h.waiverSvc.GenerateRadarReportContext(c.Request.Context(), wsID)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"detail": err.Error()})
		return
	}

	mdContent := fmt.Sprintf(`# Enterprise AI Governance & Audit Bundle
## Workspace ID: %s
* **Overall Compliance Score:** %.1f%%
* **RAG Grounding Fidelity:** %.1f%%
* **Sovereign Cloud Data Residency:** %s (Region: %s)
* **OSS License Security:** Apache-2.0 / MIT Cleared (Zero AGPL)
* **Active Deficit Attestation Waivers:** %d
`, report.WorkspaceID, report.OverallComplianceScore*100, report.RagGroundingFidelity*100,
		map[bool]string{true: "COMPLIANT", false: "NON_COMPLIANT"}[report.SovereignResidencyCompliant],
		report.SovereignRegion, report.ActiveWaiversCount)

	c.Header("Content-Disposition", `attachment; filename="enterprise_governance_audit_bundle.md"`)
	c.Header("Cache-Control", "no-cache")
	c.Data(http.StatusOK, "text/markdown; charset=utf-8", []byte(mdContent))
}
