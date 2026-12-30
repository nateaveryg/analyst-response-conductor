package config

import (
	"os"
	"reflect"
	"testing"
)

func unsetEnvForTest(t *testing.T, key string) {
	t.Helper()
	orig, existed := os.LookupEnv(key)
	_ = os.Unsetenv(key)
	t.Cleanup(func() {
		if existed {
			_ = os.Setenv(key, orig)
		} else {
			_ = os.Unsetenv(key)
		}
	})
}

func TestLoadConfig_Defaults(t *testing.T) {
	unsetEnvForTest(t, "SERVICE_VERSION")
	unsetEnvForTest(t, "VERIFICATION_MARKER")
	unsetEnvForTest(t, "PORT")
	unsetEnvForTest(t, "ENVIRONMENT")
	unsetEnvForTest(t, "DEFAULT_ENTERPRISE_USER_EMAIL")
	unsetEnvForTest(t, "IAP_AUDIENCE")
	unsetEnvForTest(t, "IAP_JWKS_URL")
	unsetEnvForTest(t, "CORS_ALLOWED_ORIGINS")

	cfg := LoadConfig()
	if cfg.Version != "3.3.2" {
		t.Errorf("expected default Version '3.3.2', got %q", cfg.Version)
	}
	if cfg.VerificationMarker != "v3.3.2-verified" {
		t.Errorf("expected default VerificationMarker 'v3.3.2-verified', got %q", cfg.VerificationMarker)
	}
	if cfg.Port != "8080" {
		t.Errorf("expected default Port '8080', got %q", cfg.Port)
	}
	if cfg.Environment != "production" {
		t.Errorf("expected default Environment 'production', got %q", cfg.Environment)
	}
	if cfg.AgentRuntime != "cloud-run" {
		t.Errorf("expected default AgentRuntime 'cloud-run', got %q", cfg.AgentRuntime)
	}
	if cfg.DefaultEnterpriseEmail != "" {
		t.Errorf("expected empty DefaultEnterpriseEmail when unset, got %q", cfg.DefaultEnterpriseEmail)
	}
	if len(cfg.IAPAudiences) != 0 {
		t.Errorf("expected empty IAPAudiences when unset, got %v", cfg.IAPAudiences)
	}
	if cfg.IAPJWKSURL != DefaultIAPJWKSURL {
		t.Errorf("expected default IAPJWKSURL %q, got %q", DefaultIAPJWKSURL, cfg.IAPJWKSURL)
	}
	expectedOrigins := []string{
		"https://conductor-v3-frontend-dev-4izasuhqpq-uc.a.run.app",
		"https://conductor-v3-frontend-dev-105792947502.us-central1.run.app",
		"https://conductor-v3-frontend-staging-4izasuhqpq-uc.a.run.app",
		"https://conductor-v3-frontend-staging-105792947502.us-central1.run.app",
		"https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app",
		"https://conductor-v3-frontend-prod-105792947502.us-central1.run.app",
	}
	if !reflect.DeepEqual(cfg.AllowedCORSOrigins, expectedOrigins) {
		t.Errorf("expected default AllowedCORSOrigins %v, got %v", expectedOrigins, cfg.AllowedCORSOrigins)
	}
}

func TestLoadConfig_EnvironmentOverrides(t *testing.T) {
	t.Setenv("SERVICE_VERSION", "3.3.1-custom-rc1")
	t.Setenv("VERIFICATION_MARKER", "custom-verification-marker-42")
	t.Setenv("PORT", "9090")
	t.Setenv("ENVIRONMENT", "staging")
	t.Setenv("AGENT_RUNTIME", "go-cloud-run")
	t.Setenv("POOL_MAX_CONNS", "25")

	cfg := LoadConfig()
	if cfg.Version != "3.3.1-custom-rc1" {
		t.Errorf("expected overridden Version '3.3.1-custom-rc1', got %q", cfg.Version)
	}
	if cfg.VerificationMarker != "custom-verification-marker-42" {
		t.Errorf("expected overridden VerificationMarker 'custom-verification-marker-42', got %q", cfg.VerificationMarker)
	}
	if cfg.Port != "9090" {
		t.Errorf("expected overridden Port '9090', got %q", cfg.Port)
	}
	if cfg.Environment != "staging" {
		t.Errorf("expected overridden Environment 'staging', got %q", cfg.Environment)
	}
	if cfg.AgentRuntime != "go-cloud-run" {
		t.Errorf("expected overridden AgentRuntime 'go-cloud-run', got %q", cfg.AgentRuntime)
	}
	if cfg.PoolMaxConns != 25 {
		t.Errorf("expected overridden PoolMaxConns 25, got %d", cfg.PoolMaxConns)
	}
}

func TestLoadConfig_EmptyEnvFallback(t *testing.T) {
	t.Setenv("SERVICE_VERSION", "")
	t.Setenv("VERIFICATION_MARKER", "")
	unsetEnvForTest(t, "AGENT_ENGINE_ENDPOINT_URL")

	cfg := LoadConfig()
	if cfg.Version != "3.3.2" {
		t.Errorf("expected empty string fallback to '3.3.2', got %q", cfg.Version)
	}
	if cfg.VerificationMarker != "v3.3.2-verified" {
		t.Errorf("expected empty string fallback to 'v3.3.2-verified', got %q", cfg.VerificationMarker)
	}
	if cfg.AgentEngineEndpointURL != "" {
		t.Errorf("expected empty AgentEngineEndpointURL when unset, got %q", cfg.AgentEngineEndpointURL)
	}
}

func TestLoadConfig_AgentEngineEndpointURL(t *testing.T) {
	expectedURL := "https://conductor-gateway-105792947502.us-central1.rep.cloud.google.com"
	t.Setenv("AGENT_ENGINE_ENDPOINT_URL", "  "+expectedURL+"  ")

	cfg := LoadConfig()
	if cfg.AgentEngineEndpointURL != expectedURL {
		t.Errorf("expected AgentEngineEndpointURL %q, got %q", expectedURL, cfg.AgentEngineEndpointURL)
	}
}

func TestLoadConfig_IAPSettings(t *testing.T) {
	t.Run("IAPAudiences parses comma-separated values and discards blanks", func(t *testing.T) {
		t.Setenv("IAP_AUDIENCE", " /projects/105792947502/locations/us-central1/services/conductor-v3-frontend-dev , , /projects/105792947502/locations/us-central1/services/conductor-v3-frontend-prod ")
		cfg := LoadConfig()
		expected := []string{
			"/projects/105792947502/locations/us-central1/services/conductor-v3-frontend-dev",
			"/projects/105792947502/locations/us-central1/services/conductor-v3-frontend-prod",
		}
		if !reflect.DeepEqual(cfg.IAPAudiences, expected) {
			t.Errorf("expected IAPAudiences %v, got %v", expected, cfg.IAPAudiences)
		}
	})

	t.Run("IAP_JWKS_URL override is ignored in non-test environments", func(t *testing.T) {
		for _, env := range []string{"production", "staging", "development"} {
			t.Setenv("ENVIRONMENT", env)
			t.Setenv("IAP_JWKS_URL", "https://evil.example.com/jwks.json")
			cfg := LoadConfig()
			if cfg.IAPJWKSURL != DefaultIAPJWKSURL {
				t.Errorf("env=%q: expected pinned IAPJWKSURL %q, got %q", env, DefaultIAPJWKSURL, cfg.IAPJWKSURL)
			}
		}
	})

	t.Run("IAP_JWKS_URL override is honored only when ENVIRONMENT is test (case-insensitive)", func(t *testing.T) {
		for _, env := range []string{"test", "TEST", "Test"} {
			t.Setenv("ENVIRONMENT", env)
			t.Setenv("IAP_JWKS_URL", "  http://127.0.0.1:18080/jwks  ")
			cfg := LoadConfig()
			if cfg.IAPJWKSURL != "http://127.0.0.1:18080/jwks" {
				t.Errorf("env=%q: expected overridden IAPJWKSURL, got %q", env, cfg.IAPJWKSURL)
			}
		}
	})
}

func TestLoadConfig_CORSAllowedOrigins(t *testing.T) {
	t.Run("Explicit valid origins are normalized and deduplicated", func(t *testing.T) {
		t.Setenv("CORS_ALLOWED_ORIGINS", " HTTPS://Example.COM/ , http://localhost:3000///, https://example.com, *, https://bad.com/path, not-a-url ")
		cfg := LoadConfig()
		expected := []string{
			"https://example.com",
			"http://localhost:3000",
		}
		if !reflect.DeepEqual(cfg.AllowedCORSOrigins, expected) {
			t.Errorf("expected normalized origins %v, got %v", expected, cfg.AllowedCORSOrigins)
		}
	})

	t.Run("Explicit empty or wildcard CORS_ALLOWED_ORIGINS fails closed without falling back to defaults", func(t *testing.T) {
		for _, val := range []string{"", "   ", "*", "*, null, https://*.a.run.app, javascript:alert(1)"} {
			t.Setenv("CORS_ALLOWED_ORIGINS", val)
			cfg := LoadConfig()
			if len(cfg.AllowedCORSOrigins) != 0 {
				t.Errorf("CORS_ALLOWED_ORIGINS=%q: expected fail-closed empty slice, got %v", val, cfg.AllowedCORSOrigins)
			}
		}
	})
}
