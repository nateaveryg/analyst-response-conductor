package api

import (
	"bytes"
	"context"
	"crypto"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/hmac"
	"crypto/rand"
	"crypto/rsa"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"math/big"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/google/uuid"
	"github.com/google/rficonductorv2/backend/internal/config"
	"github.com/google/rficonductorv2/backend/internal/db"
	"github.com/google/rficonductorv2/backend/internal/observability"
	"github.com/google/rficonductorv2/backend/internal/services"
)

const testMWAudience = "/projects/105792947502/locations/us-central1/services/conductor-v3-frontend-prod"

type mwKeyBundle struct {
	ecKey          *ecdsa.PrivateKey
	ecKid          string
	rsaKey         *rsa.PrivateKey
	rsaKid         string
	untrustedECKey *ecdsa.PrivateKey
}

func newMWKeyBundle(t *testing.T) *mwKeyBundle {
	t.Helper()
	ecKey, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatalf("failed to generate P-256 key: %v", err)
	}
	rsaKey, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		t.Fatalf("failed to generate RSA-2048 key: %v", err)
	}
	untrustedECKey, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatalf("failed to generate untrusted P-256 key: %v", err)
	}
	return &mwKeyBundle{
		ecKey:          ecKey,
		ecKid:          "mw-es256-key-1",
		rsaKey:         rsaKey,
		rsaKid:         "mw-rs256-key-1",
		untrustedECKey: untrustedECKey,
	}
}

func mwECPublicJWK(pub *ecdsa.PublicKey, kid, alg string) map[string]string {
	xBytes := make([]byte, 32)
	yBytes := make([]byte, 32)
	pub.X.FillBytes(xBytes)
	pub.Y.FillBytes(yBytes)
	jwk := map[string]string{
		"kty": "EC",
		"crv": "P-256",
		"use": "sig",
		"kid": kid,
		"x":   base64.RawURLEncoding.EncodeToString(xBytes),
		"y":   base64.RawURLEncoding.EncodeToString(yBytes),
	}
	if alg != "" {
		jwk["alg"] = alg
	}
	return jwk
}

func mwRSAPublicJWK(pub *rsa.PublicKey, kid, alg string) map[string]string {
	eBytes := big.NewInt(int64(pub.E)).Bytes()
	jwk := map[string]string{
		"kty": "RSA",
		"use": "sig",
		"kid": kid,
		"n":   base64.RawURLEncoding.EncodeToString(pub.N.Bytes()),
		"e":   base64.RawURLEncoding.EncodeToString(eBytes),
	}
	if alg != "" {
		jwk["alg"] = alg
	}
	return jwk
}

func mwSignES256(t *testing.T, key *ecdsa.PrivateKey, header map[string]interface{}, payload map[string]interface{}) string {
	t.Helper()
	hBytes, err := json.Marshal(header)
	if err != nil {
		t.Fatalf("marshal header: %v", err)
	}
	pBytes, err := json.Marshal(payload)
	if err != nil {
		t.Fatalf("marshal payload: %v", err)
	}
	hSeg := base64.RawURLEncoding.EncodeToString(hBytes)
	pSeg := base64.RawURLEncoding.EncodeToString(pBytes)
	signingInput := hSeg + "." + pSeg
	digest := sha256.Sum256([]byte(signingInput))
	r, s, err := ecdsa.Sign(rand.Reader, key, digest[:])
	if err != nil {
		t.Fatalf("sign ES256: %v", err)
	}
	sig := make([]byte, 64)
	r.FillBytes(sig[:32])
	s.FillBytes(sig[32:])
	return signingInput + "." + base64.RawURLEncoding.EncodeToString(sig)
}

func mwSignRS256(t *testing.T, key *rsa.PrivateKey, header map[string]interface{}, payload map[string]interface{}) string {
	t.Helper()
	hBytes, err := json.Marshal(header)
	if err != nil {
		t.Fatalf("marshal header: %v", err)
	}
	pBytes, err := json.Marshal(payload)
	if err != nil {
		t.Fatalf("marshal payload: %v", err)
	}
	hSeg := base64.RawURLEncoding.EncodeToString(hBytes)
	pSeg := base64.RawURLEncoding.EncodeToString(pBytes)
	signingInput := hSeg + "." + pSeg
	digest := sha256.Sum256([]byte(signingInput))
	sig, err := rsa.SignPKCS1v15(rand.Reader, key, crypto.SHA256, digest[:])
	if err != nil {
		t.Fatalf("sign RS256: %v", err)
	}
	return signingInput + "." + base64.RawURLEncoding.EncodeToString(sig)
}

func mwSignHS256(t *testing.T, secret []byte, header map[string]interface{}, payload map[string]interface{}) string {
	t.Helper()
	hBytes, _ := json.Marshal(header)
	pBytes, _ := json.Marshal(payload)
	hSeg := base64.RawURLEncoding.EncodeToString(hBytes)
	pSeg := base64.RawURLEncoding.EncodeToString(pBytes)
	signingInput := hSeg + "." + pSeg
	mac := hmac.New(sha256.New, secret)
	mac.Write([]byte(signingInput))
	return signingInput + "." + base64.RawURLEncoding.EncodeToString(mac.Sum(nil))
}

func mwBaseClaims(email string) map[string]interface{} {
	now := time.Now().Unix()
	return map[string]interface{}{
		"iss":   IAPExpectedIssuer,
		"aud":   testMWAudience,
		"sub":   "accounts.google.com:100000000000000000042",
		"email": email,
		"iat":   now - 5,
		"exp":   now + 600,
	}
}

func TestIAPAuthMiddleware_JWKSAndCryptographicVerification(t *testing.T) {
	observability.InitLogger()
	keys := newMWKeyBundle(t)

	var fetchCount atomic.Int32
	jwksServer := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		fetchCount.Add(1)
		w.Header().Set("Content-Type", "application/json")
		w.Header().Set("Cache-Control", "public, max-age=300")
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"keys": []map[string]string{
				mwECPublicJWK(&keys.ecKey.PublicKey, keys.ecKid, "ES256"),
				mwRSAPublicJWK(&keys.rsaKey.PublicKey, keys.rsaKid, "RS256"),
			},
		})
	}))
	defer jwksServer.Close()

	cfg := config.LoadConfig()
	cfg.Environment = "test"
	cfg.IAPJWKSURL = jwksServer.URL
	cfg.IAPAudiences = []string{testMWAudience}
	cfg.AllowedCORSOrigins = config.DefaultAllowedCORSOrigins()

	database := &db.Database{Pool: nil}
	repo := db.NewRepository(database)
	router := SetupRouter(&RouterDependencies{
		Config:     cfg,
		Database:   database,
		Repository: repo,
	})

	doReq := func(method, path, token string) *httptest.ResponseRecorder {
		req := httptest.NewRequest(method, path, nil)
		if token != "" {
			req.Header.Set("x-goog-iap-jwt-assertion", token)
		}
		w := httptest.NewRecorder()
		router.ServeHTTP(w, req)
		return w
	}

	t.Run("Accepts valid ES256 and RS256 IAP JWTs and nbf within 30s skew", func(t *testing.T) {
		esToken := mwSignES256(t, keys.ecKey, map[string]interface{}{
			"alg": "ES256", "typ": "JWT", "kid": keys.ecKid,
		}, mwBaseClaims("averyn@google.com"))
		if w := doReq(http.MethodGet, "/api/v1/workspaces", esToken); w.Code != http.StatusOK {
			t.Fatalf("expected 200 for valid ES256 token, got %d (%s)", w.Code, w.Body.String())
		}

		rsaToken := mwSignRS256(t, keys.rsaKey, map[string]interface{}{
			"alg": "RS256", "typ": "JWT", "kid": keys.rsaKid,
		}, mwBaseClaims("rsa-user@google.com"))
		if w := doReq(http.MethodGet, "/api/v1/workspaces", rsaToken); w.Code != http.StatusOK {
			t.Fatalf("expected 200 for valid RS256 token, got %d (%s)", w.Code, w.Body.String())
		}

		// nbf within 30s future skew (15s ahead) is accepted
		nbfClaims := mwBaseClaims("skew-user@google.com")
		nbfClaims["nbf"] = time.Now().Unix() + 15
		nbfToken := mwSignES256(t, keys.ecKey, map[string]interface{}{
			"alg": "ES256", "typ": "JWT", "kid": keys.ecKid,
		}, nbfClaims)
		if w := doReq(http.MethodGet, "/api/v1/workspaces", nbfToken); w.Code != http.StatusOK {
			t.Fatalf("expected 200 for nbf within 30s skew, got %d (%s)", w.Code, w.Body.String())
		}
	})

	t.Run("Exempt infrastructure and S2S routes remain accessible without IAP JWT", func(t *testing.T) {
		for _, p := range []string{"/health", "/healthz", "/ready", "/version.json", "/.well-known/agent.json", "/api/v1/agent-card", "/getAgentCard"} {
			if w := doReq(http.MethodGet, p, ""); w.Code != http.StatusOK {
				t.Errorf("expected 200 on unauthenticated %s, got %d", p, w.Code)
			}
		}
		qReq := httptest.NewRequest(http.MethodPost, "/query", strings.NewReader(`{"prompt":"Describe Cloud Build SLSA"}`))
		qReq.Header.Set("Content-Type", "application/json")
		qW := httptest.NewRecorder()
		router.ServeHTTP(qW, qReq)
		if qW.Code != http.StatusOK {
			t.Errorf("expected 200 on top-level POST /query without IAP JWT, got %d", qW.Code)
		}
	})

	t.Run("Rejects invalid, unsigned, tampered, expired, wrong-claim, and untrusted tokens with 401", func(t *testing.T) {
		now := time.Now().Unix()
		validToken := mwSignES256(t, keys.ecKey, map[string]interface{}{
			"alg": "ES256", "typ": "JWT", "kid": keys.ecKid,
		}, mwBaseClaims("legit@google.com"))
		parts := strings.Split(validToken, ".")

		// Tampered payload: swap email without re-signing
		tamperedPayloadBytes, _ := json.Marshal(mwBaseClaims("admin-tampered@google.com"))
		tamperedPayloadToken := parts[0] + "." + base64.RawURLEncoding.EncodeToString(tamperedPayloadBytes) + "." + parts[2]

		// Tampered signature: flip first byte
		sigRaw, _ := base64.RawURLEncoding.DecodeString(parts[2])
		sigRaw[0] ^= 0xff
		tamperedSigToken := parts[0] + "." + parts[1] + "." + base64.RawURLEncoding.EncodeToString(sigRaw)

		// Unsigned & alg:none tokens
		noneHdr, _ := json.Marshal(map[string]string{"alg": "none", "typ": "JWT", "kid": keys.ecKid})
		validPl, _ := json.Marshal(mwBaseClaims("none@google.com"))
		algNoneEmpty := base64.RawURLEncoding.EncodeToString(noneHdr) + "." + base64.RawURLEncoding.EncodeToString(validPl) + "."
		algNoneNonEmpty := base64.RawURLEncoding.EncodeToString(noneHdr) + "." + base64.RawURLEncoding.EncodeToString(validPl) + "." + base64.RawURLEncoding.EncodeToString([]byte("fake-sig"))
		unsignedES256 := parts[0] + "." + parts[1] + "."

		// HS256 token
		hs256Token := mwSignHS256(t, []byte("shared-secret"), map[string]interface{}{
			"alg": "HS256", "typ": "JWT", "kid": keys.ecKid,
		}, mwBaseClaims("hs256@google.com"))

		// Untrusted signing key
		untrustedKeyToken := mwSignES256(t, keys.untrustedECKey, map[string]interface{}{
			"alg": "ES256", "typ": "JWT", "kid": keys.ecKid,
		}, mwBaseClaims("untrusted@google.com"))

		// Expired past 30s skew
		expiredClaims := mwBaseClaims("expired@google.com")
		expiredClaims["iat"] = now - 600
		expiredClaims["exp"] = now - 45
		expiredToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, expiredClaims)

		// Future iat past 30s skew
		futureIATClaims := mwBaseClaims("future-iat@google.com")
		futureIATClaims["iat"] = now + 45
		futureIATClaims["exp"] = now + 600
		futureIATToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, futureIATClaims)

		// exp == iat and exp < iat
		equalExpIatClaims := mwBaseClaims("eq-exp-iat@google.com")
		equalExpIatClaims["iat"] = now
		equalExpIatClaims["exp"] = now
		equalExpIatToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, equalExpIatClaims)

		lessExpIatClaims := mwBaseClaims("lt-exp-iat@google.com")
		lessExpIatClaims["iat"] = now + 10
		lessExpIatClaims["exp"] = now + 5
		lessExpIatToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, lessExpIatClaims)

		// Future nbf past 30s skew
		futureNbfClaims := mwBaseClaims("future-nbf@google.com")
		futureNbfClaims["nbf"] = now + 45
		futureNbfToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, futureNbfClaims)

		// Wrong issuer
		wrongIssClaims := mwBaseClaims("wrong-iss@google.com")
		wrongIssClaims["iss"] = "https://accounts.google.com"
		wrongIssToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, wrongIssClaims)

		// Wrong audience
		wrongAudClaims := mwBaseClaims("wrong-aud@google.com")
		wrongAudClaims["aud"] = "/projects/999999/locations/us-central1/services/wrong-service"
		wrongAudToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, wrongAudClaims)

		// Missing and blank email
		noEmailClaims := mwBaseClaims("drop@google.com")
		delete(noEmailClaims, "email")
		noEmailToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, noEmailClaims)

		blankEmailClaims := mwBaseClaims("   ")
		blankEmailToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, blankEmailClaims)

		// Missing kid
		missingKidToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256"}, mwBaseClaims("nokid@google.com"))

		cases := []struct {
			name  string
			token string
		}{
			{"missing_header", ""},
			{"unsigned_es256", unsignedES256},
			{"alg_none_empty_sig", algNoneEmpty},
			{"alg_none_nonempty_sig", algNoneNonEmpty},
			{"alg_hs256", hs256Token},
			{"tampered_payload", tamperedPayloadToken},
			{"tampered_signature", tamperedSigToken},
			{"untrusted_key", untrustedKeyToken},
			{"expired_exp", expiredToken},
			{"future_iat", futureIATToken},
			{"exp_equals_iat", equalExpIatToken},
			{"exp_less_than_iat", lessExpIatToken},
			{"future_nbf", futureNbfToken},
			{"wrong_iss", wrongIssToken},
			{"wrong_aud", wrongAudToken},
			{"missing_email", noEmailToken},
			{"blank_email", blankEmailToken},
			{"missing_kid", missingKidToken},
		}

		for _, tc := range cases {
			t.Run(tc.name, func(t *testing.T) {
				w := doReq(http.MethodGet, "/api/v1/workspaces", tc.token)
				if w.Code != http.StatusUnauthorized {
					t.Errorf("case %s: expected 401, got %d (%s)", tc.name, w.Code, w.Body.String())
				}
			})
		}
	})

	t.Run("Unknown kid triggers at most one rate-limited refresh within 30s window", func(t *testing.T) {
		before := fetchCount.Load()
		tokUnknown1 := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": "unknown-kid-1"}, mwBaseClaims("u@google.com"))
		if w := doReq(http.MethodGet, "/api/v1/workspaces", tokUnknown1); w.Code != http.StatusUnauthorized {
			t.Fatalf("expected 401 for unknown-kid-1, got %d", w.Code)
		}
		afterFirst := fetchCount.Load()
		if afterFirst != before+1 {
			t.Errorf("expected exactly 1 JWKS refresh on first unknown kid (before=%d, after=%d)", before, afterFirst)
		}

		tokUnknown2 := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": "unknown-kid-2"}, mwBaseClaims("u@google.com"))
		if w := doReq(http.MethodGet, "/api/v1/workspaces", tokUnknown2); w.Code != http.StatusUnauthorized {
			t.Fatalf("expected 401 for unknown-kid-2, got %d", w.Code)
		}
		afterSecond := fetchCount.Load()
		if afterSecond != afterFirst {
			t.Errorf("expected second unknown kid within 30s to be rate-limited (afterFirst=%d, afterSecond=%d)", afterFirst, afterSecond)
		}
	})

	t.Run("Fails closed when expected audiences empty or verifier is nil", func(t *testing.T) {
		emptyAudVerifier := NewJWKSIAPVerifier(jwksServer.URL, nil, nil)
		tok := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, mwBaseClaims("a@google.com"))
		if _, err := emptyAudVerifier.Verify(context.Background(), tok); err == nil {
			t.Errorf("expected error when expected audiences slice is empty")
		}

		rNil := gin.New()
		rNil.Use(AuthMiddleware(cfg, nil))
		rNil.GET("/protected", func(c *gin.Context) { c.Status(http.StatusOK) })
		req := httptest.NewRequest(http.MethodGet, "/protected", nil)
		req.Header.Set("x-goog-iap-jwt-assertion", tok)
		w := httptest.NewRecorder()
		rNil.ServeHTTP(w, req)
		if w.Code != http.StatusUnauthorized {
			t.Errorf("expected 401 when AuthMiddleware verifier is nil, got %d", w.Code)
		}
	})
}

func TestIAPVerifier_StrictJWKValidationAndCachePreservation(t *testing.T) {
	keys := newMWKeyBundle(t)

	t.Run("Rejects invalid P-256 points, weak RSA keys, even exponents, and mismatched JWK alg", func(t *testing.T) {
		weakRSA, err := rsa.GenerateKey(rand.Reader, 1024)
		if err != nil {
			t.Fatalf("generate 1024-bit rsa: %v", err)
		}

		zeros32 := base64.RawURLEncoding.EncodeToString(make([]byte, 32))
		offCurveX := make([]byte, 32)
		offCurveX[31] = 1
		offCurveY := make([]byte, 32)
		offCurveY[31] = 2

		badJWKS := map[string]interface{}{
			"keys": []map[string]string{
				// 1. Identity point (0, 0)
				{"kty": "EC", "crv": "P-256", "alg": "ES256", "kid": "bad-identity", "x": zeros32, "y": zeros32},
				// 2. Off-curve point (1, 2)
				{"kty": "EC", "crv": "P-256", "alg": "ES256", "kid": "bad-offcurve", "x": base64.RawURLEncoding.EncodeToString(offCurveX), "y": base64.RawURLEncoding.EncodeToString(offCurveY)},
				// 3. Weak 1024-bit RSA key
				mwRSAPublicJWK(&weakRSA.PublicKey, "bad-weak-rsa", "RS256"),
				// 4. Even RSA exponent (e=2)
				{
					"kty": "RSA", "alg": "RS256", "kid": "bad-even-e",
					"n": base64.RawURLEncoding.EncodeToString(keys.rsaKey.PublicKey.N.Bytes()),
					"e": base64.RawURLEncoding.EncodeToString([]byte{0x02}),
				},
				// 5. EC JWK declaring incompatible alg RS256
				mwECPublicJWK(&keys.ecKey.PublicKey, "bad-ec-alg-mismatch", "RS256"),
				// 6. Valid EC key with ES256 alg (used to test header/JWK mismatch when header says RS256)
				mwECPublicJWK(&keys.ecKey.PublicKey, keys.ecKid, "ES256"),
			},
		}

		srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.Header().Set("Content-Type", "application/json")
			_ = json.NewEncoder(w).Encode(badJWKS)
		}))
		defer srv.Close()

		v := NewJWKSIAPVerifier(srv.URL, []string{testMWAudience}, nil)
		badTokens := []struct {
			name  string
			token string
		}{
			{"identity_p256", mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": "bad-identity"}, mwBaseClaims("a@google.com"))},
			{"offcurve_p256", mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": "bad-offcurve"}, mwBaseClaims("a@google.com"))},
			{"weak_rsa_1024", mwSignRS256(t, weakRSA, map[string]interface{}{"alg": "RS256", "kid": "bad-weak-rsa"}, mwBaseClaims("a@google.com"))},
			{"even_rsa_exponent", mwSignRS256(t, keys.rsaKey, map[string]interface{}{"alg": "RS256", "kid": "bad-even-e"}, mwBaseClaims("a@google.com"))},
			{"ec_jwk_wrong_alg", mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": "bad-ec-alg-mismatch"}, mwBaseClaims("a@google.com"))},
			{"header_rs256_against_es256_jwk", mwSignRS256(t, keys.rsaKey, map[string]interface{}{"alg": "RS256", "kid": keys.ecKid}, mwBaseClaims("a@google.com"))},
		}
		for _, tc := range badTokens {
			if _, err := v.Verify(context.Background(), tc.token); err == nil {
				t.Errorf("case %s: expected JWK validation/verification error, got nil", tc.name)
			}
		}
	})

	t.Run("Non-200 and oversized (>1 MiB) JWKS responses fail safely, preserve cached keys, and back off stale-cache refetches", func(t *testing.T) {
		var mode atomic.Int32 // 0 = valid, 1 = HTTP 500, 2 = >1 MiB oversized body
		var fetchCount atomic.Int32
		srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			fetchCount.Add(1)
			switch mode.Load() {
			case 0:
				w.Header().Set("Content-Type", "application/json")
				w.Header().Set("Cache-Control", "public, max-age=60")
				_ = json.NewEncoder(w).Encode(map[string]interface{}{
					"keys": []map[string]string{mwECPublicJWK(&keys.ecKey.PublicKey, keys.ecKid, "ES256")},
				})
			case 1:
				w.WriteHeader(http.StatusInternalServerError)
				_, _ = w.Write([]byte(`{"error":"upstream jwks failure"}`))
			case 2:
				w.Header().Set("Content-Type", "application/json")
				w.WriteHeader(http.StatusOK)
				// Write > 1 MiB body
				_, _ = w.Write([]byte(`{"keys":[],"pad":"` + strings.Repeat("A", (1<<20)+1024) + `"}`))
			}
		}))
		defer srv.Close()

		validToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, mwBaseClaims("cached@google.com"))

		// Cold verifier against HTTP 500 must fail
		mode.Store(1)
		cold500 := NewJWKSIAPVerifier(srv.URL, []string{testMWAudience}, nil)
		if _, err := cold500.Verify(context.Background(), validToken); err == nil {
			t.Errorf("expected cold verifier to fail on HTTP 500 JWKS")
		}

		// Cold verifier against >1 MiB JWKS must fail
		mode.Store(2)
		coldBig := NewJWKSIAPVerifier(srv.URL, []string{testMWAudience}, nil)
		if _, err := coldBig.Verify(context.Background(), validToken); err == nil {
			t.Errorf("expected cold verifier to fail on >1 MiB JWKS")
		}

		// Warm verifier caches valid key; stale-cache refresh hitting HTTP 500 preserves cached key and backs off immediate refetches
		mode.Store(0)
		warm := NewJWKSIAPVerifier(srv.URL, []string{testMWAudience}, nil).(*jwksIAPVerifier)
		claims, err := warm.Verify(context.Background(), validToken)
		if err != nil || claims.Email != "cached@google.com" {
			t.Fatalf("warm verify failed: claims=%v err=%v", claims, err)
		}

		// Force cache expiry -> HTTP 500 refresh fails once, cached key still verifies, and immediate retries do NOT refetch
		mode.Store(1)
		warm.mu.Lock()
		warm.expiresAt = time.Now().Add(-1 * time.Minute)
		warm.mu.Unlock()

		fetchesBeforeStale := fetchCount.Load()
		if claims500, err := warm.Verify(context.Background(), validToken); err != nil || claims500.Email != "cached@google.com" {
			t.Errorf("expected cached valid key to survive HTTP 500 refresh failure, got claims=%v err=%v", claims500, err)
		}
		fetchesAfterFirstFailure := fetchCount.Load()
		if fetchesAfterFirstFailure != fetchesBeforeStale+1 {
			t.Errorf("expected 1 refresh attempt on stale cache (before=%d, after=%d)", fetchesBeforeStale, fetchesAfterFirstFailure)
		}
		for i := 0; i < 3; i++ {
			if claimsRetry, err := warm.Verify(context.Background(), validToken); err != nil || claimsRetry.Email != "cached@google.com" {
				t.Errorf("backoff retry %d failed with cached key: claims=%v err=%v", i, claimsRetry, err)
			}
		}
		if afterRetries := fetchCount.Load(); afterRetries != fetchesAfterFirstFailure {
			t.Errorf("expected stale-cache refresh failure backoff to prevent immediate refetches (afterFirst=%d, afterRetries=%d)", fetchesAfterFirstFailure, afterRetries)
		}

		// Separate warmed verifier: stale-cache refresh hitting >1 MiB body fails safely and preserves cached key
		mode.Store(0)
		warmBig := NewJWKSIAPVerifier(srv.URL, []string{testMWAudience}, nil).(*jwksIAPVerifier)
		if _, err := warmBig.Verify(context.Background(), validToken); err != nil {
			t.Fatalf("warmBig initial verify failed: %v", err)
		}
		mode.Store(2)
		warmBig.mu.Lock()
		warmBig.expiresAt = time.Now().Add(-1 * time.Minute)
		warmBig.mu.Unlock()
		if claimsBig, err := warmBig.Verify(context.Background(), validToken); err != nil || claimsBig.Email != "cached@google.com" {
			t.Errorf("expected cached valid key to survive >1 MiB refresh failure, got claims=%v err=%v", claimsBig, err)
		}

		// Concurrent race-safety check under -race
		var wg sync.WaitGroup
		for i := 0; i < 16; i++ {
			wg.Add(1)
			go func() {
				defer wg.Done()
				if _, err := warm.Verify(context.Background(), validToken); err != nil {
					t.Errorf("concurrent Verify failed: %v", err)
				}
			}()
		}
		wg.Wait()
	})
}

func TestIAPAuthMiddleware_AntiSpoofingAndNoDefaultFallback(t *testing.T) {
	observability.InitLogger()
	keys := newMWKeyBundle(t)

	// Confirm LoadConfig() does not default DefaultEnterpriseEmail to enterprise-analyst@google.com
	t.Setenv("DEFAULT_ENTERPRISE_USER_EMAIL", "")
	cfg := config.LoadConfig()
	if cfg.DefaultEnterpriseEmail != "" {
		t.Fatalf("expected empty DefaultEnterpriseEmail when unset, got %q", cfg.DefaultEnterpriseEmail)
	}

	cfg.Environment = "test"
	verifier := NewStaticKeyIAPVerifier(map[string]crypto.PublicKey{
		keys.ecKid: &keys.ecKey.PublicKey,
	}, []string{testMWAudience})
	database := &db.Database{Pool: nil}
	repo := db.NewRepository(database)
	router := SetupRouter(&RouterDependencies{
		Config:      cfg,
		Database:    database,
		Repository:  repo,
		IAPVerifier: verifier,
	})

	// 1. Spoofed headers without IAP JWT must return 401 across protected routes
	spoofedChecks := []struct {
		method string
		path   string
		body   string
	}{
		{http.MethodGet, "/api/v1/workspaces", ""},
		{http.MethodPost, "/api/v1/workspaces", `{"name":"Spoofed","report_type":"MQ"}`},
		{http.MethodGet, "/api/v1/artifacts", ""},
		{http.MethodPost, "/api/v1/a2ui/chat", `{"message":"Hello","action_id":"open_intake"}`},
	}
	for _, sc := range spoofedChecks {
		req := httptest.NewRequest(sc.method, sc.path, strings.NewReader(sc.body))
		if sc.body != "" {
			req.Header.Set("Content-Type", "application/json")
		}
		req.Header.Set("X-Goog-Authenticated-User-Email", "accounts.google.com:averyn@google.com")
		req.Header.Set("X-User-Email", "enterprise-analyst@google.com")
		w := httptest.NewRecorder()
		router.ServeHTTP(w, req)
		if w.Code != http.StatusUnauthorized {
			t.Errorf("%s %s with only spoofed headers: expected 401, got %d", sc.method, sc.path, w.Code)
		}
	}

	// 2. Spoofed headers paired with a valid IAP JWT are completely ignored; verified JWT email wins
	realToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, mwBaseClaims("verified-owner@google.com"))
	createReq := httptest.NewRequest(http.MethodPost, "/api/v1/workspaces", strings.NewReader(`{
		"name": "Verified Ownership Workspace",
		"report_type": "Gartner MQ",
		"co_editors_json": "[\"coeditor@google.com\"]"
	}`))
	createReq.Header.Set("Content-Type", "application/json")
	createReq.Header.Set("x-goog-iap-jwt-assertion", realToken)
	createReq.Header.Set("X-Goog-Authenticated-User-Email", "accounts.google.com:spoofed-attacker@google.com")
	createReq.Header.Set("X-User-Email", "enterprise-analyst@google.com")
	createW := httptest.NewRecorder()
	router.ServeHTTP(createW, createReq)
	if createW.Code != http.StatusCreated {
		t.Fatalf("expected 201 creating workspace, got %d (%s)", createW.Code, createW.Body.String())
	}
	var createdWS db.Workspace
	if err := json.Unmarshal(createW.Body.Bytes(), &createdWS); err != nil {
		t.Fatalf("decode created workspace: %v", err)
	}
	if createdWS.OwnerEmail != "verified-owner@google.com" {
		t.Errorf("expected owner_email verified-owner@google.com from JWT, got %q", createdWS.OwnerEmail)
	}

	// 3. enterprise-analyst@google.com has NO super-editor privilege on workspaces it does not own/co-edit
	eaToken := mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, mwBaseClaims("enterprise-analyst@google.com"))
	getReq := httptest.NewRequest(http.MethodGet, "/api/v1/workspaces/"+createdWS.ID.String(), nil)
	getReq.Header.Set("x-goog-iap-jwt-assertion", eaToken)
	getW := httptest.NewRecorder()
	router.ServeHTTP(getW, getReq)
	if getW.Code != http.StatusOK {
		t.Fatalf("expected 200 getting workspace, got %d", getW.Code)
	}
	var fetchedWS db.Workspace
	_ = json.Unmarshal(getW.Body.Bytes(), &fetchedWS)
	if fetchedWS.CanEdit {
		t.Errorf("enterprise-analyst@google.com must NOT have super-editor CanEdit=true on non-member workspace")
	}
}

func TestSecurityHeadersMiddleware_StrictCORSAllowlist(t *testing.T) {
	observability.InitLogger()
	expectedSixOrigins := []string{
		"https://conductor-v3-frontend-dev-4izasuhqpq-uc.a.run.app",
		"https://conductor-v3-frontend-dev-105792947502.us-central1.run.app",
		"https://conductor-v3-frontend-staging-4izasuhqpq-uc.a.run.app",
		"https://conductor-v3-frontend-staging-105792947502.us-central1.run.app",
		"https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app",
		"https://conductor-v3-frontend-prod-105792947502.us-central1.run.app",
	}

	cfg := config.LoadConfig()
	cfg.Environment = "test"
	cfg.AllowedCORSOrigins = config.DefaultAllowedCORSOrigins()
	router := SetupRouter(&RouterDependencies{
		Config:     cfg,
		Database:   &db.Database{Pool: nil},
		Repository: db.NewRepository(&db.Database{Pool: nil}),
	})

	t.Run("Allows all 6 deployed conductor-v3-frontend origins with exact headers and Vary: Origin", func(t *testing.T) {
		for _, origin := range expectedSixOrigins {
			// Test exact origin plus mixed-case / trailing-slash normalization
			variants := []string{origin, strings.ToUpper(origin) + "/"}
			for _, vOrigin := range variants {
				req := httptest.NewRequest(http.MethodOptions, "/api/v1/workspaces", nil)
				req.Header.Set("Origin", vOrigin)
				w := httptest.NewRecorder()
				router.ServeHTTP(w, req)

				if w.Code != http.StatusNoContent {
					t.Errorf("origin %q: expected 204, got %d", vOrigin, w.Code)
				}
				acao := w.Header().Get("Access-Control-Allow-Origin")
				if acao != origin || acao == "*" {
					t.Errorf("origin %q: expected exact ACAO %q, got %q", vOrigin, origin, acao)
				}
				if !strings.Contains(w.Header().Get("Vary"), "Origin") {
					t.Errorf("origin %q: expected Vary to contain Origin, got %q", vOrigin, w.Header().Get("Vary"))
				}
				if w.Header().Get("Access-Control-Allow-Credentials") != "true" {
					t.Errorf("origin %q: expected Access-Control-Allow-Credentials=true", vOrigin)
				}
				methods := w.Header().Get("Access-Control-Allow-Methods")
				if !strings.Contains(methods, "HEAD") {
					t.Errorf("origin %q: expected HEAD in Access-Control-Allow-Methods, got %q", vOrigin, methods)
				}
				allowHdrs := w.Header().Get("Access-Control-Allow-Headers")
				for _, requiredHdr := range []string{"Accept", "X-Cloud-Trace-Context", "x-goog-iap-jwt-assertion"} {
					if !strings.Contains(allowHdrs, requiredHdr) {
						t.Errorf("origin %q: expected %q in Access-Control-Allow-Headers, got %q", vOrigin, requiredHdr, allowHdrs)
					}
				}
			}
		}
	})

	t.Run("Rejects untrusted, suffix-spoofed, http, and wildcard origins", func(t *testing.T) {
		badOrigins := []string{
			"https://evil.example.com",
			"https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app.evil.com",
			"http://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app",
			"https://evil-conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app",
			"null",
			"*",
		}
		for _, bad := range badOrigins {
			req := httptest.NewRequest(http.MethodOptions, "/api/v1/workspaces", nil)
			req.Header.Set("Origin", bad)
			w := httptest.NewRecorder()
			router.ServeHTTP(w, req)

			if w.Code != http.StatusForbidden {
				t.Errorf("bad origin %q: expected 403 on OPTIONS, got %d", bad, w.Code)
			}
			if acao := w.Header().Get("Access-Control-Allow-Origin"); acao != "" {
				t.Errorf("bad origin %q: expected absent Access-Control-Allow-Origin, got %q", bad, acao)
			}
			if !strings.Contains(w.Header().Get("Vary"), "Origin") {
				t.Errorf("bad origin %q: expected Vary: Origin", bad)
			}

			// Non-preflight GET omits ACAO as well
			getReq := httptest.NewRequest(http.MethodGet, "/health", nil)
			getReq.Header.Set("Origin", bad)
			getW := httptest.NewRecorder()
			router.ServeHTTP(getW, getReq)
			if acao := getW.Header().Get("Access-Control-Allow-Origin"); acao != "" {
				t.Errorf("bad origin %q on GET /health: expected absent ACAO, got %q", bad, acao)
			}
		}
	})

	t.Run("Absent Origin returns 204 on OPTIONS without Access-Control-Allow-Origin", func(t *testing.T) {
		req := httptest.NewRequest(http.MethodOptions, "/api/v1/workspaces", nil)
		w := httptest.NewRecorder()
		router.ServeHTTP(w, req)
		if w.Code != http.StatusNoContent {
			t.Errorf("expected 204 on OPTIONS without Origin, got %d", w.Code)
		}
		if acao := w.Header().Get("Access-Control-Allow-Origin"); acao != "" {
			t.Errorf("expected absent ACAO without Origin, got %q", acao)
		}
	})

	t.Run("Fails closed when CORS_ALLOWED_ORIGINS=* or SecurityHeadersMiddleware called with 0 origins", func(t *testing.T) {
		t.Setenv("CORS_ALLOWED_ORIGINS", "*")
		wildcardCfg := config.LoadConfig()
		if len(wildcardCfg.AllowedCORSOrigins) != 0 {
			t.Fatalf("expected empty AllowedCORSOrigins for CORS_ALLOWED_ORIGINS=*, got %v", wildcardCfg.AllowedCORSOrigins)
		}

		rEmpty := gin.New()
		rEmpty.Use(SecurityHeadersMiddleware())
		rEmpty.GET("/ping", func(c *gin.Context) { c.Status(http.StatusOK) })

		req := httptest.NewRequest(http.MethodOptions, "/ping", nil)
		req.Header.Set("Origin", expectedSixOrigins[0])
		w := httptest.NewRecorder()
		rEmpty.ServeHTTP(w, req)
		if w.Code != http.StatusForbidden {
			t.Errorf("expected 403 fail-closed when 0 origins configured, got %d", w.Code)
		}
		if acao := w.Header().Get("Access-Control-Allow-Origin"); acao != "" {
			t.Errorf("expected absent ACAO when 0 origins configured, got %q", acao)
		}
	})
}

func TestRBAC_CanEditEnforcementAcrossHandlers(t *testing.T) {
	observability.InitLogger()
	keys := newMWKeyBundle(t)

	database := &db.Database{Pool: nil}
	repo := db.NewRepository(database)
	wsSvc := services.NewWorkspaceService(repo)
	a2uiGen := services.NewA2UIGenerator()
	artSvc := services.NewArtifactService(repo, a2uiGen)
	wsHandler := NewWorkspacesHandler(wsSvc)
	artHandler := NewArtifactsHandler(artSvc, wsSvc)

	t.Run("Direct handler calls with empty userEmail fail closed with 401", func(t *testing.T) {
		rDirect := gin.New()
		rDirect.POST("/ws", wsHandler.CreateWorkspace)
		rDirect.PUT("/ws/:workspace_id", wsHandler.UpdateWorkspace)
		rDirect.POST("/art", artHandler.CreateArtifact)
		rDirect.PUT("/art/:artifact_id", artHandler.UpdateArtifact)
		rDirect.DELETE("/art/:artifact_id", artHandler.DeleteArtifact)

		validID := uuid.New().String()
		directCalls := []struct {
			method string
			path   string
			body   string
		}{
			{http.MethodPost, "/ws", `{"name":"X","report_type":"Y"}`},
			{http.MethodPut, "/ws/" + validID, `{"name":"Z"}`},
			{http.MethodPost, "/art", `{"title":"T","artifact_type":"scorecard","content":"C"}`},
			{http.MethodPut, "/art/" + validID, `{"title":"T2"}`},
			{http.MethodDelete, "/art/" + validID, ""},
		}
		for _, dc := range directCalls {
			req := httptest.NewRequest(dc.method, dc.path, strings.NewReader(dc.body))
			if dc.body != "" {
				req.Header.Set("Content-Type", "application/json")
			}
			w := httptest.NewRecorder()
			rDirect.ServeHTTP(w, req)
			if w.Code != http.StatusUnauthorized {
				t.Errorf("direct %s %s with empty userEmail: expected 401, got %d", dc.method, dc.path, w.Code)
			}
		}
	})

	// End-to-end router with real cryptographic IAP auth
	cfg := config.LoadConfig()
	cfg.Environment = "test"
	verifier := NewStaticKeyIAPVerifier(map[string]crypto.PublicKey{
		keys.ecKid: &keys.ecKey.PublicKey,
	}, []string{testMWAudience})
	router := SetupRouter(&RouterDependencies{
		Config:      cfg,
		Database:    database,
		Repository:  repo,
		IAPVerifier: verifier,
	})

	tokenFor := func(email string) string {
		return mwSignES256(t, keys.ecKey, map[string]interface{}{"alg": "ES256", "kid": keys.ecKid}, mwBaseClaims(email))
	}
	doAuthJSON := func(method, path, email string, payload interface{}) *httptest.ResponseRecorder {
		var bodyReader *bytes.Reader
		if payload != nil {
			b, _ := json.Marshal(payload)
			bodyReader = bytes.NewReader(b)
		} else {
			bodyReader = bytes.NewReader(nil)
		}
		req := httptest.NewRequest(method, path, bodyReader)
		if payload != nil {
			req.Header.Set("Content-Type", "application/json")
		}
		req.Header.Set("x-goog-iap-jwt-assertion", tokenFor(email))
		w := httptest.NewRecorder()
		router.ServeHTTP(w, req)
		return w
	}

	// Create restricted workspace (owner: owner@google.com, co-editor: coeditor@google.com)
	wCreate := doAuthJSON(http.MethodPost, "/api/v1/workspaces", "owner@google.com", map[string]interface{}{
		"name":            "Restricted Analyst Workspace",
		"report_type":     "IDC MarketScape",
		"co_editors_json": `["coeditor@google.com"]`,
	})
	if wCreate.Code != http.StatusCreated {
		t.Fatalf("create restricted workspace: expected 201, got %d (%s)", wCreate.Code, wCreate.Body.String())
	}
	var restrictedWS db.Workspace
	_ = json.Unmarshal(wCreate.Body.Bytes(), &restrictedWS)

	// Create domain-editable workspace (*@google.com)
	wDomainCreate := doAuthJSON(http.MethodPost, "/api/v1/workspaces", "owner@google.com", map[string]interface{}{
		"name":            "Google Domain Shared Workspace",
		"report_type":     "Gartner MQ",
		"co_editors_json": `["*@google.com"]`,
	})
	if wDomainCreate.Code != http.StatusCreated {
		t.Fatalf("create domain workspace: expected 201, got %d", wDomainCreate.Code)
	}
	var domainWS db.Workspace
	_ = json.Unmarshal(wDomainCreate.Body.Bytes(), &domainWS)

	t.Run("UpdateWorkspace enforces owner, co-editor, and *@google.com domain RBAC", func(t *testing.T) {
		// Non-editors and enterprise-analyst@google.com -> 403
		for _, blockedUser := range []string{"outsider@google.com", "enterprise-analyst@google.com", "external@partner.com"} {
			w := doAuthJSON(http.MethodPut, "/api/v1/workspaces/"+restrictedWS.ID.String(), blockedUser, map[string]interface{}{
				"description": "Unauthorized edit",
			})
			if w.Code != http.StatusForbidden {
				t.Errorf("UpdateWorkspace by %s: expected 403, got %d (%s)", blockedUser, w.Code, w.Body.String())
			}
		}

		// Co-editor and Owner -> 200 with CanEdit == true
		for _, editor := range []string{"coeditor@google.com", "owner@google.com"} {
			w := doAuthJSON(http.MethodPut, "/api/v1/workspaces/"+restrictedWS.ID.String(), editor, map[string]interface{}{
				"description": "Authorized edit by " + editor,
			})
			if w.Code != http.StatusOK {
				t.Errorf("UpdateWorkspace by %s: expected 200, got %d (%s)", editor, w.Code, w.Body.String())
			}
			var updated db.Workspace
			_ = json.Unmarshal(w.Body.Bytes(), &updated)
			if !updated.CanEdit {
				t.Errorf("UpdateWorkspace response for %s must have CanEdit=true", editor)
			}
		}

		// *@google.com domain workspace allows valid @google.com callers and rejects spoofed/non-Google emails
		if w := doAuthJSON(http.MethodPut, "/api/v1/workspaces/"+domainWS.ID.String(), "outsider@google.com", map[string]interface{}{"description": "Domain edit"}); w.Code != http.StatusOK {
			t.Errorf("expected 200 for @google.com editor on *@google.com workspace, got %d", w.Code)
		}
		for _, rejectedDomainUser := range []string{
			"external@partner.com",
			"evil@notgoogle.com",
			"attacker@evil.com@google.com",
		} {
			if w := doAuthJSON(http.MethodPut, "/api/v1/workspaces/"+domainWS.ID.String(), rejectedDomainUser, map[string]interface{}{"description": "External edit"}); w.Code != http.StatusForbidden {
				t.Errorf("expected 403 for %s on *@google.com workspace, got %d", rejectedDomainUser, w.Code)
			}
		}
	})

	t.Run("CreateArtifact returns 404 for unknown workspace UUID and 403 for read-only workspace", func(t *testing.T) {
		nonExistentWS := "99999999-9999-9999-9999-999999999999"
		w404 := doAuthJSON(http.MethodPost, "/api/v1/artifacts", "owner@google.com", map[string]interface{}{
			"title":         "Orphan Artifact",
			"artifact_type": "scorecard",
			"content":       "content",
			"workspace_id":  nonExistentWS,
		})
		if w404.Code != http.StatusNotFound {
			t.Errorf("CreateArtifact with non-existent workspace_id: expected 404, got %d (%s)", w404.Code, w404.Body.String())
		}

		for _, blockedUser := range []string{"outsider@google.com", "enterprise-analyst@google.com"} {
			w403 := doAuthJSON(http.MethodPost, "/api/v1/artifacts", blockedUser, map[string]interface{}{
				"title":         "Unauthorized Artifact",
				"artifact_type": "scorecard",
				"content":       "content",
				"workspace_id":  restrictedWS.ID.String(),
			})
			if w403.Code != http.StatusForbidden {
				t.Errorf("CreateArtifact by %s in restricted workspace: expected 403, got %d", blockedUser, w403.Code)
			}
		}
	})

	t.Run("UpdateArtifact and DeleteArtifact enforce RBAC for workspace-scoped and unscoped artifacts", func(t *testing.T) {
		// 1. Workspace-scoped artifact created by owner
		wArtCreate := doAuthJSON(http.MethodPost, "/api/v1/artifacts", "owner@google.com", map[string]interface{}{
			"title":         "Scoped Scorecard",
			"artifact_type": "scorecard",
			"content":       "initial",
			"workspace_id":  restrictedWS.ID.String(),
		})
		if wArtCreate.Code != http.StatusCreated {
			t.Fatalf("create scoped artifact: expected 201, got %d", wArtCreate.Code)
		}
		var scopedArt db.SavedArtifact
		_ = json.Unmarshal(wArtCreate.Body.Bytes(), &scopedArt)

		for _, blockedUser := range []string{"outsider@google.com", "enterprise-analyst@google.com"} {
			if w := doAuthJSON(http.MethodPut, "/api/v1/artifacts/"+scopedArt.ID.String(), blockedUser, map[string]interface{}{"title": "Tampered"}); w.Code != http.StatusForbidden {
				t.Errorf("UpdateArtifact(scoped) by %s: expected 403, got %d", blockedUser, w.Code)
			}
			if w := doAuthJSON(http.MethodDelete, "/api/v1/artifacts/"+scopedArt.ID.String(), blockedUser, nil); w.Code != http.StatusForbidden {
				t.Errorf("DeleteArtifact(scoped) by %s: expected 403, got %d", blockedUser, w.Code)
			}
		}

		if w := doAuthJSON(http.MethodPut, "/api/v1/artifacts/"+scopedArt.ID.String(), "coeditor@google.com", map[string]interface{}{"title": "Updated by CoEditor"}); w.Code != http.StatusOK {
			t.Errorf("UpdateArtifact(scoped) by coeditor: expected 200, got %d", w.Code)
		}
		if w := doAuthJSON(http.MethodDelete, "/api/v1/artifacts/"+scopedArt.ID.String(), "coeditor@google.com", nil); w.Code != http.StatusNoContent {
			t.Errorf("DeleteArtifact(scoped) by coeditor: expected 204, got %d", w.Code)
		}

		// 2. Unscoped artifact (workspace_id == nil) enforces OwnerEmail
		wUnscopedCreate := doAuthJSON(http.MethodPost, "/api/v1/artifacts", "owner@google.com", map[string]interface{}{
			"title":         "Personal Unscoped Draft",
			"artifact_type": "email_draft",
			"content":       "draft body",
		})
		if wUnscopedCreate.Code != http.StatusCreated {
			t.Fatalf("create unscoped artifact: expected 201, got %d", wUnscopedCreate.Code)
		}
		var unscopedArt db.SavedArtifact
		_ = json.Unmarshal(wUnscopedCreate.Body.Bytes(), &unscopedArt)
		if unscopedArt.OwnerEmail != "owner@google.com" {
			t.Errorf("expected unscoped artifact OwnerEmail owner@google.com, got %q", unscopedArt.OwnerEmail)
		}

		for _, blockedUser := range []string{"coeditor@google.com", "outsider@google.com", "enterprise-analyst@google.com"} {
			if w := doAuthJSON(http.MethodPut, "/api/v1/artifacts/"+unscopedArt.ID.String(), blockedUser, map[string]interface{}{"title": "Stolen"}); w.Code != http.StatusForbidden {
				t.Errorf("UpdateArtifact(unscoped) by %s: expected 403, got %d", blockedUser, w.Code)
			}
			if w := doAuthJSON(http.MethodDelete, "/api/v1/artifacts/"+unscopedArt.ID.String(), blockedUser, nil); w.Code != http.StatusForbidden {
				t.Errorf("DeleteArtifact(unscoped) by %s: expected 403, got %d", blockedUser, w.Code)
			}
		}

		if w := doAuthJSON(http.MethodPut, "/api/v1/artifacts/"+unscopedArt.ID.String(), "owner@google.com", map[string]interface{}{"title": "Owner Updated"}); w.Code != http.StatusOK {
			t.Errorf("UpdateArtifact(unscoped) by owner: expected 200, got %d", w.Code)
		}
		if w := doAuthJSON(http.MethodDelete, "/api/v1/artifacts/"+unscopedArt.ID.String(), "owner@google.com", nil); w.Code != http.StatusNoContent {
			t.Errorf("DeleteArtifact(unscoped) by owner: expected 204, got %d", w.Code)
		}
	})

	t.Run("A2UIHandler.HandleChat skips workspace mutation when caller lacks CanEdit", func(t *testing.T) {
		// Create a fresh phase-1 workspace owned by owner@google.com with coeditor@google.com
		wFresh := doAuthJSON(http.MethodPost, "/api/v1/workspaces", "owner@google.com", map[string]interface{}{
			"name":            "Chat Mutation Guard Workspace",
			"report_type":     "Forrester Wave",
			"co_editors_json": `["coeditor@google.com"]`,
		})
		if wFresh.Code != http.StatusCreated {
			t.Fatalf("create fresh workspace: expected 201, got %d", wFresh.Code)
		}
		var chatWS db.Workspace
		_ = json.Unmarshal(wFresh.Body.Bytes(), &chatWS)
		if chatWS.CurrentPhase != 1 {
			t.Fatalf("expected initial phase 1, got %d", chatWS.CurrentPhase)
		}

		// Non-editor and enterprise-analyst@google.com send Phase 4 action -> chat succeeds, workspace stays at Phase 1
		for _, reader := range []string{"outsider@google.com", "enterprise-analyst@google.com"} {
			wChat := doAuthJSON(http.MethodPost, "/api/v1/a2ui/chat", reader, map[string]interface{}{
				"message":      "Generate RFI responses",
				"action_id":    "generate_rfi_responses",
				"workspace_id": chatWS.ID.String(),
			})
			if wChat.Code != http.StatusOK {
				t.Fatalf("chat by %s: expected 200, got %d (%s)", reader, wChat.Code, wChat.Body.String())
			}

			wCheck := doAuthJSON(http.MethodGet, "/api/v1/workspaces/"+chatWS.ID.String(), "owner@google.com", nil)
			var afterRead db.Workspace
			_ = json.Unmarshal(wCheck.Body.Bytes(), &afterRead)
			if afterRead.CurrentPhase != 1 {
				t.Errorf("read-only user %s mutated workspace CurrentPhase from 1 to %d via HandleChat", reader, afterRead.CurrentPhase)
			}
		}

		// Co-editor sends Phase 4 action -> workspace advances to Phase 4
		wEditChat := doAuthJSON(http.MethodPost, "/api/v1/a2ui/chat", "coeditor@google.com", map[string]interface{}{
			"message":      "Generate RFI responses",
			"action_id":    "generate_rfi_responses",
			"workspace_id": chatWS.ID.String(),
		})
		if wEditChat.Code != http.StatusOK {
			t.Fatalf("chat by coeditor: expected 200, got %d", wEditChat.Code)
		}
		wCheckEdit := doAuthJSON(http.MethodGet, "/api/v1/workspaces/"+chatWS.ID.String(), "owner@google.com", nil)
		var afterEdit db.Workspace
		_ = json.Unmarshal(wCheckEdit.Body.Bytes(), &afterEdit)
		if afterEdit.CurrentPhase != 4 {
			t.Errorf("expected coeditor HandleChat to advance workspace CurrentPhase to 4, got %d", afterEdit.CurrentPhase)
		}
	})

	t.Run("Default Enterprise Workspace grants CanEdit to *@google.com and blocks external/spoofed callers", func(t *testing.T) {
		defaultWSID := "11111111-1111-1111-1111-111111111111"
		for _, googler := range []string{"averyn@google.com", "analyst@google.com"} {
			wGet := doAuthJSON(http.MethodGet, "/api/v1/workspaces/"+defaultWSID, googler, nil)
			if wGet.Code != http.StatusOK {
				t.Fatalf("GET default workspace as %s: expected 200, got %d", googler, wGet.Code)
			}
			var ws db.Workspace
			_ = json.Unmarshal(wGet.Body.Bytes(), &ws)
			if !ws.CanEdit {
				t.Errorf("expected CanEdit=true on Default Enterprise Workspace for %s", googler)
			}
			wPut := doAuthJSON(http.MethodPut, "/api/v1/workspaces/"+defaultWSID, googler, map[string]interface{}{
				"description": "Updated by " + googler,
			})
			if wPut.Code != http.StatusOK {
				t.Errorf("PUT default workspace as %s: expected 200, got %d (%s)", googler, wPut.Code, wPut.Body.String())
			}
		}

		for _, nonGoogler := range []string{"external@partner.com", "nate@averyn.joonix.net", "evil@notgoogle.com", "attacker@evil.com@google.com"} {
			wGet := doAuthJSON(http.MethodGet, "/api/v1/workspaces/"+defaultWSID, nonGoogler, nil)
			if wGet.Code != http.StatusOK {
				t.Fatalf("GET default workspace as %s: expected 200, got %d", nonGoogler, wGet.Code)
			}
			var ws db.Workspace
			_ = json.Unmarshal(wGet.Body.Bytes(), &ws)
			if ws.CanEdit {
				t.Errorf("expected CanEdit=false on Default Enterprise Workspace for %s", nonGoogler)
			}
			wPut := doAuthJSON(http.MethodPut, "/api/v1/workspaces/"+defaultWSID, nonGoogler, map[string]interface{}{
				"description": "Unauthorized edit",
			})
			if wPut.Code != http.StatusForbidden {
				t.Errorf("PUT default workspace as %s: expected 403, got %d", nonGoogler, wPut.Code)
			}
		}
	})

	t.Run("Forwarded X-Conductor-IAP-JWT header passes cryptographic verification and rejects forged tokens", func(t *testing.T) {
		validToken := tokenFor("averyn@google.com")
		reqValid := httptest.NewRequest(http.MethodGet, "/api/v1/auth/me", nil)
		reqValid.Header.Set("X-Conductor-IAP-JWT", validToken)
		wValid := httptest.NewRecorder()
		router.ServeHTTP(wValid, reqValid)
		if wValid.Code != http.StatusOK {
			t.Fatalf("expected 200 for valid forwarded X-Conductor-IAP-JWT, got %d (%s)", wValid.Code, wValid.Body.String())
		}
		if !strings.Contains(wValid.Body.String(), "averyn@google.com") {
			t.Errorf("expected verified email in /api/v1/auth/me response, got %s", wValid.Body.String())
		}

		// Forged/untrusted signature in X-Conductor-IAP-JWT must fail closed with 401
		now := time.Now().Unix()
		forgedToken := mwSignES256(t, keys.untrustedECKey, map[string]interface{}{
			"alg": "ES256",
			"kid": keys.ecKid,
			"typ": "JWT",
		}, map[string]interface{}{
			"iss":   IAPExpectedIssuer,
			"aud":   testMWAudience,
			"sub":   "accounts.google.com:forged",
			"email": "averyn@google.com",
			"iat":   now - 10,
			"exp":   now + 600,
		})
		reqForged := httptest.NewRequest(http.MethodGet, "/api/v1/auth/me", nil)
		reqForged.Header.Set("X-Conductor-IAP-JWT", forgedToken)
		wForged := httptest.NewRecorder()
		router.ServeHTTP(wForged, reqForged)
		if wForged.Code != http.StatusUnauthorized {
			t.Errorf("expected 401 for forged X-Conductor-IAP-JWT, got %d", wForged.Code)
		}
	})
}
