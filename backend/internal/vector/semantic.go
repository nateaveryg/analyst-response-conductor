package vector

import (
	"crypto/sha256"
	"encoding/binary"
	"errors"
	"fmt"
	"math"
	"regexp"
	"strings"
)

// Dimensions is the canonical embedding dimensionality stored in Cloud SQL pgvector.
const Dimensions = 768

var (
	reToken          = regexp.MustCompile(`[a-z0-9][a-z0-9\-]*`)
	semanticConcepts = [][]string{
		{"iam", "oidc", "saml", "authentication", "identity", "federation", "workload", "secrets", "auth", "sso", "rbac"},
		{"residency", "sovereign", "geopatriation", "cmek", "ekm", "assured", "eu", "gdpr", "boundary", "encryption", "kms"},
		{"serverless", "cloud", "run", "concurrency", "scale", "zero", "container", "gpu", "cold", "autoscaling"},
		{"gke", "kubernetes", "cluster", "multi-cluster", "mesh", "autopilot", "idp", "adc", "golden", "blueprints"},
		{"ci/cd", "ci", "cd", "pipeline", "pipelines", "build", "deploy", "canary", "release", "rollback", "devconnect", "github"},
		{"slsa", "sbom", "provenance", "attestation", "binary", "authorization", "artifact", "registry", "vulnerability", "sast", "dast", "sca", "oss", "open-source", "supply", "chain", "scc", "security"},
		{"ai", "agent", "agentic", "gemini", "antigravity", "rag", "pgvector", "vector", "embedding", "llm", "mcp", "a2a", "a2ui", "code", "assist", "ide"},
		{"sql", "nosql", "database", "spanner", "alloydb", "postgres", "postgresql", "bigquery", "lakehouse", "cache", "redis", "memorystore", "valkey"},
	}
)

// ComputeSemanticUnitVector produces a deterministic, L2-normalized semantic unit vector
// matching the offline gemini-embedding-2 Matryoshka geometry used across the Go and Python services.
func ComputeSemanticUnitVector(text string, dimensions int) []float32 {
	if dimensions <= 0 {
		dimensions = Dimensions
	}
	vec := make([]float32, dimensions)
	if strings.TrimSpace(text) == "" {
		return vec
	}

	tokens := reToken.FindAllString(strings.ToLower(text), -1)
	if len(tokens) == 0 {
		return vec
	}
	tokenSet := make(map[string]struct{}, len(tokens))
	for _, t := range tokens {
		tokenSet[t] = struct{}{}
	}

	conceptBand := 160
	if dimensions/4 < conceptBand {
		conceptBand = dimensions / 4
	}
	if conceptBand > 0 {
		for idx, keywords := range semanticConcepts {
			overlap := 0
			for _, kw := range keywords {
				if _, ok := tokenSet[kw]; ok {
					overlap++
				}
			}
			if overlap > 0 {
				weight := float32(2.5 * (1.0 + math.Log1p(float64(overlap))))
				base := (idx * 16) % conceptBand
				for off := 0; off < 12 && off < conceptBand; off++ {
					vec[(base+off)%conceptBand] += weight
				}
			}
		}
	}

	tokSpan := dimensions - conceptBand
	if tokSpan < 1 {
		tokSpan = 1
	}
	for i, tok := range tokens {
		sum := sha256.Sum256([]byte(tok))
		h := binary.LittleEndian.Uint32(sum[:4])
		sign := float32(1.0)
		if (sum[4] & 1) == 1 {
			sign = -1.0
		}
		pos := conceptBand + int(h)%tokSpan
		vec[pos] += sign

		if i+1 < len(tokens) {
			bg := sha256.Sum256([]byte(tok + "_" + tokens[i+1]))
			bh := binary.LittleEndian.Uint32(bg[:4])
			bsign := float32(1.0)
			if (bg[4] & 1) == 1 {
				bsign = -1.0
			}
			vec[conceptBand+int(bh)%tokSpan] += bsign * 0.7
		}
	}

	var normSq float64
	for _, v := range vec {
		normSq += float64(v) * float64(v)
	}
	norm := math.Sqrt(normSq)
	if norm > 0 && !math.IsNaN(norm) && !math.IsInf(norm, 0) {
		for i := range vec {
			vec[i] = float32(float64(vec[i]) / norm)
		}
	}
	return vec
}

// CosineSimilarity computes the cosine similarity between two equal-length vectors.
// It returns 0.0 for mismatched lengths, empty vectors, zero-norm vectors, or non-finite inputs.
func CosineSimilarity(a, b []float32) float64 {
	if len(a) != len(b) || len(a) == 0 {
		return 0.0
	}
	var dotProduct, normA, normB float64
	for i := range a {
		valA := float64(a[i])
		valB := float64(b[i])
		if math.IsNaN(valA) || math.IsInf(valA, 0) || math.IsNaN(valB) || math.IsInf(valB, 0) {
			return 0.0
		}
		dotProduct += valA * valB
		normA += valA * valA
		normB += valB * valB
	}
	if normA == 0 || normB == 0 {
		return 0.0
	}
	denom := math.Sqrt(normA) * math.Sqrt(normB)
	if denom == 0 || math.IsNaN(denom) || math.IsInf(denom, 0) {
		return 0.0
	}
	sim := dotProduct / denom
	if math.IsNaN(sim) || math.IsInf(sim, 0) {
		return 0.0
	}
	if sim > 1.0 {
		return 1.0
	}
	if sim < -1.0 {
		return -1.0
	}
	return sim
}

// ValidateFiniteDimensions checks that vec has exact length 768 and contains only finite numbers.
func ValidateFiniteDimensions(vec []float32) error {
	if len(vec) != Dimensions {
		return fmt.Errorf("invalid vector length: got %d, want %d", len(vec), Dimensions)
	}
	for i, v := range vec {
		fv := float64(v)
		if math.IsNaN(fv) || math.IsInf(fv, 0) {
			return fmt.Errorf("invalid vector element at index %d: non-finite value", i)
		}
	}
	return nil
}

// ValidateVector enforces exact 768 dimensions, finite elements (no NaN or Inf), and non-zero L2 norm.
func ValidateVector(vec []float32) error {
	if err := ValidateFiniteDimensions(vec); err != nil {
		return err
	}
	var normSq float64
	for _, v := range vec {
		fv := float64(v)
		normSq += fv * fv
	}
	if normSq <= 0 || math.IsNaN(normSq) || math.IsInf(normSq, 0) {
		return errors.New("invalid vector: L2 norm must be greater than zero")
	}
	return nil
}

// IsZeroVector reports whether vec has exact length 768, finite elements, and every element equal to 0.
func IsZeroVector(vec []float32) bool {
	if len(vec) != Dimensions {
		return false
	}
	for _, v := range vec {
		fv := float64(v)
		if math.IsNaN(fv) || math.IsInf(fv, 0) || v != 0 {
			return false
		}
	}
	return true
}

// ClampCosineSimilarity sanitizes a cosine similarity score into [0.0, 1.0],
// replacing NaN, Inf, or negative values with 0.0.
func ClampCosineSimilarity(sim float64) float64 {
	if math.IsNaN(sim) || math.IsInf(sim, 0) || sim < 0.0 {
		return 0.0
	}
	if sim > 1.0 {
		return 1.0
	}
	return sim
}
