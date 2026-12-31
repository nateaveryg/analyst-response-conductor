package rag

import (
	"context"
	"errors"
	"fmt"
	"strings"

	sdk "google.golang.org/genai"

	internalgenai "github.com/google/rficonductorv2/backend/internal/genai"
	"github.com/google/rficonductorv2/backend/internal/vector"
)

const DefaultEmbeddingModel = "gemini-embedding-2"

type EmbeddingService struct {
	Dimensions  int
	ModelID     string
	genaiClient internalgenai.Client
}

func NewEmbeddingService() *EmbeddingService {
	return &EmbeddingService{
		Dimensions: vector.Dimensions,
		ModelID:    DefaultEmbeddingModel,
	}
}

// NewEmbeddingServiceWithGenAI wires a live Vertex AI genai.Client for gemini-embedding-2
// while preserving deterministic semantic fallback when client is nil.
func NewEmbeddingServiceWithGenAI(client internalgenai.Client, modelID string) *EmbeddingService {
	trimmedModel := strings.TrimSpace(modelID)
	if trimmedModel == "" {
		trimmedModel = DefaultEmbeddingModel
	}
	return &EmbeddingService{
		Dimensions:  vector.Dimensions,
		ModelID:     trimmedModel,
		genaiClient: client,
	}
}

func CosineSimilarity(a, b []float32) float64 {
	return vector.CosineSimilarity(a, b)
}

// GenerateDeterministicEmbedding produces a normalized 768-d semantic unit vector
// using the single shared vector geometry across Cloud SQL seeding and RAG search.
func (s *EmbeddingService) GenerateDeterministicEmbedding(text string) []float32 {
	dims := vector.Dimensions
	if s != nil && s.Dimensions > 0 {
		dims = s.Dimensions
	}
	return vector.ComputeSemanticUnitVector(text, dims)
}

// Embed generates a 768-d embedding for text. When a live Vertex AI genaiClient is
// configured, it invokes single-content EmbedContent on gemini-embedding-2 with
// OutputDimensionality=768 and strict vector validation; otherwise it uses the
// shared deterministic semantic fallback.
func (s *EmbeddingService) Embed(ctx context.Context, text, taskType string) ([]float32, error) {
	if err := ctx.Err(); err != nil {
		return nil, err
	}

	dims := vector.Dimensions
	if s != nil && s.Dimensions > 0 {
		dims = s.Dimensions
	}
	trimmed := strings.TrimSpace(text)
	if trimmed == "" {
		return make([]float32, dims), nil
	}

	if s == nil || s.genaiClient == nil {
		return s.GenerateDeterministicEmbedding(trimmed), nil
	}

	modelID := strings.TrimSpace(s.ModelID)
	if modelID == "" {
		modelID = DefaultEmbeddingModel
	}

	// Vertex AI gemini-embedding-2 EmbedContent requires exactly one Content item per call.
	contents := sdk.Text(trimmed)
	if len(contents) != 1 {
		return nil, fmt.Errorf("embed content requires exactly 1 content entry, got %d", len(contents))
	}

	outDim := int32(dims)
	cfg := &sdk.EmbedContentConfig{
		OutputDimensionality: &outDim,
	}
	if tt := strings.TrimSpace(taskType); tt != "" {
		cfg.TaskType = tt
	}

	resp, err := s.genaiClient.EmbedContent(ctx, modelID, contents, cfg)
	if err != nil {
		return nil, fmt.Errorf("vertex AI EmbedContent failed for model %q: %w", modelID, err)
	}
	if resp == nil || len(resp.Embeddings) == 0 || resp.Embeddings[0] == nil {
		return nil, errors.New("vertex AI EmbedContent returned empty embeddings response")
	}

	values := resp.Embeddings[0].Values
	if len(values) != dims {
		return nil, fmt.Errorf("vertex AI EmbedContent returned %d dimensions, want %d", len(values), dims)
	}
	if err := vector.ValidateVector(values); err != nil {
		return nil, fmt.Errorf("vertex AI EmbedContent returned invalid vector: %w", err)
	}

	out := make([]float32, len(values))
	copy(out, values)
	return out, nil
}
