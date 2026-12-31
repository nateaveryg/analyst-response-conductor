package services

import (
	"context"
	"strings"

	"github.com/google/uuid"

	"github.com/google/rficonductorv2/backend/internal/db"
	"github.com/google/rficonductorv2/backend/internal/rag"
)

type RfiDraftResult struct {
	EvaluationID               string              `json:"evaluation_id"`
	ReportName                 string              `json:"report_name"`
	AverageGroundingConfidence float64             `json:"average_grounding_confidence"`
	Questions                  []rag.GroundedDraft `json:"questions"`
}

type RfiArchitectAgent struct {
	ragService *rag.RAGService
	repo       *db.Repository
}

func NewRfiArchitectAgent(ragService *rag.RAGService, repo *db.Repository) *RfiArchitectAgent {
	return &RfiArchitectAgent{
		ragService: ragService,
		repo:       repo,
	}
}

// GenerateGroundedDrafts runs strictly read-only RAG grounding (no pgvector or RFI writes)
// for GET/HEAD exports and preview callers without an editable workspace target.
func (a *RfiArchitectAgent) GenerateGroundedDrafts(ctx context.Context, reportName string) (*RfiDraftResult, error) {
	return a.GenerateGroundedDraftsForWorkspace(ctx, reportName, "")
}

// GenerateGroundedDraftsForWorkspace runs parallel pgvector RAG grounding. When workspaceID
// is a valid UUID (passed only after caller CanEdit verification), it persists chunks and RFI
// rows 1:1 with the returned draft set; when workspaceID is blank, persistToStore is false so
// read-only callers never write into Cloud SQL or pgvector.
func (a *RfiArchitectAgent) GenerateGroundedDraftsForWorkspace(
	ctx context.Context,
	reportName string,
	workspaceID string,
) (*RfiDraftResult, error) {
	trimmedReport := strings.TrimSpace(reportName)
	if trimmedReport == "" {
		trimmedReport = "DevSecOps Platforms, 2026"
	}

	trimmedWS := strings.TrimSpace(workspaceID)
	persistToStore := false
	if trimmedWS != "" {
		if u, err := uuid.Parse(trimmedWS); err == nil && u != uuid.Nil {
			persistToStore = true
		}
	}

	progress, err := a.ragService.IngestSpreadsheetParallelWithOptions(
		ctx,
		trimmedReport,
		trimmedWS,
		trimmedReport,
		persistToStore,
	)
	if err != nil {
		return nil, err
	}

	allDrafts := make([]rag.GroundedDraft, 0, progress.TotalQuestions)
	for _, tabRes := range progress.TabResults {
		allDrafts = append(allDrafts, tabRes.GroundedDrafts...)
	}

	return &RfiDraftResult{
		EvaluationID:               "eval-" + trimmedReport,
		ReportName:                 trimmedReport,
		AverageGroundingConfidence: progress.AverageGrounding,
		Questions:                  allDrafts,
	}, nil
}
