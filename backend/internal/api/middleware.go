package api

import (
	"log/slog"
	"net/http"
	"strings"

	"github.com/gin-gonic/gin"
	"github.com/google/rficonductorv2/backend/internal/config"
)

const (
	CtxUserEmailKey       = "user_email"
	iapJWTHeader          = "x-goog-iap-jwt-assertion"
	forwardedIAPJWTHeader = "X-Conductor-IAP-JWT"
)

// AuthMiddleware enforces cryptographic verification of Google Cloud IAP JWT assertions.
// Accepts x-goog-iap-jwt-assertion directly or the unmodified JWT forwarded by Frontend Nginx
// in X-Conductor-IAP-JWT (because Cloud Run GFE strips reserved x-goog-iap-* headers on
// non-IAP backend services). Unauthenticated or invalid assertions fail closed with HTTP 401.
func AuthMiddleware(_ *config.Config, verifier IAPVerifier) gin.HandlerFunc {
	return func(c *gin.Context) {
		token := strings.TrimSpace(c.GetHeader(iapJWTHeader))
		if token == "" {
			token = strings.TrimSpace(c.GetHeader(forwardedIAPJWTHeader))
		}
		if token == "" {
			c.AbortWithStatusJSON(http.StatusUnauthorized, gin.H{
				"detail": "Missing verified Cloud IAP JWT assertion",
			})
			return
		}
		if verifier == nil {
			c.AbortWithStatusJSON(http.StatusUnauthorized, gin.H{
				"detail": "IAP verifier is not configured",
			})
			return
		}

		claims, err := verifier.Verify(c.Request.Context(), token)
		if err != nil || claims == nil || strings.TrimSpace(claims.Email) == "" {
			slog.Warn("Rejected Cloud IAP JWT assertion",
				"path", c.Request.URL.Path,
				"method", c.Request.Method,
				"reason", err,
			)
			c.AbortWithStatusJSON(http.StatusUnauthorized, gin.H{
				"detail": "Invalid Cloud IAP JWT assertion",
			})
			return
		}

		c.Set(CtxUserEmailKey, strings.TrimSpace(claims.Email))
		c.Next()
	}
}

func RequireOIDCToken() gin.HandlerFunc {
	return func(c *gin.Context) {
		authHeader := c.GetHeader("Authorization")
		if authHeader == "" || !strings.HasPrefix(authHeader, "Bearer ") {
			c.Header("WWW-Authenticate", "Bearer")
			c.AbortWithStatusJSON(http.StatusUnauthorized, gin.H{
				"detail": "Missing or invalid Authorization Bearer OIDC token header",
			})
			return
		}

		token := strings.TrimSpace(strings.TrimPrefix(authHeader, "Bearer "))
		if token == "" {
			c.AbortWithStatusJSON(http.StatusUnauthorized, gin.H{
				"detail": "Empty OIDC token",
			})
			return
		}

		c.Next()
	}
}

// SecurityHeadersMiddleware applies baseline HTTP security headers and strict
// allowlist-based CORS enforcement. When configured with zero valid origins it
// fails closed and never emits a wildcard origin.
func SecurityHeadersMiddleware(allowedOrigins ...string) gin.HandlerFunc {
	allowlist := make(map[string]struct{}, len(allowedOrigins))
	for _, raw := range allowedOrigins {
		if norm, ok := config.NormalizeOrigin(raw); ok {
			allowlist[norm] = struct{}{}
		}
	}

	return func(c *gin.Context) {
		c.Header("X-Content-Type-Options", "nosniff")
		c.Header("X-Frame-Options", "DENY")
		c.Header("X-XSS-Protection", "1; mode=block")
		c.Header("Vary", "Origin")

		rawOrigin := strings.TrimSpace(c.GetHeader("Origin"))
		if rawOrigin != "" {
			normOrigin, valid := config.NormalizeOrigin(rawOrigin)
			if valid {
				if _, allowed := allowlist[normOrigin]; allowed {
					c.Header("Access-Control-Allow-Origin", normOrigin)
					c.Header("Access-Control-Allow-Credentials", "true")
					c.Header("Access-Control-Allow-Methods", "GET, HEAD, POST, PUT, DELETE, OPTIONS")
					c.Header("Access-Control-Allow-Headers", "Content-Type, Accept, Authorization, X-Cloud-Trace-Context, x-goog-iap-jwt-assertion, X-Conductor-IAP-JWT")

					if c.Request.Method == http.MethodOptions {
						c.AbortWithStatus(http.StatusNoContent)
						return
					}
					c.Next()
					return
				}
			}

			if c.Request.Method == http.MethodOptions {
				c.AbortWithStatusJSON(http.StatusForbidden, gin.H{
					"detail": "CORS origin not allowed",
				})
				return
			}
			c.Next()
			return
		}

		if c.Request.Method == http.MethodOptions {
			c.AbortWithStatus(http.StatusNoContent)
			return
		}

		c.Next()
	}
}
