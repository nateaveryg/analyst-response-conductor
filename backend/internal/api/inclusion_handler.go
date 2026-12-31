package api

import (
	"net/http"

	"github.com/gin-gonic/gin"

	"github.com/google/rficonductorv2/backend/internal/governance"
	"github.com/google/rficonductorv2/backend/internal/services"
)

type InclusionHandler struct {
	analyzer   *services.InclusionAnalyzer
	modelArmor *governance.ModelArmorFilter
}

func NewInclusionHandler(analyzer *services.InclusionAnalyzer, modelArmor ...*governance.ModelArmorFilter) *InclusionHandler {
	var armor *governance.ModelArmorFilter
	if len(modelArmor) > 0 && modelArmor[0] != nil {
		armor = modelArmor[0]
	} else {
		armor = governance.NewModelArmorFilter()
	}
	return &InclusionHandler{
		analyzer:   analyzer,
		modelArmor: armor,
	}
}

func (h *InclusionHandler) AnalyzeInclusion(c *gin.Context) {
	var req struct {
		RawRfiText string `json:"raw_rfi_text" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusUnprocessableEntity, gin.H{
			"detail": []gin.H{
				{"loc": []string{"body", "raw_rfi_text"}, "msg": "field required", "type": "value_error.missing"},
			},
		})
		return
	}

	sanitizedText := req.RawRfiText
	if h.modelArmor != nil {
		var armorErr error
		sanitizedText, armorErr = h.modelArmor.InspectPrompt(c.Request.Context(), req.RawRfiText)
		if armorErr != nil {
			c.JSON(http.StatusBadRequest, gin.H{"detail": armorErr.Error()})
			return
		}
	}

	matrix := h.analyzer.AnalyzeInclusion(c.Request.Context(), sanitizedText)
	c.JSON(http.StatusOK, matrix)
}
