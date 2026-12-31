package db

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"sort"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/pgvector/pgvector-go"

	"github.com/google/rficonductorv2/backend/internal/vector"
)

type Repository struct {
	db      *Database
	offline *offlineStore
}

func NewRepository(database *Database) *Repository {
	repo := &Repository{
		db: database,
	}
	if database == nil || database.Querier() == nil {
		repo.offline = newOfflineStore("")
	}
	return repo
}

func (r *Repository) querier() DBTX {
	if r == nil || r.db == nil {
		return nil
	}
	return r.db.Querier()
}

func (r *Repository) ensureOffline() *offlineStore {
	if r.offline == nil {
		r.offline = newOfflineStore("")
	}
	return r.offline
}

// EnsureDefaultSeeds idempotently populates the default workspace, Google Cloud product portfolio,
// baseline dual-custody waiver, deterministic HMAC-signed provenance record, and 5 baseline 768-d
// pgvector RAG chunks using ON CONFLICT DO NOTHING.
func (r *Repository) EnsureDefaultSeeds(ctx context.Context, provenanceSecret string) error {
	q := r.querier()
	if q == nil {
		r.ensureOffline().ensureDefaultSeeds(provenanceSecret)
		return nil
	}

	// 1. Default Enterprise Workspace
	ws := defaultWorkspaceSeed()
	if _, err := q.Exec(ctx, `
		INSERT INTO workspaces (
			id, name, report_type, description, owner_email, co_editors_json,
			is_default, current_phase, last_completed_step, last_action_id,
			context_data_json, created_at, updated_at
		) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
		ON CONFLICT DO NOTHING
	`, ws.ID, ws.Name, ws.ReportType, ws.Description, ws.OwnerEmail, ws.CoEditorsJSON,
		ws.IsDefault, ws.CurrentPhase, ws.LastCompletedStep, ws.LastActionID,
		ws.ContextDataJSON, ws.CreatedAt, ws.UpdatedAt); err != nil {
		return fmt.Errorf("failed to seed default workspace: %w", err)
	}
	// Ensure any legacy Default Enterprise Workspace row created prior to PR #5 grants *@google.com edit rights.
	if _, err := q.Exec(ctx, `
		UPDATE workspaces
		SET co_editors_json = $1, updated_at = NOW()
		WHERE is_default = TRUE AND co_editors_json NOT LIKE '%*@google.com%'
	`, ws.CoEditorsJSON); err != nil {
		return fmt.Errorf("failed to ensure default workspace co-editors: %w", err)
	}

	// 2. Google Cloud portfolio products
	for _, p := range defaultProductSeeds() {
		if _, err := q.Exec(ctx, `
			INSERT INTO products (
				id, name, current_ga_date, total_revenue_usd, cagr_percentage, enterprise_customer_count
			) VALUES ($1, $2, $3, $4, $5, $6)
			ON CONFLICT DO NOTHING
		`, p.ID, p.Name, p.CurrentGADate, p.TotalRevenueUSD, p.CAGRPercentage, p.EnterpriseCustomerCount); err != nil {
			return fmt.Errorf("failed to seed product %q: %w", p.Name, err)
		}
	}

	// 3. Default deficit attestation waiver
	waiver := defaultWaiverSeed()
	if _, err := q.Exec(ctx, `
		INSERT INTO deficit_attestation_waivers (
			waiver_id, workspace_id, feature_name, current_status, target_ga_date,
			fallback_mitigation, product_gm_approver, legal_counsel_approver,
			approved_at_timestamp, is_approved, manifest_sha256, created_at, updated_at
		) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
		ON CONFLICT (waiver_id) DO NOTHING
	`, waiver.WaiverID, waiver.WorkspaceID, waiver.FeatureName, waiver.CurrentStatus, waiver.TargetGADate,
		waiver.FallbackMitigation, waiver.ProductGMApprover, waiver.LegalCounselApprover,
		waiver.ApprovedAtTimestamp, waiver.IsApproved, waiver.ManifestSHA256, waiver.CreatedAt, waiver.UpdatedAt); err != nil {
		return fmt.Errorf("failed to seed default waiver: %w", err)
	}

	// 4. Default deterministic provenance record
	prov := defaultProvenanceSeed(provenanceSecret)
	chunksJSON, err := json.Marshal(prov.SourceChunks)
	if err != nil {
		return fmt.Errorf("failed to marshal default provenance chunks: %w", err)
	}
	if _, err := q.Exec(ctx, `
		INSERT INTO cryptographic_provenance (
			provenance_id, response_id, model_version, system_prompt_sha256,
			source_chunks_json, grounding_confidence_score, model_armor_passed,
			generated_at, signature_token
		) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
		ON CONFLICT (provenance_id) DO NOTHING
	`, prov.ProvenanceID, prov.ResponseID, prov.ModelVersion, prov.SystemPromptSHA256,
		string(chunksJSON), prov.GroundingConfidenceScore, prov.ModelArmorPassed,
		prov.GeneratedAt.UTC().Truncate(time.Second), prov.SignatureToken); err != nil {
		return fmt.Errorf("failed to seed default provenance: %w", err)
	}

	// 5. Five baseline 768-d RAG document chunks
	for _, chunk := range defaultRagChunkSeeds() {
		if chunk.Embedding == nil {
			continue
		}
		if _, err := q.Exec(ctx, `
			INSERT INTO rag_document_chunks (
				id, source_document_id, publication_year, product_tag,
				ga_status_at_time_of_writing, chunk_type, source_rfi_title,
				original_question_text, original_answer_text, chunk_text, embedding
			) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
			ON CONFLICT (id) DO NOTHING
		`, chunk.ID, chunk.SourceDocumentID, chunk.PublicationYear, chunk.ProductTag,
			chunk.GAStatusAtTimeOfWriting, chunk.ChunkType, chunk.SourceRfiTitle,
			chunk.OriginalQuestionText, chunk.OriginalAnswerText, chunk.ChunkText,
			pgvector.NewVector(chunk.Embedding.Slice())); err != nil {
			return fmt.Errorf("failed to seed rag chunk %q: %w", chunk.SourceDocumentID, err)
		}
	}

	return nil
}

// ---------- Workspaces ----------

func scanWorkspace(row pgx.Row) (*Workspace, error) {
	var ws Workspace
	err := row.Scan(
		&ws.ID,
		&ws.Name,
		&ws.ReportType,
		&ws.Description,
		&ws.OwnerEmail,
		&ws.CoEditorsJSON,
		&ws.IsDefault,
		&ws.CurrentPhase,
		&ws.LastCompletedStep,
		&ws.LastActionID,
		&ws.ContextDataJSON,
		&ws.CreatedAt,
		&ws.UpdatedAt,
	)
	if err != nil {
		return nil, err
	}
	return &ws, nil
}

func (r *Repository) ListWorkspaces(ctx context.Context, userEmail string) ([]*Workspace, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().listWorkspaces(r.evaluateCanEdit, userEmail), nil
	}

	rows, err := q.Query(ctx, `
		SELECT id, name, report_type, description, owner_email, co_editors_json,
		       is_default, current_phase, last_completed_step, last_action_id,
		       context_data_json, created_at, updated_at
		FROM workspaces
		ORDER BY is_default DESC, created_at ASC, id ASC
	`)
	if err != nil {
		return nil, fmt.Errorf("list workspaces query failed: %w", err)
	}
	defer rows.Close()

	result := make([]*Workspace, 0)
	for rows.Next() {
		ws, scanErr := scanWorkspace(rows)
		if scanErr != nil {
			return nil, fmt.Errorf("list workspaces scan failed: %w", scanErr)
		}
		ws.CanEdit = r.evaluateCanEdit(ws, userEmail)
		result = append(result, ws)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("list workspaces iteration failed: %w", err)
	}
	return result, nil
}

func (r *Repository) GetWorkspace(ctx context.Context, id uuid.UUID, userEmail string) (*Workspace, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().getWorkspace(id, r.evaluateCanEdit, userEmail), nil
	}

	ws, err := scanWorkspace(q.QueryRow(ctx, `
		SELECT id, name, report_type, description, owner_email, co_editors_json,
		       is_default, current_phase, last_completed_step, last_action_id,
		       context_data_json, created_at, updated_at
		FROM workspaces
		WHERE id = $1
	`, id))
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, nil
		}
		return nil, fmt.Errorf("get workspace failed: %w", err)
	}
	ws.CanEdit = r.evaluateCanEdit(ws, userEmail)
	return ws, nil
}

func (r *Repository) CreateWorkspace(ctx context.Context, ws *Workspace, ownerEmail string) (*Workspace, error) {
	if ws == nil {
		return nil, errors.New("workspace cannot be nil")
	}

	prepared := cloneWorkspace(ws)
	if prepared.ID == uuid.Nil {
		prepared.ID = uuid.New()
	}
	now := time.Now().UTC()
	prepared.CreatedAt = now
	prepared.UpdatedAt = now
	prepared.OwnerEmail = strings.TrimSpace(ownerEmail)
	if prepared.CoEditorsJSON == "" {
		prepared.CoEditorsJSON = "[]"
	}
	if prepared.CurrentPhase == 0 {
		prepared.CurrentPhase = 1
	}
	if prepared.LastCompletedStep == "" {
		prepared.LastCompletedStep = "Phase 1: Document Intake"
	}
	if prepared.LastActionID == nil {
		prepared.LastActionID = ptr("open_intake")
	}
	if prepared.ContextDataJSON == nil {
		prepared.ContextDataJSON = ptr("{}")
	}

	q := r.querier()
	if q == nil {
		return r.ensureOffline().createWorkspace(prepared, r.evaluateCanEdit), nil
	}

	created, err := scanWorkspace(q.QueryRow(ctx, `
		INSERT INTO workspaces (
			id, name, report_type, description, owner_email, co_editors_json,
			is_default, current_phase, last_completed_step, last_action_id,
			context_data_json, created_at, updated_at
		) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
		RETURNING id, name, report_type, description, owner_email, co_editors_json,
		          is_default, current_phase, last_completed_step, last_action_id,
		          context_data_json, created_at, updated_at
	`, prepared.ID, prepared.Name, prepared.ReportType, prepared.Description, prepared.OwnerEmail,
		prepared.CoEditorsJSON, prepared.IsDefault, prepared.CurrentPhase, prepared.LastCompletedStep,
		prepared.LastActionID, prepared.ContextDataJSON, prepared.CreatedAt, prepared.UpdatedAt))
	if err != nil {
		return nil, fmt.Errorf("create workspace failed: %w", err)
	}
	created.CanEdit = r.evaluateCanEdit(created, created.OwnerEmail)
	return created, nil
}

func (r *Repository) UpdateWorkspace(ctx context.Context, id uuid.UUID, updates map[string]interface{}) (*Workspace, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().updateWorkspace(id, updates)
	}

	keys := make([]string, 0, len(updates))
	for k := range updates {
		keys = append(keys, k)
	}
	sort.Strings(keys)

	setClauses := make([]string, 0, len(keys)+1)
	args := make([]any, 0, len(keys)+2)
	addSet := func(col string, val any) {
		args = append(args, val)
		setClauses = append(setClauses, fmt.Sprintf("%s = $%d", col, len(args)))
	}

	for _, k := range keys {
		v := updates[k]
		switch k {
		case "name":
			if val, ok := asString(v); ok {
				addSet("name", val)
			}
		case "report_type":
			if val, ok := asString(v); ok {
				addSet("report_type", val)
			}
		case "description":
			if val, ok := asString(v); ok {
				addSet("description", val)
			}
		case "current_phase":
			if val, ok := asInt(v); ok {
				addSet("current_phase", val)
			}
		case "last_completed_step":
			if val, ok := asString(v); ok {
				addSet("last_completed_step", val)
			}
		case "last_action_id":
			if val, ok := asString(v); ok {
				addSet("last_action_id", val)
			}
		case "context_data_json":
			if val, ok := asString(v); ok {
				addSet("context_data_json", val)
			}
		case "co_editors_json":
			if val, ok := asString(v); ok {
				addSet("co_editors_json", val)
			}
		}
	}

	addSet("updated_at", time.Now().UTC())
	args = append(args, id)
	whereParam := len(args)

	query := fmt.Sprintf(`
		UPDATE workspaces
		SET %s
		WHERE id = $%d
		RETURNING id, name, report_type, description, owner_email, co_editors_json,
		          is_default, current_phase, last_completed_step, last_action_id,
		          context_data_json, created_at, updated_at
	`, strings.Join(setClauses, ", "), whereParam)

	updated, err := scanWorkspace(q.QueryRow(ctx, query, args...))
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, fmt.Errorf("workspace not found")
		}
		return nil, fmt.Errorf("update workspace failed: %w", err)
	}
	return updated, nil
}

// EvaluateCanEdit evaluates whether userEmail has edit rights on ws (as owner or co-editor).
func (r *Repository) EvaluateCanEdit(ws *Workspace, userEmail string) bool {
	if ws == nil {
		return false
	}
	return r.evaluateCanEdit(ws, userEmail)
}

func (r *Repository) evaluateCanEdit(ws *Workspace, userEmail string) bool {
	if ws == nil {
		return false
	}
	emailClean := strings.TrimSpace(userEmail)
	if emailClean == "" {
		return false
	}
	if strings.EqualFold(strings.TrimSpace(ws.OwnerEmail), emailClean) {
		return true
	}
	var coEditors []string
	if err := json.Unmarshal([]byte(ws.CoEditorsJSON), &coEditors); err == nil {
		emailLower := strings.ToLower(emailClean)
		for _, editor := range coEditors {
			editorClean := strings.TrimSpace(editor)
			if editorClean == "" {
				continue
			}
			if strings.EqualFold(editorClean, emailClean) {
				return true
			}
			if strings.EqualFold(editorClean, "*@google.com") &&
				strings.Count(emailLower, "@") == 1 &&
				strings.HasSuffix(emailLower, "@google.com") &&
				len(emailLower) > len("@google.com") {
				return true
			}
		}
	}
	return false
}

// ---------- Saved Artifacts ----------

func scanArtifact(row pgx.Row) (*SavedArtifact, error) {
	var art SavedArtifact
	err := row.Scan(
		&art.ID,
		&art.WorkspaceID,
		&art.OwnerEmail,
		&art.Title,
		&art.ArtifactType,
		&art.Summary,
		&art.Content,
		&art.MetadataJSON,
		&art.CreatedAt,
		&art.UpdatedAt,
	)
	if err != nil {
		return nil, err
	}
	return &art, nil
}

func (r *Repository) ListArtifacts(ctx context.Context, artifactType *string, workspaceID *uuid.UUID) ([]*SavedArtifact, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().listArtifacts(artifactType, workspaceID), nil
	}

	conds := make([]string, 0, 2)
	args := make([]any, 0, 2)
	if artifactType != nil && *artifactType != "" {
		args = append(args, *artifactType)
		conds = append(conds, fmt.Sprintf("artifact_type = $%d", len(args)))
	}
	if workspaceID != nil && *workspaceID != uuid.Nil {
		args = append(args, *workspaceID)
		conds = append(conds, fmt.Sprintf("workspace_id = $%d", len(args)))
	}

	query := `
		SELECT id, workspace_id, owner_email, title, artifact_type, summary,
		       content, metadata_json, created_at, updated_at
		FROM saved_artifacts
	`
	if len(conds) > 0 {
		query += " WHERE " + strings.Join(conds, " AND ")
	}
	query += " ORDER BY created_at DESC, id ASC"

	rows, err := q.Query(ctx, query, args...)
	if err != nil {
		return nil, fmt.Errorf("list artifacts query failed: %w", err)
	}
	defer rows.Close()

	result := make([]*SavedArtifact, 0)
	for rows.Next() {
		art, scanErr := scanArtifact(rows)
		if scanErr != nil {
			return nil, fmt.Errorf("list artifacts scan failed: %w", scanErr)
		}
		result = append(result, art)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("list artifacts iteration failed: %w", err)
	}
	return result, nil
}

func (r *Repository) GetArtifact(ctx context.Context, id uuid.UUID) (*SavedArtifact, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().getArtifact(id), nil
	}

	art, err := scanArtifact(q.QueryRow(ctx, `
		SELECT id, workspace_id, owner_email, title, artifact_type, summary,
		       content, metadata_json, created_at, updated_at
		FROM saved_artifacts
		WHERE id = $1
	`, id))
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, nil
		}
		return nil, fmt.Errorf("get artifact failed: %w", err)
	}
	return art, nil
}

func (r *Repository) CreateArtifact(ctx context.Context, art *SavedArtifact) (*SavedArtifact, error) {
	if art == nil {
		return nil, errors.New("artifact cannot be nil")
	}

	prepared := cloneArtifact(art)
	if prepared.ID == uuid.Nil {
		prepared.ID = uuid.New()
	}
	now := time.Now().UTC()
	prepared.CreatedAt = now
	prepared.UpdatedAt = now

	q := r.querier()
	if q == nil {
		return r.ensureOffline().createArtifact(prepared), nil
	}

	created, err := scanArtifact(q.QueryRow(ctx, `
		INSERT INTO saved_artifacts (
			id, workspace_id, owner_email, title, artifact_type, summary,
			content, metadata_json, created_at, updated_at
		) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
		RETURNING id, workspace_id, owner_email, title, artifact_type, summary,
		          content, metadata_json, created_at, updated_at
	`, prepared.ID, prepared.WorkspaceID, prepared.OwnerEmail, prepared.Title, prepared.ArtifactType,
		prepared.Summary, prepared.Content, prepared.MetadataJSON, prepared.CreatedAt, prepared.UpdatedAt))
	if err != nil {
		return nil, fmt.Errorf("create artifact failed: %w", err)
	}
	return created, nil
}

func (r *Repository) UpdateArtifact(ctx context.Context, id uuid.UUID, updates map[string]interface{}) (*SavedArtifact, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().updateArtifact(id, updates)
	}

	keys := make([]string, 0, len(updates))
	for k := range updates {
		keys = append(keys, k)
	}
	sort.Strings(keys)

	setClauses := make([]string, 0, len(keys)+1)
	args := make([]any, 0, len(keys)+2)
	addSet := func(col string, val any) {
		args = append(args, val)
		setClauses = append(setClauses, fmt.Sprintf("%s = $%d", col, len(args)))
	}

	for _, k := range keys {
		v := updates[k]
		switch k {
		case "title":
			if val, ok := asString(v); ok {
				addSet("title", val)
			}
		case "artifact_type":
			if val, ok := asString(v); ok {
				addSet("artifact_type", val)
			}
		case "summary":
			if val, ok := asString(v); ok {
				addSet("summary", val)
			}
		case "content":
			if val, ok := asString(v); ok {
				addSet("content", val)
			}
		case "metadata_json":
			if val, ok := asString(v); ok {
				addSet("metadata_json", val)
			}
		}
	}

	addSet("updated_at", time.Now().UTC())
	args = append(args, id)
	whereParam := len(args)

	query := fmt.Sprintf(`
		UPDATE saved_artifacts
		SET %s
		WHERE id = $%d
		RETURNING id, workspace_id, owner_email, title, artifact_type, summary,
		          content, metadata_json, created_at, updated_at
	`, strings.Join(setClauses, ", "), whereParam)

	updated, err := scanArtifact(q.QueryRow(ctx, query, args...))
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, fmt.Errorf("artifact not found")
		}
		return nil, fmt.Errorf("update artifact failed: %w", err)
	}
	return updated, nil
}

// DeleteArtifactErr deletes a saved artifact by ID, returning whether a row was removed and any SQL error.
func (r *Repository) DeleteArtifactErr(ctx context.Context, id uuid.UUID) (bool, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().deleteArtifact(id), nil
	}

	tag, err := q.Exec(ctx, `DELETE FROM saved_artifacts WHERE id = $1`, id)
	if err != nil {
		return false, fmt.Errorf("delete artifact failed: %w", err)
	}
	return tag.RowsAffected() > 0, nil
}

// DeleteArtifact preserves the existing bool return signature for ArtifactService callers.
func (r *Repository) DeleteArtifact(ctx context.Context, id uuid.UUID) bool {
	deleted, err := r.DeleteArtifactErr(ctx, id)
	if err != nil {
		slog.Error("DeleteArtifact SQL execution failed", "artifact_id", id.String(), "error", err)
		return false
	}
	return deleted
}

// ---------- Products ----------

func (r *Repository) ListProducts(ctx context.Context) ([]*Product, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().listProducts(), nil
	}

	rows, err := q.Query(ctx, `
		SELECT id, name, current_ga_date, total_revenue_usd::DOUBLE PRECISION,
		       cagr_percentage::DOUBLE PRECISION, enterprise_customer_count
		FROM products
		ORDER BY name ASC
	`)
	if err != nil {
		return nil, fmt.Errorf("list products query failed: %w", err)
	}
	defer rows.Close()

	result := make([]*Product, 0)
	for rows.Next() {
		var p Product
		if err := rows.Scan(
			&p.ID,
			&p.Name,
			&p.CurrentGADate,
			&p.TotalRevenueUSD,
			&p.CAGRPercentage,
			&p.EnterpriseCustomerCount,
		); err != nil {
			return nil, fmt.Errorf("list products scan failed: %w", err)
		}
		result = append(result, &p)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("list products iteration failed: %w", err)
	}
	return result, nil
}

// ---------- Deficit Attestation Waivers ----------

func scanWaiver(row pgx.Row) (*WaiverRecord, error) {
	var w WaiverRecord
	err := row.Scan(
		&w.WaiverID,
		&w.WorkspaceID,
		&w.FeatureName,
		&w.CurrentStatus,
		&w.TargetGADate,
		&w.FallbackMitigation,
		&w.ProductGMApprover,
		&w.LegalCounselApprover,
		&w.ApprovedAtTimestamp,
		&w.IsApproved,
		&w.ManifestSHA256,
		&w.CreatedAt,
		&w.UpdatedAt,
	)
	if err != nil {
		return nil, err
	}
	return &w, nil
}

func (r *Repository) ListWaivers(ctx context.Context, workspaceID string) ([]*WaiverRecord, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().listWaivers(workspaceID), nil
	}

	var (
		rows pgx.Rows
		err  error
	)
	if strings.TrimSpace(workspaceID) != "" {
		rows, err = q.Query(ctx, `
			SELECT waiver_id, workspace_id, feature_name, current_status, target_ga_date,
			       fallback_mitigation, product_gm_approver, legal_counsel_approver,
			       approved_at_timestamp, is_approved, manifest_sha256, created_at, updated_at
			FROM deficit_attestation_waivers
			WHERE workspace_id = $1
			ORDER BY created_at ASC, waiver_id ASC
		`, workspaceID)
	} else {
		rows, err = q.Query(ctx, `
			SELECT waiver_id, workspace_id, feature_name, current_status, target_ga_date,
			       fallback_mitigation, product_gm_approver, legal_counsel_approver,
			       approved_at_timestamp, is_approved, manifest_sha256, created_at, updated_at
			FROM deficit_attestation_waivers
			ORDER BY created_at ASC, waiver_id ASC
		`)
	}
	if err != nil {
		return nil, fmt.Errorf("list waivers query failed: %w", err)
	}
	defer rows.Close()

	result := make([]*WaiverRecord, 0)
	for rows.Next() {
		w, scanErr := scanWaiver(rows)
		if scanErr != nil {
			return nil, fmt.Errorf("list waivers scan failed: %w", scanErr)
		}
		result = append(result, w)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("list waivers iteration failed: %w", err)
	}
	return result, nil
}

func (r *Repository) GetWaiver(ctx context.Context, waiverID string) (*WaiverRecord, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().getWaiver(waiverID), nil
	}

	w, err := scanWaiver(q.QueryRow(ctx, `
		SELECT waiver_id, workspace_id, feature_name, current_status, target_ga_date,
		       fallback_mitigation, product_gm_approver, legal_counsel_approver,
		       approved_at_timestamp, is_approved, manifest_sha256, created_at, updated_at
		FROM deficit_attestation_waivers
		WHERE waiver_id = $1
	`, waiverID))
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, nil
		}
		return nil, fmt.Errorf("get waiver failed: %w", err)
	}
	return w, nil
}

func (r *Repository) CreateWaiver(ctx context.Context, w *WaiverRecord) (*WaiverRecord, error) {
	if w == nil {
		return nil, errors.New("waiver record cannot be nil")
	}

	prepared := cloneWaiver(w)
	if strings.TrimSpace(prepared.WaiverID) == "" {
		prepared.WaiverID = "waiver-" + uuid.New().String()
	}
	now := time.Now().UTC()
	prepared.IsApproved = prepared.ProductGMApprover != "" && prepared.LegalCounselApprover != ""
	if prepared.IsApproved && prepared.ApprovedAtTimestamp == nil {
		prepared.ApprovedAtTimestamp = ptr(now)
	}
	prepared.ManifestSHA256 = ComputeWaiverManifestSHA256(
		prepared.FeatureName,
		prepared.CurrentStatus,
		prepared.ProductGMApprover,
		prepared.LegalCounselApprover,
	)
	if prepared.CreatedAt.IsZero() {
		prepared.CreatedAt = now
	}
	prepared.UpdatedAt = now

	q := r.querier()
	if q == nil {
		return r.ensureOffline().createWaiver(prepared)
	}

	created, err := scanWaiver(q.QueryRow(ctx, `
		INSERT INTO deficit_attestation_waivers (
			waiver_id, workspace_id, feature_name, current_status, target_ga_date,
			fallback_mitigation, product_gm_approver, legal_counsel_approver,
			approved_at_timestamp, is_approved, manifest_sha256, created_at, updated_at
		) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
		RETURNING waiver_id, workspace_id, feature_name, current_status, target_ga_date,
		          fallback_mitigation, product_gm_approver, legal_counsel_approver,
		          approved_at_timestamp, is_approved, manifest_sha256, created_at, updated_at
	`, prepared.WaiverID, prepared.WorkspaceID, prepared.FeatureName, prepared.CurrentStatus, prepared.TargetGADate,
		prepared.FallbackMitigation, prepared.ProductGMApprover, prepared.LegalCounselApprover,
		prepared.ApprovedAtTimestamp, prepared.IsApproved, prepared.ManifestSHA256, prepared.CreatedAt, prepared.UpdatedAt))
	if err != nil {
		return nil, fmt.Errorf("create waiver failed: %w", err)
	}
	return created, nil
}

func (r *Repository) SignWaiver(
	ctx context.Context,
	waiverID string,
	approverEmail string,
	role string,
	manifestHashFn func(feature, status, gm, legal string) string,
) (*WaiverRecord, error) {
	if role != "GM" && role != "PRODUCT_GM" && role != "LEGAL" && role != "LEGAL_COUNSEL" {
		return nil, fmt.Errorf("invalid approver role: %s (must be PRODUCT_GM or LEGAL_COUNSEL)", role)
	}
	approverEmail = strings.TrimSpace(approverEmail)
	if approverEmail == "" {
		return nil, errors.New("approver email is required to sign waiver")
	}

	q := r.querier()
	if q == nil {
		return r.ensureOffline().signWaiver(waiverID, approverEmail, role, manifestHashFn)
	}

	if manifestHashFn == nil {
		manifestHashFn = ComputeWaiverManifestSHA256
	}

	// Production Cloud SQL pool path: run row-locked SELECT ... FOR UPDATE and targeted role
	// column UPDATE inside a single transaction to prevent lost updates under concurrent signing.
	if r.db != nil && r.db.Pool != nil {
		tx, err := r.db.Pool.Begin(ctx)
		if err != nil {
			return nil, fmt.Errorf("begin sign waiver transaction failed: %w", err)
		}
		defer func() { _ = tx.Rollback(ctx) }()

		existing, err := scanWaiver(tx.QueryRow(ctx, `
			SELECT waiver_id, workspace_id, feature_name, current_status, target_ga_date,
			       fallback_mitigation, product_gm_approver, legal_counsel_approver,
			       approved_at_timestamp, is_approved, manifest_sha256, created_at, updated_at
			FROM deficit_attestation_waivers
			WHERE waiver_id = $1
			FOR UPDATE
		`, waiverID))
		if err != nil {
			if errors.Is(err, pgx.ErrNoRows) {
				return nil, fmt.Errorf("waiver [%s] not found", waiverID)
			}
			return nil, fmt.Errorf("lock waiver for signing failed: %w", err)
		}

		var roleCol string
		switch role {
		case "GM", "PRODUCT_GM":
			existing.ProductGMApprover = approverEmail
			roleCol = "product_gm_approver"
		case "LEGAL", "LEGAL_COUNSEL":
			existing.LegalCounselApprover = approverEmail
			roleCol = "legal_counsel_approver"
		}

		now := time.Now().UTC()
		existing.IsApproved = existing.ProductGMApprover != "" && existing.LegalCounselApprover != ""
		if existing.IsApproved {
			existing.ApprovedAtTimestamp = ptr(now)
		}
		existing.ManifestSHA256 = manifestHashFn(
			existing.FeatureName,
			existing.CurrentStatus,
			existing.ProductGMApprover,
			existing.LegalCounselApprover,
		)

		updateSQL := fmt.Sprintf(`
			UPDATE deficit_attestation_waivers
			SET %s = $1,
			    is_approved = $2,
			    approved_at_timestamp = $3,
			    manifest_sha256 = $4,
			    updated_at = $5
			WHERE waiver_id = $6
			RETURNING waiver_id, workspace_id, feature_name, current_status, target_ga_date,
			          fallback_mitigation, product_gm_approver, legal_counsel_approver,
			          approved_at_timestamp, is_approved, manifest_sha256, created_at, updated_at
		`, roleCol)

		updated, err := scanWaiver(tx.QueryRow(ctx, updateSQL,
			approverEmail, existing.IsApproved, existing.ApprovedAtTimestamp,
			existing.ManifestSHA256, now, waiverID))
		if err != nil {
			if errors.Is(err, pgx.ErrNoRows) {
				return nil, fmt.Errorf("waiver [%s] not found", waiverID)
			}
			return nil, fmt.Errorf("sign waiver update failed: %w", err)
		}

		if err := tx.Commit(ctx); err != nil {
			return nil, fmt.Errorf("commit sign waiver transaction failed: %w", err)
		}
		return updated, nil
	}

	// Injected DBTX path (e.g., hermetic unit tests with fakeDBTX).
	existing, err := r.GetWaiver(ctx, waiverID)
	if err != nil {
		return nil, err
	}
	if existing == nil {
		return nil, fmt.Errorf("waiver [%s] not found", waiverID)
	}

	switch role {
	case "GM", "PRODUCT_GM":
		existing.ProductGMApprover = approverEmail
	case "LEGAL", "LEGAL_COUNSEL":
		existing.LegalCounselApprover = approverEmail
	}

	now := time.Now().UTC()
	existing.IsApproved = existing.ProductGMApprover != "" && existing.LegalCounselApprover != ""
	if existing.IsApproved {
		existing.ApprovedAtTimestamp = ptr(now)
	}
	existing.ManifestSHA256 = manifestHashFn(
		existing.FeatureName,
		existing.CurrentStatus,
		existing.ProductGMApprover,
		existing.LegalCounselApprover,
	)

	updated, err := scanWaiver(q.QueryRow(ctx, `
		UPDATE deficit_attestation_waivers
		SET product_gm_approver = $1,
		    legal_counsel_approver = $2,
		    is_approved = $3,
		    approved_at_timestamp = $4,
		    manifest_sha256 = $5,
		    updated_at = $6
		WHERE waiver_id = $7
		RETURNING waiver_id, workspace_id, feature_name, current_status, target_ga_date,
		          fallback_mitigation, product_gm_approver, legal_counsel_approver,
		          approved_at_timestamp, is_approved, manifest_sha256, created_at, updated_at
	`, existing.ProductGMApprover, existing.LegalCounselApprover, existing.IsApproved,
		existing.ApprovedAtTimestamp, existing.ManifestSHA256, now, waiverID))
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, fmt.Errorf("waiver [%s] not found", waiverID)
		}
		return nil, fmt.Errorf("sign waiver update failed: %w", err)
	}
	return updated, nil
}

// ---------- Cryptographic Provenance ----------

func (r *Repository) SaveProvenance(ctx context.Context, rec *ProvenanceRecord) (*ProvenanceRecord, error) {
	if rec == nil {
		return nil, errors.New("provenance record cannot be nil")
	}

	prepared := cloneProvenance(rec)
	if prepared.GeneratedAt.IsZero() {
		prepared.GeneratedAt = time.Now().UTC().Truncate(time.Second)
	} else {
		prepared.GeneratedAt = prepared.GeneratedAt.UTC().Truncate(time.Second)
	}

	q := r.querier()
	if q == nil {
		return r.ensureOffline().saveProvenance(prepared), nil
	}

	chunksJSON, err := json.Marshal(prepared.SourceChunks)
	if err != nil {
		return nil, fmt.Errorf("marshal provenance source_chunks failed: %w", err)
	}

	if _, err := q.Exec(ctx, `
		INSERT INTO cryptographic_provenance (
			provenance_id, response_id, model_version, system_prompt_sha256,
			source_chunks_json, grounding_confidence_score, model_armor_passed,
			generated_at, signature_token
		) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
		ON CONFLICT (provenance_id) DO NOTHING
	`, prepared.ProvenanceID, prepared.ResponseID, prepared.ModelVersion, prepared.SystemPromptSHA256,
		string(chunksJSON), prepared.GroundingConfidenceScore, prepared.ModelArmorPassed,
		prepared.GeneratedAt, prepared.SignatureToken); err != nil {
		return nil, fmt.Errorf("save provenance failed: %w", err)
	}
	return prepared, nil
}

func (r *Repository) GetProvenance(ctx context.Context, id string) (*ProvenanceRecord, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().getProvenance(id), nil
	}

	var (
		rec        ProvenanceRecord
		chunksJSON string
	)
	err := q.QueryRow(ctx, `
		SELECT provenance_id, response_id, model_version, system_prompt_sha256,
		       source_chunks_json, grounding_confidence_score, model_armor_passed,
		       generated_at, signature_token
		FROM cryptographic_provenance
		WHERE provenance_id = $1 OR response_id = $1
		ORDER BY generated_at DESC
		LIMIT 1
	`, id).Scan(
		&rec.ProvenanceID,
		&rec.ResponseID,
		&rec.ModelVersion,
		&rec.SystemPromptSHA256,
		&chunksJSON,
		&rec.GroundingConfidenceScore,
		&rec.ModelArmorPassed,
		&rec.GeneratedAt,
		&rec.SignatureToken,
	)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, nil
		}
		return nil, fmt.Errorf("get provenance failed: %w", err)
	}

	rec.GeneratedAt = rec.GeneratedAt.UTC().Truncate(time.Second)
	rec.SourceChunks = []ProvenanceGroundingChunk{}
	if strings.TrimSpace(chunksJSON) != "" {
		if unmarshalErr := json.Unmarshal([]byte(chunksJSON), &rec.SourceChunks); unmarshalErr != nil {
			return nil, fmt.Errorf("unmarshal provenance source_chunks_json failed: %w", unmarshalErr)
		}
	}
	return &rec, nil
}

// ---------- RAG pgvector Chunks ----------

func (r *Repository) UpsertRagChunk(ctx context.Context, chunk *RagDocumentChunk) error {
	if chunk == nil {
		return errors.New("rag chunk cannot be nil")
	}
	if chunk.Embedding == nil {
		return errors.New("rag chunk embedding cannot be nil")
	}
	vec := chunk.Embedding.Slice()
	if err := vector.ValidateVector(vec); err != nil {
		return fmt.Errorf("invalid rag chunk embedding: %w", err)
	}

	if chunk.ID == uuid.Nil {
		chunkKey := chunk.ChunkText
		if chunk.OriginalQuestionText != nil && strings.TrimSpace(*chunk.OriginalQuestionText) != "" {
			chunkKey = *chunk.OriginalQuestionText
		}
		chunk.ID = DeterministicRagChunkID(chunk.SourceDocumentID, chunkKey)
	}
	if strings.TrimSpace(chunk.ChunkType) == "" {
		chunk.ChunkType = "Official_Doc"
	}

	q := r.querier()
	if q == nil {
		r.ensureOffline().upsertRagChunk(chunk)
		return nil
	}

	if _, err := q.Exec(ctx, `
		INSERT INTO rag_document_chunks (
			id, source_document_id, publication_year, product_tag,
			ga_status_at_time_of_writing, chunk_type, source_rfi_title,
			original_question_text, original_answer_text, chunk_text, embedding
		) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
		ON CONFLICT (id) DO UPDATE SET
			source_document_id = EXCLUDED.source_document_id,
			publication_year = EXCLUDED.publication_year,
			product_tag = EXCLUDED.product_tag,
			ga_status_at_time_of_writing = EXCLUDED.ga_status_at_time_of_writing,
			chunk_type = EXCLUDED.chunk_type,
			source_rfi_title = EXCLUDED.source_rfi_title,
			original_question_text = EXCLUDED.original_question_text,
			original_answer_text = EXCLUDED.original_answer_text,
			chunk_text = EXCLUDED.chunk_text,
			embedding = EXCLUDED.embedding
	`, chunk.ID, chunk.SourceDocumentID, chunk.PublicationYear, chunk.ProductTag,
		chunk.GAStatusAtTimeOfWriting, chunk.ChunkType, chunk.SourceRfiTitle,
		chunk.OriginalQuestionText, chunk.OriginalAnswerText, chunk.ChunkText,
		pgvector.NewVector(vec)); err != nil {
		return fmt.Errorf("upsert rag chunk failed: %w", err)
	}
	return nil
}

func (r *Repository) SearchRagChunks(ctx context.Context, queryVec []float32, limit int) ([]RagMatch, error) {
	if err := vector.ValidateFiniteDimensions(queryVec); err != nil {
		return nil, fmt.Errorf("invalid rag search query vector: %w", err)
	}
	// Short-circuit zero vectors so pgvector never computes NaN cosine distances.
	if vector.IsZeroVector(queryVec) {
		return []RagMatch{}, nil
	}
	if limit <= 0 {
		limit = 3
	} else if limit > 50 {
		limit = 50
	}

	q := r.querier()
	if q == nil {
		return r.ensureOffline().searchRagChunks(queryVec, limit), nil
	}

	rows, err := q.Query(ctx, `
		SELECT id, source_document_id, publication_year, product_tag,
		       ga_status_at_time_of_writing, chunk_type, source_rfi_title,
		       original_question_text, original_answer_text, chunk_text,
		       1 - (embedding <=> $1) AS cosine_similarity
		FROM rag_document_chunks
		WHERE embedding IS NOT NULL
		ORDER BY embedding <=> $1
		LIMIT $2
	`, pgvector.NewVector(queryVec), limit)
	if err != nil {
		return nil, fmt.Errorf("search rag chunks query failed: %w", err)
	}
	defer rows.Close()

	matches := make([]RagMatch, 0, limit)
	for rows.Next() {
		var m RagMatch
		var sim float64
		if err := rows.Scan(
			&m.ID,
			&m.SourceDocumentID,
			&m.PublicationYear,
			&m.ProductTag,
			&m.GAStatusAtTimeOfWriting,
			&m.ChunkType,
			&m.SourceRfiTitle,
			&m.OriginalQuestionText,
			&m.OriginalAnswerText,
			&m.ChunkText,
			&sim,
		); err != nil {
			return nil, fmt.Errorf("search rag chunks scan failed: %w", err)
		}
		m.CosineSimilarity = vector.ClampCosineSimilarity(sim)
		matches = append(matches, m)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("search rag chunks iteration failed: %w", err)
	}
	return matches, nil
}

// ---------- RFI Questions ----------

func scanRfiQuestion(row pgx.Row) (*RfiQuestion, error) {
	var q RfiQuestion
	err := row.Scan(
		&q.ID,
		&q.EvaluationID,
		&q.WorkspaceID,
		&q.SectionIdentifier,
		&q.QuestionText,
		&q.AssignedSMEID,
		&q.DraftResponse,
		&q.WorksheetTab,
		&q.SourceRfiTitle,
		&q.SourceQuestionText,
		&q.SourceAnswerText,
		&q.GroundingConfidenceScore,
		&q.OfferedNatively,
		&q.ResponseStatus,
	)
	if err != nil {
		return nil, err
	}
	return &q, nil
}

func (r *Repository) ListRfiQuestions(ctx context.Context, workspaceID *uuid.UUID) ([]*RfiQuestion, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().listRfiQuestions(workspaceID), nil
	}

	var (
		rows pgx.Rows
		err  error
	)
	if workspaceID != nil && *workspaceID != uuid.Nil {
		rows, err = q.Query(ctx, `
			SELECT id, evaluation_id, workspace_id, section_identifier, question_text,
			       assigned_sme_id, draft_response, worksheet_tab, source_rfi_title,
			       source_question_text, source_answer_text, grounding_confidence_score,
			       offered_natively, response_status
			FROM rfi_questions
			WHERE workspace_id = $1
			ORDER BY section_identifier ASC, id ASC
		`, *workspaceID)
	} else {
		rows, err = q.Query(ctx, `
			SELECT id, evaluation_id, workspace_id, section_identifier, question_text,
			       assigned_sme_id, draft_response, worksheet_tab, source_rfi_title,
			       source_question_text, source_answer_text, grounding_confidence_score,
			       offered_natively, response_status
			FROM rfi_questions
			ORDER BY section_identifier ASC, id ASC
		`)
	}
	if err != nil {
		return nil, fmt.Errorf("list rfi questions query failed: %w", err)
	}
	defer rows.Close()

	result := make([]*RfiQuestion, 0)
	for rows.Next() {
		item, scanErr := scanRfiQuestion(rows)
		if scanErr != nil {
			return nil, fmt.Errorf("list rfi questions scan failed: %w", scanErr)
		}
		result = append(result, item)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("list rfi questions iteration failed: %w", err)
	}
	return result, nil
}

func (r *Repository) UpsertRfiQuestions(
	ctx context.Context,
	workspaceID uuid.UUID,
	reportName string,
	items []*RfiQuestion,
) ([]*RfiQuestion, error) {
	if workspaceID == uuid.Nil {
		return nil, errors.New("workspace_id is required to upsert rfi questions")
	}
	reportName = strings.TrimSpace(reportName)
	if reportName == "" {
		reportName = "Universal Analyst Evaluation"
	}
	reportType := truncateRunes(reportName, 150)

	q := r.querier()
	if q == nil {
		return r.ensureOffline().upsertRfiQuestions(workspaceID, items), nil
	}

	// Ensure a matching report_evaluations row exists to satisfy the rfi_questions FK constraint.
	if _, err := q.Exec(ctx, `
		INSERT INTO report_evaluations (
			id, firm_name, report_type, market_definition, submission_deadline, status
		) VALUES ($1, $2, $3, $4, $5, $6)
		ON CONFLICT (id) DO NOTHING
	`, workspaceID, "Industry Analyst Firm", reportType, reportName,
		time.Now().UTC().AddDate(0, 3, 0), "In_Progress"); err != nil {
		return nil, fmt.Errorf("ensure report evaluation for workspace failed: %w", err)
	}

	persisted := make([]*RfiQuestion, 0, len(items))
	for _, item := range items {
		if item == nil {
			continue
		}
		rowID := item.ID
		if rowID == uuid.Nil {
			rowID = uuid.New()
		}
		evalID := item.EvaluationID
		if evalID == uuid.Nil {
			evalID = workspaceID
		}
		offered := item.OfferedNatively
		if strings.TrimSpace(offered) == "" {
			offered = "Yes (Built-in)"
		}
		status := item.ResponseStatus
		if strings.TrimSpace(status) == "" {
			status = "Draft"
		}

		saved, err := scanRfiQuestion(q.QueryRow(ctx, `
			INSERT INTO rfi_questions (
				id, evaluation_id, workspace_id, section_identifier, question_text,
				assigned_sme_id, draft_response, worksheet_tab, source_rfi_title,
				source_question_text, source_answer_text, grounding_confidence_score,
				offered_natively, response_status
			) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
			ON CONFLICT (workspace_id, section_identifier) WHERE workspace_id IS NOT NULL
			DO UPDATE SET
				question_text = EXCLUDED.question_text,
				assigned_sme_id = EXCLUDED.assigned_sme_id,
				draft_response = EXCLUDED.draft_response,
				worksheet_tab = EXCLUDED.worksheet_tab,
				source_rfi_title = EXCLUDED.source_rfi_title,
				source_question_text = EXCLUDED.source_question_text,
				source_answer_text = EXCLUDED.source_answer_text,
				grounding_confidence_score = EXCLUDED.grounding_confidence_score,
				offered_natively = EXCLUDED.offered_natively,
				response_status = EXCLUDED.response_status
			RETURNING id, evaluation_id, workspace_id, section_identifier, question_text,
			          assigned_sme_id, draft_response, worksheet_tab, source_rfi_title,
			          source_question_text, source_answer_text, grounding_confidence_score,
			          offered_natively, response_status
		`, rowID, evalID, workspaceID, item.SectionIdentifier, item.QuestionText,
			item.AssignedSMEID, item.DraftResponse, item.WorksheetTab, item.SourceRfiTitle,
			item.SourceQuestionText, item.SourceAnswerText, item.GroundingConfidenceScore,
			offered, status))
		if err != nil {
			return nil, fmt.Errorf("upsert rfi question [%s] failed: %w", item.SectionIdentifier, err)
		}
		persisted = append(persisted, saved)
	}
	return persisted, nil
}

func (r *Repository) GetRfiQuestion(ctx context.Context, id uuid.UUID) (*RfiQuestion, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().getRfiQuestion(id), nil
	}

	item, err := scanRfiQuestion(q.QueryRow(ctx, `
		SELECT id, evaluation_id, workspace_id, section_identifier, question_text,
		       assigned_sme_id, draft_response, worksheet_tab, source_rfi_title,
		       source_question_text, source_answer_text, grounding_confidence_score,
		       offered_natively, response_status
		FROM rfi_questions
		WHERE id = $1
	`, id))
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, nil
		}
		return nil, fmt.Errorf("get rfi question failed: %w", err)
	}
	return item, nil
}

func (r *Repository) UpdateRfiQuestion(ctx context.Context, id uuid.UUID, updates map[string]interface{}) (*RfiQuestion, error) {
	q := r.querier()
	if q == nil {
		return r.ensureOffline().updateRfiQuestion(id, updates)
	}

	keys := make([]string, 0, len(updates))
	for k := range updates {
		keys = append(keys, k)
	}
	sort.Strings(keys)

	colValues := make(map[string]any, len(keys))
	colOrder := make([]string, 0, len(keys))
	recordCol := func(col string, val any) {
		if _, exists := colValues[col]; !exists {
			colOrder = append(colOrder, col)
		}
		colValues[col] = val
	}

	for _, k := range keys {
		v := updates[k]
		switch k {
		case "assigned_sme", "assigned_sme_id":
			if val, ok := asString(v); ok {
				recordCol("assigned_sme_id", val)
			}
		case "draft_response":
			if val, ok := asString(v); ok {
				recordCol("draft_response", val)
			}
		case "offered_natively":
			if val, ok := asString(v); ok {
				recordCol("offered_natively", val)
			}
		case "status", "response_status":
			if val, ok := asString(v); ok {
				recordCol("response_status", val)
			}
		case "worksheet_tab":
			if val, ok := asString(v); ok {
				recordCol("worksheet_tab", val)
			}
		case "source_rfi_title":
			if val, ok := asString(v); ok {
				recordCol("source_rfi_title", val)
			}
		case "source_question_text":
			if val, ok := asString(v); ok {
				recordCol("source_question_text", val)
			}
		case "source_answer_text":
			if val, ok := asString(v); ok {
				recordCol("source_answer_text", val)
			}
		case "grounding_confidence_score":
			if val, ok := asFloat64(v); ok {
				recordCol("grounding_confidence_score", val)
			}
		}
	}

	if len(colOrder) == 0 {
		existing, err := r.GetRfiQuestion(ctx, id)
		if err != nil {
			return nil, err
		}
		if existing == nil {
			return nil, fmt.Errorf("rfi question not found")
		}
		return existing, nil
	}

	setClauses := make([]string, 0, len(colOrder))
	args := make([]any, 0, len(colOrder)+1)
	for _, col := range colOrder {
		args = append(args, colValues[col])
		setClauses = append(setClauses, fmt.Sprintf("%s = $%d", col, len(args)))
	}
	args = append(args, id)
	whereParam := len(args)

	query := fmt.Sprintf(`
		UPDATE rfi_questions
		SET %s
		WHERE id = $%d
		RETURNING id, evaluation_id, workspace_id, section_identifier, question_text,
		          assigned_sme_id, draft_response, worksheet_tab, source_rfi_title,
		          source_question_text, source_answer_text, grounding_confidence_score,
		          offered_natively, response_status
	`, strings.Join(setClauses, ", "), whereParam)

	updated, err := scanRfiQuestion(q.QueryRow(ctx, query, args...))
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, fmt.Errorf("rfi question not found")
		}
		return nil, fmt.Errorf("update rfi question failed: %w", err)
	}
	return updated, nil
}

func truncateRunes(s string, maxRunes int) string {
	if maxRunes <= 0 {
		return ""
	}
	if utf8.RuneCountInString(s) <= maxRunes {
		return s
	}
	return string([]rune(s)[:maxRunes])
}

// ---------- Type conversion helpers ----------

func asString(v any) (string, bool) {
	switch val := v.(type) {
	case string:
		return val, true
	case *string:
		if val != nil {
			return *val, true
		}
	}
	return "", false
}

func asInt(v any) (int, bool) {
	switch val := v.(type) {
	case int:
		return val, true
	case int32:
		return int(val), true
	case int64:
		return int(val), true
	case float64:
		return int(val), true
	}
	return 0, false
}

func asFloat64(v any) (float64, bool) {
	switch val := v.(type) {
	case float64:
		return val, true
	case float32:
		return float64(val), true
	case int:
		return float64(val), true
	case int64:
		return float64(val), true
	}
	return 0, false
}
