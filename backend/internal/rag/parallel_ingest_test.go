package rag

import (
	"context"
	"errors"
	"math"
	"strings"
	"sync"
	"testing"
	"unicode/utf8"

	"github.com/google/uuid"
	sdk "google.golang.org/genai"

	"github.com/google/rficonductorv2/backend/internal/db"
	"github.com/google/rficonductorv2/backend/internal/vector"
)

func TestParallelSpreadsheetIngestionConcurrency(t *testing.T) {
	ragSvc := NewRAGService()
	ctx := context.Background()

	progress, err := ragSvc.IngestSpreadsheetParallel(ctx, "DevSecOps Platforms, 2026", "ws-1", 4)
	if err != nil {
		t.Fatalf("unexpected error during parallel ingestion: %v", err)
	}

	if progress.TotalTabs != 4 {
		t.Errorf("expected 4 tabs, got %d", progress.TotalTabs)
	}
	if progress.TotalQuestions <= 0 {
		t.Errorf("expected questions > 0, got %d", progress.TotalQuestions)
	}
	if progress.AverageGrounding < 90.0 {
		t.Errorf("expected average grounding >= 90.0, got %.2f", progress.AverageGrounding)
	}
}

func TestConcurrentGoroutineRaceSafety(t *testing.T) {
	ragSvc := NewRAGService()
	ctx := context.Background()
	var wg sync.WaitGroup

	numWorkers := 20
	for i := 0; i < numWorkers; i++ {
		wg.Add(1)
		go func(id int) {
			defer wg.Done()
			_, err := ragSvc.IngestSpreadsheetParallel(ctx, "Universal RFI Sheet", "ws-race-test", 8)
			if err != nil {
				t.Errorf("worker %d failed: %v", id, err)
			}
		}(i)
	}
	wg.Wait()
}

func BenchmarkMultiTabSpreadsheetIngestion(b *testing.B) {
	ragSvc := NewRAGService()
	ctx := context.Background()

	b.ResetTimer()
	b.ReportAllocs()

	for i := 0; i < b.N; i++ {
		_, err := ragSvc.IngestSpreadsheetParallel(ctx, "Gartner CNAP Multi-Tab Spreadsheet", "bench-ws", 8)
		if err != nil {
			b.Fatalf("benchmark failed: %v", err)
		}
	}
}

type recordedEmbedCall struct {
	model      string
	contentLen int
	taskType   string
	outputDim  int32
}

type mockEmbeddingGenAIClient struct {
	mu           sync.Mutex
	calls        []recordedEmbedCall
	returnValues []float32
	returnErr    error
}

func (m *mockEmbeddingGenAIClient) GenerateContent(
	_ context.Context,
	_ string,
	_ []*sdk.Content,
	_ *sdk.GenerateContentConfig,
) (*sdk.GenerateContentResponse, error) {
	return nil, errors.New("GenerateContent not expected in EmbeddingService")
}

func (m *mockEmbeddingGenAIClient) EmbedContent(
	_ context.Context,
	model string,
	contents []*sdk.Content,
	cfg *sdk.EmbedContentConfig,
) (*sdk.EmbedContentResponse, error) {
	var dim int32
	var taskType string
	if cfg != nil {
		taskType = cfg.TaskType
		if cfg.OutputDimensionality != nil {
			dim = *cfg.OutputDimensionality
		}
	}
	m.mu.Lock()
	m.calls = append(m.calls, recordedEmbedCall{
		model:      model,
		contentLen: len(contents),
		taskType:   taskType,
		outputDim:  dim,
	})
	m.mu.Unlock()

	if m.returnErr != nil {
		return nil, m.returnErr
	}
	var vals []float32
	if m.returnValues != nil {
		vals = append([]float32(nil), m.returnValues...)
	} else {
		var text string
		if len(contents) > 0 && contents[0] != nil && len(contents[0].Parts) > 0 && contents[0].Parts[0] != nil {
			text = contents[0].Parts[0].Text
		}
		vals = vector.ComputeSemanticUnitVector(text, vector.Dimensions)
	}
	return &sdk.EmbedContentResponse{
		Embeddings: []*sdk.ContentEmbedding{{Values: vals}},
	}, nil
}

type mockRagStore struct {
	mu                  sync.Mutex
	upsertedChunks      []*db.RagDocumentChunk
	searchCalls         int
	upsertedRows        []*db.RfiQuestion
	upsertedReportNames []string
	searchMatches       []db.RagMatch
}

func (s *mockRagStore) UpsertRagChunk(_ context.Context, chunk *db.RagDocumentChunk) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.upsertedChunks = append(s.upsertedChunks, chunk)
	return nil
}

func (s *mockRagStore) SearchRagChunks(_ context.Context, queryVec []float32, _ int) ([]db.RagMatch, error) {
	if err := vector.ValidateFiniteDimensions(queryVec); err != nil {
		return nil, err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.searchCalls++
	out := make([]db.RagMatch, len(s.searchMatches))
	copy(out, s.searchMatches)
	return out, nil
}

func (s *mockRagStore) UpsertRfiQuestions(_ context.Context, _ uuid.UUID, reportName string, items []*db.RfiQuestion) ([]*db.RfiQuestion, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.upsertedReportNames = append(s.upsertedReportNames, reportName)
	s.upsertedRows = append(s.upsertedRows, items...)
	return items, nil
}

func TestRAGService_LiveEmbeddingsStorageSearchAndPersistence(t *testing.T) {
	ctx := context.Background()
	wsID := uuid.New()
	srcTitle := "2026 Verified Cloud Run Specs"
	srcQ := "How does Cloud Run scale serverless containers?"
	srcA := "Cloud Run delivers built-in sub-50ms cold starts and scale-to-zero concurrency."

	mockGenAI := &mockEmbeddingGenAIClient{}
	store := &mockRagStore{
		searchMatches: []db.RagMatch{
			{
				RagDocumentChunk: db.RagDocumentChunk{
					ID:                   uuid.New(),
					SourceDocumentID:     "DOC-CR-2026",
					SourceRfiTitle:       &srcTitle,
					OriginalQuestionText: &srcQ,
					OriginalAnswerText:   &srcA,
					ChunkText:            srcA,
				},
				CosineSimilarity: 0.92,
			},
		},
	}

	embedder := NewEmbeddingServiceWithGenAI(mockGenAI, DefaultEmbeddingModel)
	svc := NewRAGServiceWithStore(store, embedder)

	progress, err := svc.IngestSpreadsheetParallel(ctx, "DevSecOps Platforms, 2026", wsID.String(), 4)
	if err != nil {
		t.Fatalf("IngestSpreadsheetParallel failed: %v", err)
	}
	if progress.TotalQuestions == 0 {
		t.Fatalf("expected ingested questions > 0")
	}

	// Verify single-content Vertex AI EmbedContent calls on gemini-embedding-2 with OutputDimensionality=768
	if len(mockGenAI.calls) < progress.TotalQuestions*2 {
		t.Fatalf("expected query+document EmbedContent calls (>= %d), got %d", progress.TotalQuestions*2, len(mockGenAI.calls))
	}
	sawQueryTask, sawDocTask := false, false
	for _, call := range mockGenAI.calls {
		if call.model != DefaultEmbeddingModel {
			t.Errorf("expected model %q, got %q", DefaultEmbeddingModel, call.model)
		}
		if call.contentLen != 1 {
			t.Errorf("Vertex AI EmbedContent requires single content entry (len==1), got %d", call.contentLen)
		}
		if call.outputDim != vector.Dimensions {
			t.Errorf("expected OutputDimensionality=%d, got %d", vector.Dimensions, call.outputDim)
		}
		if call.taskType == "RETRIEVAL_QUERY" {
			sawQueryTask = true
		}
		if call.taskType == "RETRIEVAL_DOCUMENT" {
			sawDocTask = true
		}
	}
	if !sawQueryTask || !sawDocTask {
		t.Errorf("expected both RETRIEVAL_QUERY (%v) and RETRIEVAL_DOCUMENT (%v) embedding calls", sawQueryTask, sawDocTask)
	}

	// Verify real 768-d embeddings were stored (never discarded), searched, and RFI rows persisted
	if store.searchCalls != progress.TotalQuestions {
		t.Errorf("expected %d pgvector search calls, got %d", progress.TotalQuestions, store.searchCalls)
	}
	if len(store.upsertedChunks) != progress.TotalQuestions {
		t.Errorf("expected %d upserted RAG chunks, got %d", progress.TotalQuestions, len(store.upsertedChunks))
	}
	for _, c := range store.upsertedChunks {
		if c.Embedding == nil || vector.ValidateVector(c.Embedding.Slice()) != nil {
			t.Errorf("stored RAG chunk %q must contain a valid 768-d non-zero embedding", c.SourceDocumentID)
		}
	}
	if len(store.upsertedRows) != progress.TotalQuestions {
		t.Errorf("expected %d persisted RFI questions for valid workspace UUID, got %d", progress.TotalQuestions, len(store.upsertedRows))
	}

	// Verify calibrated confidence score, matched source text, and inclusive terminology
	for _, tab := range progress.TabResults {
		for _, d := range tab.GroundedDrafts {
			if d.GroundingConfidenceScore < 90.0 || d.GroundingConfidenceScore > 100.0 || math.IsNaN(d.GroundingConfidenceScore) {
				t.Errorf("unexpected calibrated grounding score: %v", d.GroundingConfidenceScore)
			}
			if d.SourceRfiTitle != srcTitle || d.DraftResponse != srcA {
				t.Errorf("expected top pgvector match to populate draft, got title=%q resp=%q", d.SourceRfiTitle, d.DraftResponse)
			}
			if d.OfferedNatively != "Yes (Built-in)" {
				t.Errorf("expected inclusive OfferedNatively 'Yes (Built-in)', got %q", d.OfferedNatively)
			}
			if strings.Contains(strings.ToLower(d.DraftResponse), "natively") {
				t.Errorf("draft response must not contain non-inclusive word 'natively': %q", d.DraftResponse)
			}
		}
	}

	// Verify Embed rejects invalid returned dimensions or NaN vectors from live client
	badDimEmbedder := NewEmbeddingServiceWithGenAI(&mockEmbeddingGenAIClient{returnValues: make([]float32, 12)}, DefaultEmbeddingModel)
	if _, err := badDimEmbedder.Embed(ctx, "dimension mismatch test", "RETRIEVAL_QUERY"); err == nil {
		t.Errorf("expected error for wrong embedding dimensionality")
	}

	nanVec := vector.ComputeSemanticUnitVector("nan test", vector.Dimensions)
	nanVec[3] = float32(math.NaN())
	nanEmbedder := NewEmbeddingServiceWithGenAI(&mockEmbeddingGenAIClient{returnValues: nanVec}, DefaultEmbeddingModel)
	if _, err := nanEmbedder.Embed(ctx, "nan test", "RETRIEVAL_QUERY"); err == nil {
		t.Errorf("expected error for NaN vector returned by EmbedContent")
	}
}

func TestRAGService_UTF8SafeReportNameExplicitReportAndReadOnlyNoWrites(t *testing.T) {
	ctx := context.Background()
	wsID := uuid.New()
	srcTitle := "Verified Cloud Run Guide"
	srcA := "Cloud Run provides built-in autoscaling."

	t.Run("preserves explicit reportName and truncates multi-byte UTF-8 en dash by runes", func(t *testing.T) {
		store := &mockRagStore{
			searchMatches: []db.RagMatch{
				{
					RagDocumentChunk: db.RagDocumentChunk{
						ID:                 uuid.New(),
						SourceDocumentID:   "DOC-1",
						SourceRfiTitle:     &srcTitle,
						OriginalAnswerText: &srcA,
						ChunkText:          srcA,
					},
					CosineSimilarity: 0.91,
				},
			},
		}
		svc := NewRAGServiceWithStore(store, NewEmbeddingService())
		longUTF8Report := strings.Repeat("A", 149) + "– Gartner MQ 2026"

		_, err := svc.IngestSpreadsheetParallelWithOptions(ctx, "Sheet body text unrelated to title", wsID.String(), longUTF8Report, true)
		if err != nil {
			t.Fatalf("IngestSpreadsheetParallelWithOptions failed: %v", err)
		}
		if len(store.upsertedReportNames) == 0 {
			t.Fatalf("expected UpsertRfiQuestions to record reportName")
		}
		for _, rn := range store.upsertedReportNames {
			if !utf8.ValidString(rn) {
				t.Fatalf("reportName has invalid UTF-8: %x", []byte(rn))
			}
			if len([]rune(rn)) > 150 {
				t.Fatalf("reportName exceeded 150 runes: got %d", len([]rune(rn)))
			}
			if !strings.HasPrefix(rn, strings.Repeat("A", 149)+"–") {
				t.Errorf("expected explicit UTF-8 reportName preserved separately from sheetContent, got %q", rn)
			}
		}
	})

	t.Run("persistToStore=false runs SearchRagChunks for grounding with ZERO UpsertRagChunk and ZERO UpsertRfiQuestions", func(t *testing.T) {
		store := &mockRagStore{
			searchMatches: []db.RagMatch{
				{
					RagDocumentChunk: db.RagDocumentChunk{
						ID:                 uuid.New(),
						SourceDocumentID:   "DOC-RO",
						SourceRfiTitle:     &srcTitle,
						OriginalAnswerText: &srcA,
						ChunkText:          srcA,
					},
					CosineSimilarity: 0.90,
				},
			},
		}
		svc := NewRAGServiceWithStore(store, NewEmbeddingService())

		progress, err := svc.IngestSpreadsheetParallelWithOptions(ctx, "DevSecOps Platforms, 2026", wsID.String(), "Read-Only Preview", false)
		if err != nil {
			t.Fatalf("read-only IngestSpreadsheetParallelWithOptions failed: %v", err)
		}
		if progress.TotalQuestions == 0 {
			t.Fatalf("expected grounded drafts to be generated in read-only mode")
		}
		if store.searchCalls != progress.TotalQuestions {
			t.Errorf("expected %d SearchRagChunks calls for grounding, got %d", progress.TotalQuestions, store.searchCalls)
		}
		if len(store.upsertedChunks) != 0 {
			t.Errorf("persistToStore=false must perform 0 UpsertRagChunk writes, got %d", len(store.upsertedChunks))
		}
		if len(store.upsertedRows) != 0 {
			t.Errorf("persistToStore=false must perform 0 UpsertRfiQuestions writes, got %d", len(store.upsertedRows))
		}
	})
}
