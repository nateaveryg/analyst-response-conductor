package rag

import (
	"crypto/sha256"
	"encoding/binary"
	"math"
	"regexp"
	"strings"
)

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

type EmbeddingService struct {
	Dimensions int
	ModelID    string
}

func NewEmbeddingService() *EmbeddingService {
	return &EmbeddingService{
		Dimensions: 768,
		ModelID:    "gemini-embedding-2",
	}
}

func CosineSimilarity(a, b []float32) float64 {
	if len(a) != len(b) || len(a) == 0 {
		return 0.0
	}
	var dotProduct, normA, normB float64
	for i := range a {
		valA := float64(a[i])
		valB := float64(b[i])
		dotProduct += valA * valB
		normA += valA * valA
		normB += valB * valB
	}
	if normA == 0 || normB == 0 {
		return 0.0
	}
	return dotProduct / (math.Sqrt(normA) * math.Sqrt(normB))
}

// GenerateDeterministicEmbedding produces a normalized 768-d semantic unit vector
// matching the offline gemini-embedding-2 Matryoshka geometry used by the Python backend.
func (s *EmbeddingService) GenerateDeterministicEmbedding(text string) []float32 {
	vec := make([]float32, s.Dimensions)
	if strings.TrimSpace(text) == "" {
		return vec
	}

	tokens := reToken.FindAllString(strings.ToLower(text), -1)
	tokenSet := make(map[string]struct{}, len(tokens))
	for _, t := range tokens {
		tokenSet[t] = struct{}{}
	}

	conceptBand := 160
	if s.Dimensions/4 < conceptBand {
		conceptBand = s.Dimensions / 4
	}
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

	tokSpan := s.Dimensions - conceptBand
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
	if norm > 0 {
		for i := range vec {
			vec[i] = float32(float64(vec[i]) / norm)
		}
	}
	return vec
}
