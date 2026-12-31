package db

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"strings"
	"time"

	"github.com/google/uuid"
	"github.com/pgvector/pgvector-go"
)

const (
	DefaultWorkspaceIDStr   = "11111111-1111-1111-1111-111111111111"
	DefaultWaiverID         = "waiver-agent-mode-preview"
	DefaultProvenanceID     = "prov-waiver-agent-mode-preview"
	DefaultProvenanceModel  = "gemini-4-hydrogen"
	DefaultProvenanceSecret = "default-conductor-provenance-secret"
)

// DefaultWorkspaceID is the deterministic UUID for the Default Enterprise Workspace.
var DefaultWorkspaceID = uuid.MustParse(DefaultWorkspaceIDStr)

// DefaultSeedApprovedAt is the deterministic UTC timestamp used for baseline waiver and provenance seeds.
var DefaultSeedApprovedAt = time.Date(2026, 8, 20, 14, 30, 0, 0, time.UTC)

type Product struct {
	ID                      uuid.UUID  `json:"id"`
	Name                    string     `json:"name"`
	CurrentGADate           *time.Time `json:"current_ga_date"`
	TotalRevenueUSD         float64    `json:"total_revenue_usd"`
	CAGRPercentage          float64    `json:"cagr_percentage"`
	EnterpriseCustomerCount int        `json:"enterprise_customer_count"`
}

type ReportEvaluation struct {
	ID                 uuid.UUID `json:"id"`
	FirmName           string    `json:"firm_name"`
	ReportType         string    `json:"report_type"`
	MarketDefinition   string    `json:"market_definition"`
	SubmissionDeadline time.Time `json:"submission_deadline"`
	Status             string    `json:"status"` // Evaluating, In_Progress, Approved, Declined
}

type RfiQuestion struct {
	ID                       uuid.UUID  `json:"id"`
	EvaluationID             uuid.UUID  `json:"evaluation_id"`
	WorkspaceID              *uuid.UUID `json:"workspace_id,omitempty"`
	SectionIdentifier        string     `json:"section_identifier"`
	QuestionText             string     `json:"question_text"`
	AssignedSMEID            *string    `json:"assigned_sme_id"`
	DraftResponse            *string    `json:"draft_response"`
	WorksheetTab             *string    `json:"worksheet_tab"`
	SourceRfiTitle           *string    `json:"source_rfi_title"`
	SourceQuestionText       *string    `json:"source_question_text"`
	SourceAnswerText         *string    `json:"source_answer_text"`
	GroundingConfidenceScore *float64   `json:"grounding_confidence_score"`
	OfferedNatively          string     `json:"offered_natively"`
	ResponseStatus           string     `json:"response_status"` // Draft, Unassigned, Drafted, SME_Review, Approved
}

type RagDocumentChunk struct {
	ID                      uuid.UUID        `json:"id"`
	SourceDocumentID        string           `json:"source_document_id"`
	PublicationYear         int              `json:"publication_year"`
	ProductTag              string           `json:"product_tag"`
	GAStatusAtTimeOfWriting string           `json:"ga_status_at_time_of_writing"`
	ChunkType               string           `json:"chunk_type"` // Official_Doc, Release_Note, Prior_RFI_Answer
	SourceRfiTitle          *string          `json:"source_rfi_title"`
	OriginalQuestionText    *string          `json:"original_question_text"`
	OriginalAnswerText      *string          `json:"original_answer_text"`
	ChunkText               string           `json:"chunk_text"`
	Embedding               *pgvector.Vector `json:"-"`
}

// RagMatch pairs a matched RagDocumentChunk with its sanitized cosine similarity score in [0.0, 1.0].
type RagMatch struct {
	RagDocumentChunk
	CosineSimilarity float64 `json:"cosine_similarity"`
}

type Workspace struct {
	ID                uuid.UUID `json:"id"`
	Name              string    `json:"name"`
	ReportType        string    `json:"report_type"`
	Description       *string   `json:"description"`
	OwnerEmail        string    `json:"owner_email"`
	CoEditorsJSON     string    `json:"co_editors_json"`
	IsDefault         bool      `json:"is_default"`
	CurrentPhase      int       `json:"current_phase"`
	LastCompletedStep string    `json:"last_completed_step"`
	LastActionID      *string   `json:"last_action_id"`
	ContextDataJSON   *string   `json:"context_data_json"`
	CanEdit           bool      `json:"can_edit"`
	CreatedAt         time.Time `json:"created_at"`
	UpdatedAt         time.Time `json:"updated_at"`
}

type SavedArtifact struct {
	ID           uuid.UUID  `json:"id"`
	WorkspaceID  *uuid.UUID `json:"workspace_id"`
	OwnerEmail   string     `json:"owner_email,omitempty"`
	Title        string     `json:"title"`
	ArtifactType string     `json:"artifact_type"`
	Summary      string     `json:"summary"`
	Content      string     `json:"content"`
	MetadataJSON *string    `json:"metadata_json"`
	CreatedAt    time.Time  `json:"created_at"`
	UpdatedAt    time.Time  `json:"updated_at"`
}

// WaiverRecord persists dual-custody deficit attestation waivers in Cloud SQL.
type WaiverRecord struct {
	WaiverID             string     `json:"waiver_id"`
	WorkspaceID          string     `json:"workspace_id"`
	FeatureName          string     `json:"feature_name"`
	CurrentStatus        string     `json:"current_status"`
	TargetGADate         string     `json:"target_ga_date"`
	FallbackMitigation   string     `json:"fallback_mitigation"`
	ProductGMApprover    string     `json:"product_gm_approver"`
	LegalCounselApprover string     `json:"legal_counsel_approver"`
	ApprovedAtTimestamp  *time.Time `json:"approved_at_timestamp,omitempty"`
	IsApproved           bool       `json:"is_approved"`
	ManifestSHA256       string     `json:"manifest_sha256"`
	CreatedAt            time.Time  `json:"created_at"`
	UpdatedAt            time.Time  `json:"updated_at"`
}

// ProvenanceGroundingChunk stores serialized grounding evidence inside cryptographic_provenance.
type ProvenanceGroundingChunk struct {
	SourceRfiTitle   string  `json:"source_rfi_title"`
	SheetTabName     string  `json:"sheet_tab_name"`
	RowIndex         int     `json:"row_index"`
	CosineSimilarity float64 `json:"cosine_similarity"`
	Excerpt          string  `json:"excerpt"`
}

// ProvenanceRecord persists HMAC-SHA256 signed response provenance in Cloud SQL.
type ProvenanceRecord struct {
	ProvenanceID             string                     `json:"provenance_id"`
	ResponseID               string                     `json:"response_id"`
	ModelVersion             string                     `json:"model_version"`
	SystemPromptSHA256       string                     `json:"system_prompt_sha256"`
	SourceChunks             []ProvenanceGroundingChunk `json:"source_chunks"`
	GroundingConfidenceScore float64                    `json:"grounding_confidence_score"`
	ModelArmorPassed         bool                       `json:"model_armor_passed"`
	GeneratedAt              time.Time                  `json:"generated_at"`
	SignatureToken           string                     `json:"signature_token"`
}

// ComputeWaiverManifestSHA256 produces the canonical SHA-256 hash over waiver attestation fields.
func ComputeWaiverManifestSHA256(feature, status, gm, legal string) string {
	raw := fmt.Sprintf("%s:%s:%s:%s", feature, status, gm, legal)
	h := sha256.Sum256([]byte(raw))
	return hex.EncodeToString(h[:])
}

// ComputeProvenanceSignature computes the deterministic HMAC-SHA256 token for a provenance record.
func ComputeProvenanceSignature(
	secretKey string,
	provID string,
	responseID string,
	modelVersion string,
	promptHashHex string,
	groundingScore float64,
	modelArmorPassed bool,
	generatedAt time.Time,
) string {
	key := secretKey
	if strings.TrimSpace(key) == "" {
		key = DefaultProvenanceSecret
	}
	ts := generatedAt.UTC().Truncate(time.Second)
	mac := hmac.New(sha256.New, []byte(key))
	mac.Write([]byte(fmt.Sprintf("%s:%s:%s:%s:%.4f:%t:%d",
		provID, responseID, modelVersion, promptHashHex, groundingScore, modelArmorPassed, ts.Unix())))
	return hex.EncodeToString(mac.Sum(nil))
}

// DeterministicRagChunkID derives a stable UUIDv5 from a source document ID and chunk key.
func DeterministicRagChunkID(sourceDocumentID, chunkKey string) uuid.UUID {
	return uuid.NewSHA1(uuid.NameSpaceOID, []byte(sourceDocumentID+":"+chunkKey))
}
