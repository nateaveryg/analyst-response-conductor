package api

import (
	"net/http"
	"strings"

	"github.com/gin-gonic/gin"
)

type AuthHandler struct{}

func NewAuthHandler() *AuthHandler {
	return &AuthHandler{}
}

// GetMe returns the verified Google Cloud IAP identity for the current caller.
func (h *AuthHandler) GetMe(c *gin.Context) {
	email := strings.TrimSpace(c.GetString(CtxUserEmailKey))
	if email == "" {
		c.JSON(http.StatusUnauthorized, gin.H{"detail": "Authentication required"})
		return
	}
	c.JSON(http.StatusOK, gin.H{
		"email":         email,
		"authenticated": true,
		"provider":      "cloud_iap",
	})
}
