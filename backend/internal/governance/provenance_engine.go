package governance

import (
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/google/uuid"

	"github.com/google/rficonductorv2/backend/internal/db"
)

// ErrProvenanceNotFound is returned when no cryptographic provenance record exists for an identifier.
var ErrProvenanceNotFound = errors.New("cryptographic provenance record not found")

type ProvenanceEngine struct {
	secretKey string
	repo      *db.Repository
}

func NewProvenanceEngine(secretKey string) *ProvenanceEngine {
	key := normalizeProvenanceSecret(secretKey)
	repo := db.NewRepository(&db.Database{Pool: nil})
	_ = repo.EnsureDefaultSeeds(context.Background(), key)
	return NewProvenanceEngineWithRepository(key, repo)
}

// NewProvenanceEngineWithRepository constructs a ProvenanceEngine backed by Cloud SQL
// via *db.Repository (or an isolated offline repository when repo is nil).
func NewProvenanceEngineWithRepository(secretKey string, repo *db.Repository) *ProvenanceEngine {
	key := normalizeProvenanceSecret(secretKey)
	if repo == nil {
		repo = db.NewRepository(&db.Database{Pool: nil})
		_ = repo.EnsureDefaultSeeds(context.Background(), key)
	}
	return &ProvenanceEngine{
		secretKey: key,
		repo:      repo,
	}
}

func normalizeProvenanceSecret(secretKey string) string {
	if strings.TrimSpace(secretKey) == "" {
		return db.DefaultProvenanceSecret
	}
	return secretKey
}

func (p *ProvenanceEngine) StampProvenanceContext(
	ctx context.Context,
	responseID string,
	modelVersion string,
	systemPrompt string,
	chunks []GroundingChunk,
	groundingScore float64,
	modelArmorPassed bool,
) (*CryptographicProvenance, error) {
	model := strings.TrimSpace(modelVersion)
	if model == "" {
		model = DefaultProvenanceModel
	}

	promptHash := sha256.Sum256([]byte(systemPrompt))
	promptHashHex := hex.EncodeToString(promptHash[:])

	provID := "prov-" + uuid.New().String()
	// Truncate to UTC seconds before signing and persistence so HMAC verification
	// stays deterministic across PostgreSQL TIMESTAMPTZ round-trips and restarts.
	now := time.Now().UTC().Truncate(time.Second)

	sigToken := db.ComputeProvenanceSignature(
		p.secretKey,
		provID,
		responseID,
		model,
		promptHashHex,
		groundingScore,
		modelArmorPassed,
		now,
	)

	dbChunks := make([]db.ProvenanceGroundingChunk, 0, len(chunks))
	for _, ch := range chunks {
		dbChunks = append(dbChunks, db.ProvenanceGroundingChunk{
			SourceRfiTitle:   ch.SourceRfiTitle,
			SheetTabName:     ch.SheetTabName,
			RowIndex:         ch.RowIndex,
			CosineSimilarity: ch.CosineSimilarity,
			Excerpt:          ch.Excerpt,
		})
	}

	dbRec := &db.ProvenanceRecord{
		ProvenanceID:             provID,
		ResponseID:               responseID,
		ModelVersion:             model,
		SystemPromptSHA256:       promptHashHex,
		SourceChunks:             dbChunks,
		GroundingConfidenceScore: groundingScore,
		ModelArmorPassed:         modelArmorPassed,
		GeneratedAt:              now,
		SignatureToken:           sigToken,
	}

	saved, err := p.repo.SaveProvenance(ctx, dbRec)
	if err != nil {
		return nil, err
	}
	return provenanceFromDB(saved), nil
}

// StampProvenance preserves backward-compatible non-context signing for callers and tests.
func (p *ProvenanceEngine) StampProvenance(
	responseID string,
	modelVersion string,
	systemPrompt string,
	chunks []GroundingChunk,
	groundingScore float64,
	modelArmorPassed bool,
) *CryptographicProvenance {
	rec, err := p.StampProvenanceContext(
		context.Background(),
		responseID,
		modelVersion,
		systemPrompt,
		chunks,
		groundingScore,
		modelArmorPassed,
	)
	if err == nil && rec != nil {
		return rec
	}

	model := strings.TrimSpace(modelVersion)
	if model == "" {
		model = DefaultProvenanceModel
	}
	promptHash := sha256.Sum256([]byte(systemPrompt))
	promptHashHex := hex.EncodeToString(promptHash[:])
	provID := "prov-" + uuid.New().String()
	now := time.Now().UTC().Truncate(time.Second)
	sigToken := db.ComputeProvenanceSignature(
		p.secretKey,
		provID,
		responseID,
		model,
		promptHashHex,
		groundingScore,
		modelArmorPassed,
		now,
	)
	outChunks := make([]GroundingChunk, len(chunks))
	copy(outChunks, chunks)
	return &CryptographicProvenance{
		ProvenanceID:             provID,
		ResponseID:               responseID,
		ModelVersion:             model,
		SystemPromptSHA256:       promptHashHex,
		SourceChunks:             outChunks,
		GroundingConfidenceScore: groundingScore,
		ModelArmorPassed:         modelArmorPassed,
		GeneratedAt:              now,
		SignatureToken:           sigToken,
	}
}

// GetProvenanceContext is strictly read-only: it looks up an existing provenance record by
// provenance_id or response_id and returns ErrProvenanceNotFound when absent.
func (p *ProvenanceEngine) GetProvenanceContext(ctx context.Context, provID string) (*CryptographicProvenance, error) {
	trimmed := strings.TrimSpace(provID)
	if trimmed == "" {
		return nil, fmt.Errorf("%w: empty provenance identifier", ErrProvenanceNotFound)
	}

	dbRec, err := p.repo.GetProvenance(ctx, trimmed)
	if err != nil {
		return nil, err
	}
	if dbRec == nil {
		return nil, fmt.Errorf("%w: [%s]", ErrProvenanceNotFound, trimmed)
	}
	return provenanceFromDB(dbRec), nil
}

// GetProvenance preserves backward-compatible non-context read-only lookup for callers and tests.
func (p *ProvenanceEngine) GetProvenance(provID string) (*CryptographicProvenance, error) {
	return p.GetProvenanceContext(context.Background(), provID)
}

func (p *ProvenanceEngine) VerifySignature(rec *CryptographicProvenance) bool {
	if rec == nil {
		return false
	}
	expectedSig := db.ComputeProvenanceSignature(
		p.secretKey,
		rec.ProvenanceID,
		rec.ResponseID,
		rec.ModelVersion,
		rec.SystemPromptSHA256,
		rec.GroundingConfidenceScore,
		rec.ModelArmorPassed,
		rec.GeneratedAt,
	)
	return hmac.Equal([]byte(rec.SignatureToken), []byte(expectedSig))
}

func provenanceFromDB(rec *db.ProvenanceRecord) *CryptographicProvenance {
	if rec == nil {
		return nil
	}
	chunks := make([]GroundingChunk, 0, len(rec.SourceChunks))
	for _, ch := range rec.SourceChunks {
		chunks = append(chunks, GroundingChunk{
			SourceRfiTitle:   ch.SourceRfiTitle,
			SheetTabName:     ch.SheetTabName,
			RowIndex:         ch.RowIndex,
			CosineSimilarity: ch.CosineSimilarity,
			Excerpt:          ch.Excerpt,
		})
	}
	return &CryptographicProvenance{
		ProvenanceID:             rec.ProvenanceID,
		ResponseID:               rec.ResponseID,
		ModelVersion:             rec.ModelVersion,
		SystemPromptSHA256:       rec.SystemPromptSHA256,
		SourceChunks:             chunks,
		GroundingConfidenceScore: rec.GroundingConfidenceScore,
		ModelArmorPassed:         rec.ModelArmorPassed,
		GeneratedAt:              rec.GeneratedAt.UTC().Truncate(time.Second),
		SignatureToken:           rec.SignatureToken,
	}
}
