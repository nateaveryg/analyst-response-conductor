package db

import (
	"context"
	"fmt"
	"log/slog"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
	pgxvec "github.com/pgvector/pgvector-go/pgx"
)

// DBTX defines the narrow PostgreSQL execution contract satisfied directly by *pgxpool.Pool
// in production and by deterministic in-process fakes in unit tests.
type DBTX interface {
	Exec(ctx context.Context, sql string, arguments ...any) (pgconn.CommandTag, error)
	Query(ctx context.Context, sql string, args ...any) (pgx.Rows, error)
	QueryRow(ctx context.Context, sql string, args ...any) pgx.Row
}

var _ DBTX = (*pgxpool.Pool)(nil)

type Database struct {
	Pool    *pgxpool.Pool
	querier DBTX
}

// NewDatabaseWithQuerier creates a Database backed by an injected DBTX (primarily for hermetic SQL tests).
func NewDatabaseWithQuerier(q DBTX) *Database {
	return &Database{querier: q}
}

// Querier returns the active SQL executor (*pgxpool.Pool when connected, injected DBTX in tests,
// or nil when operating in explicit offline mode without DATABASE_URL).
func (d *Database) Querier() DBTX {
	if d == nil {
		return nil
	}
	if d.Pool != nil {
		return d.Pool
	}
	return d.querier
}

func NewDatabase(ctx context.Context, databaseURL string, maxConns int32) (*Database, error) {
	trimmedURL := strings.TrimSpace(databaseURL)
	if trimmedURL == "" {
		slog.Warn("No DATABASE_URL provided, operating in explicit offline repository mode")
		return &Database{Pool: nil}, nil
	}

	// Normalize Python asyncpg / psycopg URLs to standard postgres://
	cleanedURL := strings.Replace(trimmedURL, "postgresql+asyncpg://", "postgres://", 1)
	cleanedURL = strings.Replace(cleanedURL, "postgresql+psycopg2://", "postgres://", 1)

	poolConfig, err := pgxpool.ParseConfig(cleanedURL)
	if err != nil {
		return nil, fmt.Errorf("failed to parse DATABASE_URL: %w", err)
	}

	if maxConns <= 0 {
		maxConns = 10
	}
	poolConfig.MaxConns = maxConns
	poolConfig.MaxConnLifetime = 30 * time.Minute
	poolConfig.MaxConnIdleTime = 5 * time.Minute
	poolConfig.HealthCheckPeriod = 1 * time.Minute

	// Bootstrap pgvector extension on a plain connection BEFORE registering pgvector types
	// on pool connections so fresh databases do not deadlock inside AfterConnect.
	bootCtx, bootCancel := context.WithTimeout(ctx, 5*time.Second)
	defer bootCancel()
	bootConn, err := pgx.ConnectConfig(bootCtx, poolConfig.ConnConfig.Copy())
	if err != nil {
		return nil, fmt.Errorf("failed to connect to PostgreSQL database: %w", err)
	}
	if _, extErr := bootConn.Exec(bootCtx, "CREATE EXTENSION IF NOT EXISTS vector;"); extErr != nil {
		slog.Warn("Bootstrap CREATE EXTENSION vector returned error; continuing to type registration", "error", extErr)
	}
	_ = bootConn.Close(bootCtx)

	poolConfig.AfterConnect = func(connCtx context.Context, conn *pgx.Conn) error {
		if err := pgxvec.RegisterTypes(connCtx, conn); err != nil {
			if _, extErr := conn.Exec(connCtx, "CREATE EXTENSION IF NOT EXISTS vector;"); extErr != nil {
				return fmt.Errorf("failed to register pgvector types (%v) and enable extension: %w", err, extErr)
			}
			if retryErr := pgxvec.RegisterTypes(connCtx, conn); retryErr != nil {
				return fmt.Errorf("failed to register pgvector types after creating extension: %w", retryErr)
			}
		}
		return nil
	}

	pool, err := pgxpool.NewWithConfig(ctx, poolConfig)
	if err != nil {
		return nil, fmt.Errorf("failed to create pgxpool: %w", err)
	}

	pingCtx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	if err := pool.Ping(pingCtx); err != nil {
		pool.Close()
		return nil, fmt.Errorf("failed to ping Cloud SQL PostgreSQL database: %w", err)
	}

	slog.Info("Successfully connected and pinged Cloud SQL PostgreSQL database")
	return &Database{Pool: pool}, nil
}

func (d *Database) Close() {
	if d != nil && d.Pool != nil {
		d.Pool.Close()
	}
}

func (d *Database) Ping(ctx context.Context) error {
	if d == nil {
		return nil
	}
	if d.Pool != nil {
		return d.Pool.Ping(ctx)
	}
	if d.querier != nil {
		var ok int
		return d.querier.QueryRow(ctx, "SELECT 1").Scan(&ok)
	}
	return nil
}

var schemaDDLStatements = []string{
	`CREATE EXTENSION IF NOT EXISTS vector;`,
	`CREATE TABLE IF NOT EXISTS products (
		id UUID PRIMARY KEY,
		name VARCHAR(255) UNIQUE NOT NULL,
		current_ga_date DATE,
		total_revenue_usd NUMERIC(18,2) NOT NULL DEFAULT 0,
		cagr_percentage NUMERIC(8,4) NOT NULL DEFAULT 0,
		enterprise_customer_count INTEGER NOT NULL DEFAULT 0
	);`,
	`CREATE TABLE IF NOT EXISTS report_evaluations (
		id UUID PRIMARY KEY,
		firm_name VARCHAR(100) NOT NULL,
		report_type VARCHAR(150) NOT NULL,
		market_definition TEXT NOT NULL,
		submission_deadline TIMESTAMPTZ NOT NULL,
		status VARCHAR(50) NOT NULL DEFAULT 'Evaluating'
	);`,
	`CREATE TABLE IF NOT EXISTS workspaces (
		id UUID PRIMARY KEY,
		name VARCHAR(255) UNIQUE NOT NULL,
		report_type VARCHAR(150) NOT NULL,
		description TEXT,
		owner_email VARCHAR(255) NOT NULL,
		co_editors_json TEXT NOT NULL DEFAULT '[]',
		is_default BOOLEAN NOT NULL DEFAULT FALSE,
		current_phase INTEGER NOT NULL DEFAULT 1,
		last_completed_step VARCHAR(255) NOT NULL DEFAULT 'Phase 1: Document Intake',
		last_action_id VARCHAR(100) DEFAULT 'open_intake',
		context_data_json TEXT DEFAULT '{}',
		created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
		updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
	);`,
	`CREATE TABLE IF NOT EXISTS saved_artifacts (
		id UUID PRIMARY KEY,
		workspace_id UUID REFERENCES workspaces(id) ON DELETE SET NULL,
		owner_email VARCHAR(255) NOT NULL DEFAULT '',
		title VARCHAR(255) NOT NULL,
		artifact_type VARCHAR(100) NOT NULL,
		summary TEXT NOT NULL DEFAULT '',
		content TEXT NOT NULL,
		metadata_json TEXT,
		created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
		updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
	);`,
	`CREATE TABLE IF NOT EXISTS rfi_questions (
		id UUID PRIMARY KEY,
		evaluation_id UUID NOT NULL REFERENCES report_evaluations(id) ON DELETE CASCADE,
		workspace_id UUID REFERENCES workspaces(id) ON DELETE SET NULL,
		section_identifier VARCHAR(100) NOT NULL,
		question_text TEXT NOT NULL,
		assigned_sme_id VARCHAR(255),
		draft_response TEXT,
		worksheet_tab VARCHAR(150),
		source_rfi_title VARCHAR(255),
		source_question_text TEXT,
		source_answer_text TEXT,
		grounding_confidence_score DOUBLE PRECISION,
		offered_natively VARCHAR(100) NOT NULL DEFAULT 'Yes (Built-in)',
		response_status VARCHAR(50) NOT NULL DEFAULT 'Draft'
	);`,
	`CREATE TABLE IF NOT EXISTS rag_document_chunks (
		id UUID PRIMARY KEY,
		source_document_id VARCHAR(255) NOT NULL,
		publication_year INTEGER NOT NULL,
		product_tag VARCHAR(150) NOT NULL,
		ga_status_at_time_of_writing VARCHAR(50) NOT NULL,
		chunk_type VARCHAR(50) NOT NULL DEFAULT 'Official_Doc',
		source_rfi_title VARCHAR(255),
		original_question_text TEXT,
		original_answer_text TEXT,
		chunk_text TEXT NOT NULL,
		embedding vector(768)
	);`,
	`ALTER TABLE products ADD COLUMN IF NOT EXISTS current_ga_date DATE;`,
	`ALTER TABLE products ADD COLUMN IF NOT EXISTS total_revenue_usd NUMERIC(18,2) NOT NULL DEFAULT 0;`,
	`ALTER TABLE products ADD COLUMN IF NOT EXISTS cagr_percentage NUMERIC(8,4) NOT NULL DEFAULT 0;`,
	`ALTER TABLE products ADD COLUMN IF NOT EXISTS enterprise_customer_count INTEGER NOT NULL DEFAULT 0;`,
	`ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS description TEXT;`,
	`ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS co_editors_json TEXT NOT NULL DEFAULT '[]';`,
	`ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS is_default BOOLEAN NOT NULL DEFAULT FALSE;`,
	`ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS current_phase INTEGER NOT NULL DEFAULT 1;`,
	`ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS last_completed_step VARCHAR(255) NOT NULL DEFAULT 'Phase 1: Document Intake';`,
	`ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS last_action_id VARCHAR(100) DEFAULT 'open_intake';`,
	`ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS context_data_json TEXT DEFAULT '{}';`,
	`ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();`,
	`ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();`,
	`ALTER TABLE saved_artifacts ADD COLUMN IF NOT EXISTS workspace_id UUID;`,
	`ALTER TABLE saved_artifacts ADD COLUMN IF NOT EXISTS owner_email VARCHAR(255) NOT NULL DEFAULT '';`,
	`ALTER TABLE saved_artifacts ADD COLUMN IF NOT EXISTS summary TEXT NOT NULL DEFAULT '';`,
	`ALTER TABLE saved_artifacts ADD COLUMN IF NOT EXISTS metadata_json TEXT;`,
	`ALTER TABLE saved_artifacts ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();`,
	`ALTER TABLE saved_artifacts ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();`,
	`ALTER TABLE rfi_questions ADD COLUMN IF NOT EXISTS workspace_id UUID;`,
	`ALTER TABLE rfi_questions ADD COLUMN IF NOT EXISTS assigned_sme_id VARCHAR(255);`,
	`ALTER TABLE rfi_questions ADD COLUMN IF NOT EXISTS draft_response TEXT;`,
	`ALTER TABLE rfi_questions ADD COLUMN IF NOT EXISTS worksheet_tab VARCHAR(150);`,
	`ALTER TABLE rfi_questions ADD COLUMN IF NOT EXISTS source_rfi_title VARCHAR(255);`,
	`ALTER TABLE rfi_questions ADD COLUMN IF NOT EXISTS source_question_text TEXT;`,
	`ALTER TABLE rfi_questions ADD COLUMN IF NOT EXISTS source_answer_text TEXT;`,
	`ALTER TABLE rfi_questions ADD COLUMN IF NOT EXISTS grounding_confidence_score DOUBLE PRECISION;`,
	`ALTER TABLE rfi_questions ADD COLUMN IF NOT EXISTS offered_natively VARCHAR(100) NOT NULL DEFAULT 'Yes (Built-in)';`,
	`ALTER TABLE rfi_questions ADD COLUMN IF NOT EXISTS response_status VARCHAR(50) NOT NULL DEFAULT 'Draft';`,
	`ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS source_document_id VARCHAR(255) NOT NULL DEFAULT '';`,
	`ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS publication_year INTEGER NOT NULL DEFAULT 2026;`,
	`ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS product_tag VARCHAR(150) NOT NULL DEFAULT 'Google Cloud';`,
	`ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS ga_status_at_time_of_writing VARCHAR(50) NOT NULL DEFAULT 'GA';`,
	`ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS chunk_type VARCHAR(50) NOT NULL DEFAULT 'Official_Doc';`,
	`ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS source_rfi_title VARCHAR(255);`,
	`ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS original_question_text TEXT;`,
	`ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS original_answer_text TEXT;`,
	`ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS chunk_text TEXT NOT NULL DEFAULT '';`,
	`ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS embedding vector(768);`,
	`CREATE INDEX IF NOT EXISTS ix_rag_document_chunks_embedding_hnsw ON rag_document_chunks USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);`,
	`CREATE INDEX IF NOT EXISTS ix_rag_document_chunks_source_doc_id ON rag_document_chunks (source_document_id);`,
	`CREATE UNIQUE INDEX IF NOT EXISTS ux_rfi_questions_workspace_section ON rfi_questions (workspace_id, section_identifier) WHERE workspace_id IS NOT NULL;`,
	`CREATE TABLE IF NOT EXISTS deficit_attestation_waivers (
		waiver_id VARCHAR(128) PRIMARY KEY,
		workspace_id VARCHAR(128) NOT NULL,
		feature_name VARCHAR(255) NOT NULL,
		current_status VARCHAR(64) NOT NULL,
		target_ga_date VARCHAR(64) NOT NULL DEFAULT '',
		fallback_mitigation TEXT NOT NULL DEFAULT '',
		product_gm_approver VARCHAR(255) NOT NULL DEFAULT '',
		legal_counsel_approver VARCHAR(255) NOT NULL DEFAULT '',
		approved_at_timestamp TIMESTAMPTZ,
		is_approved BOOLEAN NOT NULL DEFAULT FALSE,
		manifest_sha256 VARCHAR(128) NOT NULL DEFAULT '',
		created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
		updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
	);`,
	`CREATE TABLE IF NOT EXISTS cryptographic_provenance (
		provenance_id VARCHAR(128) PRIMARY KEY,
		response_id VARCHAR(128) NOT NULL,
		model_version VARCHAR(128) NOT NULL,
		system_prompt_sha256 VARCHAR(128) NOT NULL,
		source_chunks_json TEXT NOT NULL DEFAULT '[]',
		grounding_confidence_score DOUBLE PRECISION NOT NULL,
		model_armor_passed BOOLEAN NOT NULL DEFAULT TRUE,
		generated_at TIMESTAMPTZ NOT NULL,
		signature_token VARCHAR(128) NOT NULL
	);`,
	`CREATE INDEX IF NOT EXISTS ix_cryptographic_provenance_response_id ON cryptographic_provenance (response_id);`,
}

// EnsureSchema executes idempotent PostgreSQL + pgvector DDL statements to prepare
// all Cloud SQL tables, indexes, and defensive column migrations.
func (d *Database) EnsureSchema(ctx context.Context) error {
	q := d.Querier()
	if q == nil {
		return nil
	}
	for i, stmt := range schemaDDLStatements {
		if _, err := q.Exec(ctx, stmt); err != nil {
			return fmt.Errorf("schema migration statement %d failed: %w", i+1, err)
		}
	}
	return nil
}
