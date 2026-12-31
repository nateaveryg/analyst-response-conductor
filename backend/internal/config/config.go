package config

import (
	"net"
	"net/url"
	"os"
	"strconv"
	"strings"
)

const DefaultIAPJWKSURL = "https://www.gstatic.com/iap/verify/public_key-jwk"

// DefaultAllowedCORSOrigins returns a fresh copy of the deployed conductor-v3 frontend origins.
func DefaultAllowedCORSOrigins() []string {
	return []string{
		"https://conductor-v3-frontend-dev-4izasuhqpq-uc.a.run.app",
		"https://conductor-v3-frontend-dev-105792947502.us-central1.run.app",
		"https://conductor-v3-frontend-staging-4izasuhqpq-uc.a.run.app",
		"https://conductor-v3-frontend-staging-105792947502.us-central1.run.app",
		"https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app",
		"https://conductor-v3-frontend-prod-105792947502.us-central1.run.app",
	}
}

// NormalizeOrigin validates and normalizes an HTTP(S) origin (trimming whitespace,
// stripping trailing slashes, and lowercasing scheme and host). Wildcards, paths,
// queries, fragments, userinfo, and invalid origins are rejected.
func NormalizeOrigin(raw string) (string, bool) {
	s := strings.TrimSpace(raw)
	if s == "" || s == "*" || strings.EqualFold(s, "null") {
		return "", false
	}
	s = strings.TrimRight(s, "/")
	if s == "" || strings.ContainsAny(s, " \t\r\n") {
		return "", false
	}
	u, err := url.Parse(s)
	if err != nil {
		return "", false
	}
	scheme := strings.ToLower(u.Scheme)
	if scheme != "http" && scheme != "https" {
		return "", false
	}
	if u.Opaque != "" || u.User != nil || u.Host == "" || u.Hostname() == "" {
		return "", false
	}
	if u.Path != "" || u.RawPath != "" || u.RawQuery != "" || u.ForceQuery || u.Fragment != "" {
		return "", false
	}
	if strings.Contains(u.Host, "*") || strings.HasSuffix(u.Host, ":") {
		return "", false
	}
	if port := u.Port(); port != "" {
		p, err := strconv.Atoi(port)
		if err != nil || p < 1 || p > 65535 {
			return "", false
		}
	}
	return scheme + "://" + strings.ToLower(u.Host), true
}

func parseCommaSeparated(raw string) []string {
	parts := strings.Split(raw, ",")
	seen := make(map[string]struct{}, len(parts))
	out := make([]string, 0, len(parts))
	for _, part := range parts {
		trimmed := strings.TrimSpace(part)
		if trimmed == "" {
			continue
		}
		if _, exists := seen[trimmed]; exists {
			continue
		}
		seen[trimmed] = struct{}{}
		out = append(out, trimmed)
	}
	return out
}

func parseAllowedCORSOrigins(raw string) []string {
	parts := strings.Split(raw, ",")
	seen := make(map[string]struct{}, len(parts))
	out := make([]string, 0, len(parts))
	for _, part := range parts {
		norm, ok := NormalizeOrigin(part)
		if !ok {
			continue
		}
		if _, exists := seen[norm]; exists {
			continue
		}
		seen[norm] = struct{}{}
		out = append(out, norm)
	}
	return out
}

type Config struct {
	Port                   string
	DatabaseURL            string
	RedisAddr              string
	RedisPassword          string
	RedisKeyPrefix         string
	VertexAIProject        string
	VertexAILocation       string
	VertexAIModel          string
	ModelLifecyclePolicy   string
	GenAIMockMode          *bool
	UnifiedBackendURL      string
	AgentEngineEndpointURL string
	SecuritySecretKey      string
	DefaultEnterpriseEmail string
	IAPAudiences           []string
	IAPJWKSURL             string
	AllowedCORSOrigins     []string
	Environment            string
	PoolMaxConns           int32
	AgentRuntime           string
	AgentName              string
	AgentDisplayName       string
	AgentDescription       string
	AgentFunctionalType    string
	AgentIdentityType      string
	Version                string
	VerificationMarker     string
}

// ParseGenAIMockMode parses GENAI_MOCK_MODE into an explicit boolean override.
// True values ("1", "true", "yes") return &true, false values ("0", "false", "no")
// return &false, and unset or unrecognized values return nil.
func ParseGenAIMockMode(raw string) *bool {
	switch strings.ToLower(strings.TrimSpace(raw)) {
	case "1", "true", "yes":
		v := true
		return &v
	case "0", "false", "no":
		v := false
		return &v
	default:
		return nil
	}
}

func LoadConfig() *Config {
	port := strings.TrimSpace(os.Getenv("PORT"))
	if port == "" {
		port = "8080"
	}
	dbURL := strings.TrimSpace(os.Getenv("DATABASE_URL"))
	redisAddr := strings.TrimSpace(os.Getenv("REDIS_ADDR"))
	if redisAddr == "" {
		redisHost := strings.TrimSpace(os.Getenv("REDIS_HOST"))
		if redisHost != "" {
			redisPort := strings.TrimSpace(os.Getenv("REDIS_PORT"))
			if redisPort == "" {
				redisPort = "6379"
			}
			redisAddr = net.JoinHostPort(redisHost, redisPort)
		}
	}
	redisPassword := strings.TrimSpace(os.Getenv("REDIS_PASSWORD"))
	redisKeyPrefix := strings.TrimSpace(os.Getenv("REDIS_KEY_PREFIX"))
	proj := strings.TrimSpace(os.Getenv("VERTEX_AI_PROJECT"))
	loc := strings.TrimSpace(os.Getenv("VERTEX_AI_LOCATION"))
	if loc == "" {
		loc = "us-central1"
	}
	model := strings.TrimSpace(os.Getenv("VERTEX_AI_MODEL"))
	if model == "" {
		model = "gemini-4-hydrogen"
	}
	lifecyclePolicy := strings.TrimSpace(os.Getenv("MODEL_LIFECYCLE_POLICY"))
	if lifecyclePolicy == "" {
		lifecyclePolicy = "standard"
	}
	genAIMockMode := ParseGenAIMockMode(os.Getenv("GENAI_MOCK_MODE"))
	unifiedBackendURL := strings.TrimSpace(os.Getenv("UNIFIED_BACKEND_URL"))
	agentEngineEndpointURL := strings.TrimSpace(os.Getenv("AGENT_ENGINE_ENDPOINT_URL"))
	secKey := os.Getenv("SECURITY_SECRET_KEY")
	if secKey == "" {
		secKey = "dev-secret-key-conductor-ara-2026"
	}
	defaultEmail := strings.TrimSpace(os.Getenv("DEFAULT_ENTERPRISE_USER_EMAIL"))
	env := strings.TrimSpace(os.Getenv("ENVIRONMENT"))
	if env == "" {
		env = "production"
	}
	iapAudiences := parseCommaSeparated(os.Getenv("IAP_AUDIENCE"))
	iapJWKSURL := DefaultIAPJWKSURL
	if strings.EqualFold(env, "test") {
		if override := strings.TrimSpace(os.Getenv("IAP_JWKS_URL")); override != "" {
			iapJWKSURL = override
		}
	}
	var allowedCORSOrigins []string
	if rawCORS, isSet := os.LookupEnv("CORS_ALLOWED_ORIGINS"); isSet {
		allowedCORSOrigins = parseAllowedCORSOrigins(rawCORS)
	} else {
		allowedCORSOrigins = DefaultAllowedCORSOrigins()
	}
	maxConnsStr := os.Getenv("POOL_MAX_CONNS")
	maxConns := int32(10)
	if mc, err := strconv.Atoi(maxConnsStr); err == nil && mc > 0 {
		maxConns = int32(mc)
	}
	runtime := os.Getenv("AGENT_RUNTIME")
	if runtime == "" {
		runtime = "cloud-run"
	}
	version := os.Getenv("SERVICE_VERSION")
	if version == "" {
		version = "3.3.2"
	}
	verificationMarker := os.Getenv("VERIFICATION_MARKER")
	if verificationMarker == "" {
		verificationMarker = "v3.3.2-verified"
	}

	return &Config{
		Port:                   port,
		DatabaseURL:            dbURL,
		RedisAddr:              redisAddr,
		RedisPassword:          redisPassword,
		RedisKeyPrefix:         redisKeyPrefix,
		VertexAIProject:        proj,
		VertexAILocation:       loc,
		VertexAIModel:          model,
		ModelLifecyclePolicy:   lifecyclePolicy,
		GenAIMockMode:          genAIMockMode,
		UnifiedBackendURL:      unifiedBackendURL,
		AgentEngineEndpointURL: agentEngineEndpointURL,
		SecuritySecretKey:      secKey,
		DefaultEnterpriseEmail: defaultEmail,
		IAPAudiences:           iapAudiences,
		IAPJWKSURL:             iapJWKSURL,
		AllowedCORSOrigins:     allowedCORSOrigins,
		Environment:            env,
		PoolMaxConns:           maxConns,
		AgentRuntime:           runtime,
		AgentName:              "analyst_response_agent",
		AgentDisplayName:       "Analyst Response Agent (ARA)",
		AgentDescription:       "Universal AI orchestration platform for industry analyst evaluations (Gartner MQ/CC, Forrester Wave, IDC MarketScape).",
		AgentFunctionalType:    "ANALYST_RELATIONS_ORCHESTRATOR",
		AgentIdentityType:      "SERVICE_AGENT",
		Version:                version,
		VerificationMarker:     verificationMarker,
	}
}
