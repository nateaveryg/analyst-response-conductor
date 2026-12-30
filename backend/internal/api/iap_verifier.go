package api

import (
	"context"
	"crypto"
	"crypto/ecdh"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rsa"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"math/big"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	// IAPExpectedIssuer is the mandatory JWT issuer for Google Cloud IAP assertions.
	IAPExpectedIssuer = "https://cloud.google.com/iap"

	iapClockSkewSeconds          = 30.0
	jwksFetchTimeout             = 8 * time.Second
	maxJWKSBodyBytes             = 1 << 20 // 1 MiB
	defaultJWKSCacheTTL          = 1 * time.Hour
	minJWKSCacheTTL              = 1 * time.Minute
	maxJWKSCacheTTL              = 6 * time.Hour
	minUnknownKidRefreshInterval = 30 * time.Second
	failedRefreshBackoff         = 30 * time.Second
)

// IAPClaims holds verified identity claims extracted from an x-goog-iap-jwt-assertion token.
type IAPClaims struct {
	Email    string
	Subject  string
	Issuer   string
	Audience string
}

// IAPVerifier cryptographically verifies Google Cloud IAP JWT assertions.
type IAPVerifier interface {
	Verify(ctx context.Context, token string) (*IAPClaims, error)
}

type parsedJWK struct {
	pub crypto.PublicKey
	alg string // optional exact algorithm pinned by JWK ("ES256" or "RS256")
}

type jwtHeader struct {
	Alg string `json:"alg"`
	Kid string `json:"kid"`
	Typ string `json:"typ"`
}

type iapJWTPayload struct {
	Iss   string   `json:"iss"`
	Aud   string   `json:"aud"`
	Sub   string   `json:"sub"`
	Email string   `json:"email"`
	Exp   *float64 `json:"exp"`
	Iat   *float64 `json:"iat"`
	Nbf   *float64 `json:"nbf"`
}

type jwkSetResponse struct {
	Keys []jwkRawKey `json:"keys"`
}

type jwkRawKey struct {
	Kty string `json:"kty"`
	Kid string `json:"kid"`
	Alg string `json:"alg"`
	Use string `json:"use"`
	Crv string `json:"crv"`
	X   string `json:"x"`
	Y   string `json:"y"`
	N   string `json:"n"`
	E   string `json:"e"`
}

type keyLookupFunc func(ctx context.Context, kid string) (parsedJWK, error)

type baseIAPVerifier struct {
	audiences map[string]struct{}
	lookupKey keyLookupFunc
	now       func() time.Time
}

func buildAudienceSet(audiences []string) map[string]struct{} {
	set := make(map[string]struct{}, len(audiences))
	for _, aud := range audiences {
		trimmed := strings.TrimSpace(aud)
		if trimmed != "" {
			set[trimmed] = struct{}{}
		}
	}
	return set
}

func (b *baseIAPVerifier) verifyToken(ctx context.Context, token string) (*IAPClaims, error) {
	if len(b.audiences) == 0 {
		return nil, errors.New("IAP audience allowlist is empty")
	}

	if token == "" || strings.Count(token, ".") != 2 {
		return nil, errors.New("malformed JWT structure")
	}
	parts := strings.Split(token, ".")
	if len(parts) != 3 || parts[0] == "" || parts[1] == "" || parts[2] == "" {
		return nil, errors.New("JWT must contain exactly three non-empty segments")
	}

	headerBytes, err := base64.RawURLEncoding.Strict().DecodeString(parts[0])
	if err != nil {
		return nil, fmt.Errorf("invalid JWT header encoding: %w", err)
	}
	var hdr jwtHeader
	if err := json.Unmarshal(headerBytes, &hdr); err != nil {
		return nil, fmt.Errorf("invalid JWT header JSON: %w", err)
	}

	if hdr.Alg != "ES256" && hdr.Alg != "RS256" {
		return nil, fmt.Errorf("unsupported JWT algorithm %q", hdr.Alg)
	}
	if strings.TrimSpace(hdr.Kid) == "" {
		return nil, errors.New("missing JWT key id (kid)")
	}

	sigBytes, err := base64.RawURLEncoding.Strict().DecodeString(parts[2])
	if err != nil {
		return nil, fmt.Errorf("invalid JWT signature encoding: %w", err)
	}
	if len(sigBytes) == 0 {
		return nil, errors.New("empty JWT signature")
	}

	key, err := b.lookupKey(ctx, hdr.Kid)
	if err != nil {
		return nil, err
	}
	if key.alg != "" && key.alg != hdr.Alg {
		return nil, fmt.Errorf("JWK alg %q does not match JWT header alg %q", key.alg, hdr.Alg)
	}

	signingInput := parts[0] + "." + parts[1]
	digest := sha256.Sum256([]byte(signingInput))

	switch hdr.Alg {
	case "ES256":
		ecPub, ok := key.pub.(*ecdsa.PublicKey)
		if !ok || ecPub == nil || ecPub.Curve != elliptic.P256() {
			return nil, errors.New("key is not a valid P-256 ECDSA public key for ES256")
		}
		if len(sigBytes) != 64 {
			return nil, fmt.Errorf("invalid ES256 signature length %d (expected 64)", len(sigBytes))
		}
		r := new(big.Int).SetBytes(sigBytes[:32])
		s := new(big.Int).SetBytes(sigBytes[32:])
		if r.Sign() <= 0 || s.Sign() <= 0 {
			return nil, errors.New("invalid ES256 signature scalars")
		}
		if !ecdsa.Verify(ecPub, digest[:], r, s) {
			return nil, errors.New("ES256 signature verification failed")
		}
	case "RS256":
		rsaPub, ok := key.pub.(*rsa.PublicKey)
		if !ok || rsaPub == nil {
			return nil, errors.New("key is not a valid RSA public key for RS256")
		}
		if err := rsa.VerifyPKCS1v15(rsaPub, crypto.SHA256, digest[:], sigBytes); err != nil {
			return nil, fmt.Errorf("RS256 signature verification failed: %w", err)
		}
	default:
		return nil, fmt.Errorf("unsupported JWT algorithm %q", hdr.Alg)
	}

	payloadBytes, err := base64.RawURLEncoding.Strict().DecodeString(parts[1])
	if err != nil {
		return nil, fmt.Errorf("invalid JWT payload encoding: %w", err)
	}
	var payload iapJWTPayload
	if err := json.Unmarshal(payloadBytes, &payload); err != nil {
		return nil, fmt.Errorf("invalid JWT payload JSON: %w", err)
	}

	if payload.Iss != IAPExpectedIssuer {
		return nil, fmt.Errorf("invalid JWT issuer %q", payload.Iss)
	}
	if _, ok := b.audiences[payload.Aud]; !ok {
		return nil, fmt.Errorf("invalid JWT audience %q", payload.Aud)
	}

	if payload.Exp == nil || math.IsNaN(*payload.Exp) || math.IsInf(*payload.Exp, 0) {
		return nil, errors.New("missing or invalid exp claim")
	}
	if payload.Iat == nil || math.IsNaN(*payload.Iat) || math.IsInf(*payload.Iat, 0) {
		return nil, errors.New("missing or invalid iat claim")
	}
	if *payload.Exp <= *payload.Iat {
		return nil, errors.New("exp claim must be greater than iat claim")
	}

	nowSec := float64(b.now().UnixNano()) / 1e9
	if nowSec > *payload.Exp+iapClockSkewSeconds {
		return nil, errors.New("JWT token is expired")
	}
	if *payload.Iat > nowSec+iapClockSkewSeconds {
		return nil, errors.New("JWT iat claim is in the future")
	}
	if payload.Nbf != nil {
		if math.IsNaN(*payload.Nbf) || math.IsInf(*payload.Nbf, 0) {
			return nil, errors.New("invalid nbf claim")
		}
		if nowSec+iapClockSkewSeconds < *payload.Nbf {
			return nil, errors.New("JWT token is not yet valid (nbf)")
		}
	}

	email := strings.TrimSpace(payload.Email)
	if email == "" {
		return nil, errors.New("missing or empty email claim")
	}

	return &IAPClaims{
		Email:    email,
		Subject:  strings.TrimSpace(payload.Sub),
		Issuer:   payload.Iss,
		Audience: payload.Aud,
	}, nil
}

func validateStaticPublicKey(pub crypto.PublicKey) (parsedJWK, error) {
	switch k := pub.(type) {
	case *ecdsa.PublicKey:
		if k == nil || k.Curve != elliptic.P256() || k.X == nil || k.Y == nil {
			return parsedJWK{}, errors.New("invalid ECDSA public key")
		}
		if k.X.Sign() < 0 || k.Y.Sign() < 0 || (k.X.Sign() == 0 && k.Y.Sign() == 0) {
			return parsedJWK{}, errors.New("invalid ECDSA point coordinates")
		}
		if len(k.X.Bytes()) > 32 || len(k.Y.Bytes()) > 32 {
			return parsedJWK{}, errors.New("ECDSA coordinates exceed P-256 size")
		}
		uncompressed := make([]byte, 65)
		uncompressed[0] = 0x04
		k.X.FillBytes(uncompressed[1:33])
		k.Y.FillBytes(uncompressed[33:65])
		if _, err := ecdh.P256().NewPublicKey(uncompressed); err != nil {
			return parsedJWK{}, fmt.Errorf("invalid P-256 public key: %w", err)
		}
		if !elliptic.P256().IsOnCurve(k.X, k.Y) {
			return parsedJWK{}, errors.New("ECDSA point is not on P-256 curve")
		}
		return parsedJWK{pub: k}, nil

	case *rsa.PublicKey:
		if k == nil || k.N == nil || k.N.Sign() <= 0 || k.N.BitLen() < 2048 {
			return parsedJWK{}, errors.New("RSA modulus must be positive and at least 2048 bits")
		}
		if k.E < 3 || k.E > math.MaxInt32 || k.E%2 == 0 {
			return parsedJWK{}, errors.New("invalid RSA public exponent")
		}
		return parsedJWK{pub: k}, nil

	default:
		return parsedJWK{}, errors.New("unsupported public key type")
	}
}

func parseJWKRawKey(raw jwkRawKey) (parsedJWK, error) {
	if raw.Use != "" && raw.Use != "sig" {
		return parsedJWK{}, fmt.Errorf("unsupported JWK use %q", raw.Use)
	}

	switch raw.Kty {
	case "EC":
		if raw.Crv != "P-256" {
			return parsedJWK{}, fmt.Errorf("unsupported EC curve %q", raw.Crv)
		}
		if raw.Alg != "" && raw.Alg != "ES256" {
			return parsedJWK{}, fmt.Errorf("incompatible JWK alg %q for EC P-256", raw.Alg)
		}
		xBytes, err := base64.RawURLEncoding.Strict().DecodeString(raw.X)
		if err != nil || len(xBytes) != 32 {
			return parsedJWK{}, errors.New("invalid JWK EC x coordinate (must be exact 32 bytes)")
		}
		yBytes, err := base64.RawURLEncoding.Strict().DecodeString(raw.Y)
		if err != nil || len(yBytes) != 32 {
			return parsedJWK{}, errors.New("invalid JWK EC y coordinate (must be exact 32 bytes)")
		}

		uncompressed := make([]byte, 65)
		uncompressed[0] = 0x04
		copy(uncompressed[1:33], xBytes)
		copy(uncompressed[33:65], yBytes)
		if _, err := ecdh.P256().NewPublicKey(uncompressed); err != nil {
			return parsedJWK{}, fmt.Errorf("invalid P-256 JWK point: %w", err)
		}

		x := new(big.Int).SetBytes(xBytes)
		y := new(big.Int).SetBytes(yBytes)
		if (x.Sign() == 0 && y.Sign() == 0) || !elliptic.P256().IsOnCurve(x, y) {
			return parsedJWK{}, errors.New("JWK EC point is identity or off P-256 curve")
		}

		return parsedJWK{
			pub: &ecdsa.PublicKey{
				Curve: elliptic.P256(),
				X:     x,
				Y:     y,
			},
			alg: raw.Alg,
		}, nil

	case "RSA":
		if raw.Alg != "" && raw.Alg != "RS256" {
			return parsedJWK{}, fmt.Errorf("incompatible JWK alg %q for RSA", raw.Alg)
		}
		nBytes, err := base64.RawURLEncoding.Strict().DecodeString(raw.N)
		if err != nil || len(nBytes) == 0 {
			return parsedJWK{}, errors.New("invalid JWK RSA modulus n")
		}
		eBytes, err := base64.RawURLEncoding.Strict().DecodeString(raw.E)
		if err != nil || len(eBytes) == 0 {
			return parsedJWK{}, errors.New("invalid JWK RSA exponent e")
		}
		n := new(big.Int).SetBytes(nBytes)
		if n.BitLen() < 2048 {
			return parsedJWK{}, fmt.Errorf("RSA key modulus too small: %d bits", n.BitLen())
		}
		eBig := new(big.Int).SetBytes(eBytes)
		if !eBig.IsInt64() {
			return parsedJWK{}, errors.New("RSA exponent overflows int64")
		}
		eVal := eBig.Int64()
		if eVal < 3 || eVal > math.MaxInt32 || eVal%2 == 0 {
			return parsedJWK{}, fmt.Errorf("invalid RSA exponent %d", eVal)
		}
		return parsedJWK{
			pub: &rsa.PublicKey{
				N: n,
				E: int(eVal),
			},
			alg: raw.Alg,
		}, nil

	default:
		return parsedJWK{}, fmt.Errorf("unsupported JWK key type %q", raw.Kty)
	}
}

func parseCacheControlTTL(header string) time.Duration {
	if strings.TrimSpace(header) == "" {
		return defaultJWKSCacheTTL
	}
	for _, directive := range strings.Split(header, ",") {
		d := strings.TrimSpace(directive)
		if len(d) >= len("max-age=") && strings.EqualFold(d[:len("max-age=")], "max-age=") {
			valStr := strings.TrimSpace(d[len("max-age="):])
			valStr = strings.Trim(valStr, "\"")
			secs, err := strconv.ParseInt(valStr, 10, 64)
			if err != nil || secs < 0 {
				return defaultJWKSCacheTTL
			}
			// Guard against time.Duration int64 nanosecond overflow before multiplying.
			maxSecs := int64(maxJWKSCacheTTL / time.Second)
			if secs >= maxSecs {
				return maxJWKSCacheTTL
			}
			ttl := time.Duration(secs) * time.Second
			if ttl < minJWKSCacheTTL {
				return minJWKSCacheTTL
			}
			return ttl
		}
	}
	return defaultJWKSCacheTTL
}

// staticKeyIAPVerifier verifies IAP JWTs against a fixed in-memory key map.
type staticKeyIAPVerifier struct {
	base baseIAPVerifier
	keys map[string]parsedJWK
}

// NewStaticKeyIAPVerifier creates an IAPVerifier backed by static public keys keyed by kid.
func NewStaticKeyIAPVerifier(keys map[string]crypto.PublicKey, audiences []string) IAPVerifier {
	copied := make(map[string]parsedJWK, len(keys))
	for kid, pub := range keys {
		if strings.TrimSpace(kid) == "" || pub == nil {
			continue
		}
		if validated, err := validateStaticPublicKey(pub); err == nil {
			copied[kid] = validated
		}
	}
	v := &staticKeyIAPVerifier{
		keys: copied,
	}
	v.base = baseIAPVerifier{
		audiences: buildAudienceSet(audiences),
		lookupKey: v.lookupKey,
		now:       time.Now,
	}
	return v
}

func (v *staticKeyIAPVerifier) lookupKey(_ context.Context, kid string) (parsedJWK, error) {
	key, ok := v.keys[kid]
	if !ok {
		return parsedJWK{}, fmt.Errorf("unknown IAP key id %q", kid)
	}
	return key, nil
}

func (v *staticKeyIAPVerifier) Verify(ctx context.Context, token string) (*IAPClaims, error) {
	return v.base.verifyToken(ctx, token)
}

// jwksIAPVerifier verifies IAP JWTs against a cached remote JWK Set.
type jwksIAPVerifier struct {
	base       baseIAPVerifier
	jwksURL    string
	httpClient *http.Client

	mu                 sync.RWMutex
	keys               map[string]parsedJWK
	expiresAt          time.Time
	lastUnknownRefresh time.Time
	lastFailedRefresh  time.Time

	refreshMu sync.Mutex
}

// NewJWKSIAPVerifier creates an IAPVerifier that fetches and caches Google IAP public JWKs.
func NewJWKSIAPVerifier(jwksURL string, audiences []string, httpClient *http.Client) IAPVerifier {
	client := httpClient
	if client == nil {
		client = &http.Client{Timeout: jwksFetchTimeout}
	}
	v := &jwksIAPVerifier{
		jwksURL:    strings.TrimSpace(jwksURL),
		httpClient: client,
		keys:       make(map[string]parsedJWK),
	}
	v.base = baseIAPVerifier{
		audiences: buildAudienceSet(audiences),
		lookupKey: v.lookupKey,
		now:       time.Now,
	}
	return v
}

func (v *jwksIAPVerifier) Verify(ctx context.Context, token string) (*IAPClaims, error) {
	return v.base.verifyToken(ctx, token)
}

func (v *jwksIAPVerifier) lookupKey(ctx context.Context, kid string) (parsedJWK, error) {
	now := v.base.now()

	// Fast path: read-lock lookup on valid cached keys (or preserved cache during failure backoff).
	v.mu.RLock()
	key, found := v.keys[kid]
	expired := len(v.keys) == 0 || !now.Before(v.expiresAt)
	inFailureBackoff := len(v.keys) > 0 && !v.lastFailedRefresh.IsZero() && now.Sub(v.lastFailedRefresh) < failedRefreshBackoff
	v.mu.RUnlock()

	if found && (!expired || inFailureBackoff) {
		return key, nil
	}

	// Slow path: serialize network refresh without holding v.mu across I/O.
	v.refreshMu.Lock()
	defer v.refreshMu.Unlock()

	now = v.base.now()
	v.mu.RLock()
	key, found = v.keys[kid]
	expired = len(v.keys) == 0 || !now.Before(v.expiresAt)
	lastUnknown := v.lastUnknownRefresh
	inFailureBackoff = len(v.keys) > 0 && !v.lastFailedRefresh.IsZero() && now.Sub(v.lastFailedRefresh) < failedRefreshBackoff
	v.mu.RUnlock()

	if found && (!expired || inFailureBackoff) {
		return key, nil
	}

	unknownKidTriggered := false
	if !expired {
		// Cache is fresh and populated, but kid is unknown: rate-limit refresh to >= 30s.
		if !lastUnknown.IsZero() && now.Sub(lastUnknown) < minUnknownKidRefreshInterval {
			return parsedJWK{}, fmt.Errorf("unknown IAP key id %q", kid)
		}
		unknownKidTriggered = true
	} else if inFailureBackoff {
		// Stale cache refresh recently failed; avoid repeated timeout serialization during backoff.
		return parsedJWK{}, fmt.Errorf("unknown IAP key id %q", kid)
	}

	newKeys, ttl, fetchErr := v.fetchJWKS(ctx)

	v.mu.Lock()
	defer v.mu.Unlock()

	nowAfter := v.base.now()
	if fetchErr != nil {
		// Never clobber valid cached keys when refresh fails.
		if len(v.keys) > 0 {
			v.lastFailedRefresh = nowAfter
		}
		if unknownKidTriggered {
			v.lastUnknownRefresh = nowAfter
		}
		if existing, ok := v.keys[kid]; ok {
			return existing, nil
		}
		return parsedJWK{}, fetchErr
	}

	v.keys = newKeys
	v.expiresAt = nowAfter.Add(ttl)
	v.lastFailedRefresh = time.Time{}

	key, found = v.keys[kid]
	if unknownKidTriggered || !found {
		v.lastUnknownRefresh = nowAfter
	}
	if !found {
		return parsedJWK{}, fmt.Errorf("unknown IAP key id %q", kid)
	}
	return key, nil
}

func (v *jwksIAPVerifier) fetchJWKS(ctx context.Context) (map[string]parsedJWK, time.Duration, error) {
	if v.jwksURL == "" {
		return nil, 0, errors.New("JWKS URL is empty")
	}
	if ctx == nil {
		ctx = context.Background()
	}
	reqCtx, cancel := context.WithTimeout(ctx, jwksFetchTimeout)
	defer cancel()

	req, err := http.NewRequestWithContext(reqCtx, http.MethodGet, v.jwksURL, nil)
	if err != nil {
		return nil, 0, fmt.Errorf("failed to construct JWKS request: %w", err)
	}
	req.Header.Set("Accept", "application/json")

	resp, err := v.httpClient.Do(req)
	if err != nil {
		return nil, 0, fmt.Errorf("JWKS fetch failed: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		_, _ = io.Copy(io.Discard, io.LimitReader(resp.Body, 4096))
		return nil, 0, fmt.Errorf("JWKS endpoint returned HTTP %d", resp.StatusCode)
	}

	body, err := io.ReadAll(io.LimitReader(resp.Body, maxJWKSBodyBytes+1))
	if err != nil {
		return nil, 0, fmt.Errorf("failed to read JWKS response body: %w", err)
	}
	if len(body) > maxJWKSBodyBytes {
		return nil, 0, errors.New("JWKS response exceeds 1 MiB limit")
	}

	var set jwkSetResponse
	if err := json.Unmarshal(body, &set); err != nil {
		return nil, 0, fmt.Errorf("invalid JWKS JSON: %w", err)
	}

	parsed := make(map[string]parsedJWK, len(set.Keys))
	for _, raw := range set.Keys {
		kid := raw.Kid
		if strings.TrimSpace(kid) == "" {
			continue
		}
		key, parseErr := parseJWKRawKey(raw)
		if parseErr != nil {
			continue
		}
		parsed[kid] = key
	}

	if len(parsed) == 0 {
		return nil, 0, errors.New("JWKS contained no valid signing keys")
	}

	ttl := parseCacheControlTTL(resp.Header.Get("Cache-Control"))
	return parsed, ttl, nil
}
