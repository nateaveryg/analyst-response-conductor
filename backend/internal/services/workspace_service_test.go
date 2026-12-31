package services

import (
	"context"
	"errors"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"

	"github.com/google/rficonductorv2/backend/internal/cache"
	"github.com/google/rficonductorv2/backend/internal/db"
)

// spyWorkspaceDBTX implements db.DBTX to verify whether ListWorkspaces / GetWorkspace
// hit the database or are served from cache.
type spyWorkspaceDBTX struct {
	mu           sync.Mutex
	workspaces   []*db.Workspace
	listQueries  atomic.Int64
	getQueries   atomic.Int64
	createWrites atomic.Int64
	updateWrites atomic.Int64
}

func (s *spyWorkspaceDBTX) Exec(ctx context.Context, sql string, arguments ...any) (pgconn.CommandTag, error) {
	return pgconn.CommandTag{}, nil
}

func (s *spyWorkspaceDBTX) Query(ctx context.Context, sql string, args ...any) (pgx.Rows, error) {
	if strings.Contains(sql, "FROM workspaces") {
		s.listQueries.Add(1)
		s.mu.Lock()
		rows := make([]*db.Workspace, 0, len(s.workspaces))
		for _, ws := range s.workspaces {
			rows = append(rows, cloneWorkspaceRow(ws))
		}
		s.mu.Unlock()
		return &fakeWorkspaceRows{rows: rows}, nil
	}
	return &fakeWorkspaceRows{}, nil
}

func (s *spyWorkspaceDBTX) QueryRow(ctx context.Context, sql string, args ...any) pgx.Row {
	if strings.Contains(sql, "FROM workspaces") && strings.Contains(sql, "WHERE id = $1") {
		s.getQueries.Add(1)
		targetID := args[0].(uuid.UUID)
		s.mu.Lock()
		defer s.mu.Unlock()
		for _, ws := range s.workspaces {
			if ws.ID == targetID {
				return &fakeWorkspaceRow{ws: cloneWorkspaceRow(ws)}
			}
		}
		return &fakeWorkspaceRow{err: pgx.ErrNoRows}
	}
	if strings.Contains(sql, "INSERT INTO workspaces") {
		s.createWrites.Add(1)
		ws := &db.Workspace{
			ID:                args[0].(uuid.UUID),
			Name:              args[1].(string),
			ReportType:        args[2].(string),
			Description:       args[3].(*string),
			OwnerEmail:        args[4].(string),
			CoEditorsJSON:     args[5].(string),
			IsDefault:         args[6].(bool),
			CurrentPhase:      args[7].(int),
			LastCompletedStep: args[8].(string),
			LastActionID:      args[9].(*string),
			ContextDataJSON:   args[10].(*string),
			CreatedAt:         args[11].(time.Time),
			UpdatedAt:         args[12].(time.Time),
		}
		s.mu.Lock()
		s.workspaces = append(s.workspaces, cloneWorkspaceRow(ws))
		s.mu.Unlock()
		return &fakeWorkspaceRow{ws: ws}
	}
	if strings.Contains(sql, "UPDATE workspaces") {
		s.updateWrites.Add(1)
		targetID := args[len(args)-1].(uuid.UUID)
		s.mu.Lock()
		defer s.mu.Unlock()
		for _, ws := range s.workspaces {
			if ws.ID == targetID {
				if strings.Contains(sql, "name = $1") {
					ws.Name = args[0].(string)
				}
				ws.UpdatedAt = time.Now().UTC()
				return &fakeWorkspaceRow{ws: cloneWorkspaceRow(ws)}
			}
		}
		return &fakeWorkspaceRow{err: pgx.ErrNoRows}
	}
	return &fakeWorkspaceRow{err: pgx.ErrNoRows}
}

type fakeWorkspaceRow struct {
	ws  *db.Workspace
	err error
}

func (r *fakeWorkspaceRow) Scan(dest ...any) error {
	if r.err != nil {
		return r.err
	}
	*(dest[0].(*uuid.UUID)) = r.ws.ID
	*(dest[1].(*string)) = r.ws.Name
	*(dest[2].(*string)) = r.ws.ReportType
	*(dest[3].(**string)) = r.ws.Description
	*(dest[4].(*string)) = r.ws.OwnerEmail
	*(dest[5].(*string)) = r.ws.CoEditorsJSON
	*(dest[6].(*bool)) = r.ws.IsDefault
	*(dest[7].(*int)) = r.ws.CurrentPhase
	*(dest[8].(*string)) = r.ws.LastCompletedStep
	*(dest[9].(**string)) = r.ws.LastActionID
	*(dest[10].(**string)) = r.ws.ContextDataJSON
	*(dest[11].(*time.Time)) = r.ws.CreatedAt
	*(dest[12].(*time.Time)) = r.ws.UpdatedAt
	return nil
}

type fakeWorkspaceRows struct {
	rows []*db.Workspace
	idx  int
}

func (r *fakeWorkspaceRows) Close()                                       {}
func (r *fakeWorkspaceRows) Err() error                                   { return nil }
func (r *fakeWorkspaceRows) CommandTag() pgconn.CommandTag                { return pgconn.CommandTag{} }
func (r *fakeWorkspaceRows) FieldDescriptions() []pgconn.FieldDescription { return nil }
func (r *fakeWorkspaceRows) Next() bool {
	if r.idx >= len(r.rows) {
		return false
	}
	r.idx++
	return true
}
func (r *fakeWorkspaceRows) Scan(dest ...any) error {
	return (&fakeWorkspaceRow{ws: r.rows[r.idx-1]}).Scan(dest...)
}
func (r *fakeWorkspaceRows) Values() ([]any, error) { return nil, nil }
func (r *fakeWorkspaceRows) RawValues() [][]byte    { return nil }
func (r *fakeWorkspaceRows) Conn() *pgx.Conn        { return nil }

type failingCacheStore struct {
	getErr   error
	setErr   error
	delErr   error
	setCalls atomic.Int64
}

func (f *failingCacheStore) Mode() string                                       { return cache.ModeMemorystore }
func (f *failingCacheStore) Ping(ctx context.Context) (time.Duration, error)    { return 0, f.getErr }
func (f *failingCacheStore) Get(ctx context.Context, k string) (string, bool, error) {
	return "", false, f.getErr
}
func (f *failingCacheStore) Set(ctx context.Context, k, v string, ttl time.Duration) error {
	f.setCalls.Add(1)
	return f.setErr
}
func (f *failingCacheStore) Delete(ctx context.Context, k string) error { return f.delErr }
func (f *failingCacheStore) Close() error                               { return nil }

func strPtr(s string) *string { return &s }

func TestWorkspaceService_CacheHitMultiUserRBACIsolation(t *testing.T) {
	ctx := context.Background()
	now := time.Now().UTC().Truncate(time.Second)

	defaultWS := &db.Workspace{
		ID:                db.DefaultWorkspaceID,
		Name:              "Default Enterprise Workspace",
		ReportType:        "DevSecOps Platforms, 2026",
		Description:       strPtr("Google team workspace"),
		OwnerEmail:        "enterprise-analyst@google.com",
		CoEditorsJSON:     `["*@google.com"]`,
		IsDefault:         true,
		CurrentPhase:      1,
		LastCompletedStep: "Phase 1: Document Intake",
		CreatedAt:         now,
		UpdatedAt:         now,
	}
	aliceWS := &db.Workspace{
		ID:                uuid.New(),
		Name:              "Alice Private Evaluation",
		ReportType:        "Forrester Wave",
		Description:       strPtr("Private workspace"),
		OwnerEmail:        "alice@partner.example",
		CoEditorsJSON:     `["coeditor@partner.example"]`,
		IsDefault:         false,
		CurrentPhase:      2,
		LastCompletedStep: "Phase 2",
		CreatedAt:         now.Add(time.Second),
		UpdatedAt:         now.Add(time.Second),
	}

	spy := &spyWorkspaceDBTX{workspaces: []*db.Workspace{defaultWS, aliceWS}}
	database := db.NewDatabaseWithQuerier(spy)
	repo := db.NewRepository(database)
	svc := NewWorkspaceService(repo)
	store := cache.NewMemoryStore("conductor:test:")
	defer store.Close()
	svc.ConfigureCache(store)

	// 1. Alice triggers cache miss -> populates cache.
	aliceRows, err := svc.ListWorkspaces(ctx, "alice@partner.example")
	if err != nil {
		t.Fatalf("ListWorkspaces(alice) failed: %v", err)
	}
	if spy.listQueries.Load() != 1 {
		t.Fatalf("expected 1 SQL query on cache miss, got %d", spy.listQueries.Load())
	}
	if len(aliceRows) != 2 {
		t.Fatalf("expected 2 workspaces, got %d", len(aliceRows))
	}
	if aliceRows[0].CanEdit {
		t.Errorf("alice should NOT have CanEdit on *@google.com default workspace")
	}
	if !aliceRows[1].CanEdit {
		t.Errorf("alice SHOULD have CanEdit on her own workspace")
	}

	// Mutate returned pointer field to verify cloning prevents cross-caller mutation.
	*aliceRows[1].Description = "MUTATED_BY_CALLER"

	// 2. External observer Bob hits cache -> 0 additional SQL queries, CanEdit=false on ALL rows.
	bobRows, err := svc.ListWorkspaces(ctx, "bob@untrusted.example")
	if err != nil {
		t.Fatalf("ListWorkspaces(bob) failed: %v", err)
	}
	if spy.listQueries.Load() != 1 {
		t.Fatalf("expected cache hit with still 1 SQL query, got %d", spy.listQueries.Load())
	}
	for _, row := range bobRows {
		if row.CanEdit {
			t.Errorf("RBAC leakage: external user bob received CanEdit=true on %q", row.Name)
		}
	}
	if bobRows[1].Description == nil || *bobRows[1].Description != "Private workspace" {
		t.Errorf("expected original cached description preserved, got %v", bobRows[1].Description)
	}

	// 3. Googler Carol hits cache -> CanEdit=true on defaultWS, false on aliceWS.
	carolRows, err := svc.ListWorkspaces(ctx, "carol@google.com")
	if err != nil {
		t.Fatalf("ListWorkspaces(carol) failed: %v", err)
	}
	if spy.listQueries.Load() != 1 {
		t.Fatalf("expected cache hit with still 1 SQL query, got %d", spy.listQueries.Load())
	}
	if !carolRows[0].CanEdit {
		t.Errorf("carol@google.com SHOULD have CanEdit on *@google.com default workspace")
	}
	if carolRows[1].CanEdit {
		t.Errorf("carol@google.com should NOT have CanEdit on alice private workspace")
	}

	// 4. Co-editor hits cache -> CanEdit=true on aliceWS, false on defaultWS.
	coEdRows, err := svc.ListWorkspaces(ctx, "coeditor@partner.example")
	if err != nil {
		t.Fatalf("ListWorkspaces(coeditor) failed: %v", err)
	}
	if coEdRows[0].CanEdit {
		t.Errorf("coeditor should NOT have CanEdit on default workspace")
	}
	if !coEdRows[1].CanEdit {
		t.Errorf("coeditor SHOULD have CanEdit on alice workspace")
	}

	// Verify stored JSON payload itself does not contain CanEdit=true.
	rawCached, hit, err := store.Get(ctx, workspaceListCacheKey)
	if err != nil || !hit {
		t.Fatalf("expected workspaces:list key present in cache, hit=%v err=%v", hit, err)
	}
	if strings.Contains(rawCached, `"can_edit":true`) {
		t.Errorf("cached workspace rows must store neutral can_edit=false, got: %s", rawCached)
	}
}

func TestWorkspaceService_InvalidationOnCreateAndUpdateAndUncachedGet(t *testing.T) {
	ctx := context.Background()
	now := time.Now().UTC().Truncate(time.Second)

	seed := &db.Workspace{
		ID:            db.DefaultWorkspaceID,
		Name:          "Initial Workspace",
		ReportType:    "MQ 2026",
		OwnerEmail:    "owner@google.com",
		CoEditorsJSON: `["*@google.com"]`,
		IsDefault:     true,
		CurrentPhase:  1,
		CreatedAt:     now,
		UpdatedAt:     now,
	}

	spy := &spyWorkspaceDBTX{workspaces: []*db.Workspace{seed}}
	database := db.NewDatabaseWithQuerier(spy)
	repo := db.NewRepository(database)
	svc := NewWorkspaceService(repo)
	store := cache.NewMemoryStore("conductor:test:")
	defer store.Close()
	svc.ConfigureCache(store)

	// Warm cache.
	if _, err := svc.ListWorkspaces(ctx, "owner@google.com"); err != nil {
		t.Fatalf("initial ListWorkspaces failed: %v", err)
	}
	if spy.listQueries.Load() != 1 {
		t.Fatalf("expected 1 SQL list query, got %d", spy.listQueries.Load())
	}

	// CreateWorkspace invalidates workspaces:list.
	created, err := svc.CreateWorkspace(ctx, &db.Workspace{
		Name:       "Second Workspace",
		ReportType: "IDC MarketScape",
	}, "owner@google.com")
	if err != nil {
		t.Fatalf("CreateWorkspace failed: %v", err)
	}
	if _, hit, _ := store.Get(ctx, workspaceListCacheKey); hit {
		t.Errorf("expected cache invalidated immediately after CreateWorkspace")
	}

	rows, err := svc.ListWorkspaces(ctx, "owner@google.com")
	if err != nil {
		t.Fatalf("ListWorkspaces after create failed: %v", err)
	}
	if spy.listQueries.Load() != 2 || len(rows) != 2 {
		t.Fatalf("expected SQL reload with 2 rows after create, queries=%d len=%d", spy.listQueries.Load(), len(rows))
	}

	// UpdateWorkspace invalidates workspaces:list.
	if _, err := svc.UpdateWorkspace(ctx, created.ID, map[string]interface{}{"name": "Renamed Workspace"}); err != nil {
		t.Fatalf("UpdateWorkspace failed: %v", err)
	}
	if _, hit, _ := store.Get(ctx, workspaceListCacheKey); hit {
		t.Errorf("expected cache invalidated immediately after UpdateWorkspace")
	}

	rows, err = svc.ListWorkspaces(ctx, "owner@google.com")
	if err != nil {
		t.Fatalf("ListWorkspaces after update failed: %v", err)
	}
	if spy.listQueries.Load() != 3 {
		t.Fatalf("expected SQL reload after update, queries=%d", spy.listQueries.Load())
	}
	foundRenamed := false
	for _, r := range rows {
		if r.ID == created.ID && r.Name == "Renamed Workspace" {
			foundRenamed = true
		}
	}
	if !foundRenamed {
		t.Errorf("expected updated workspace name 'Renamed Workspace' after invalidation")
	}

	// GetWorkspace ALWAYS queries repository directly (never reads from cache).
	got, err := svc.GetWorkspace(ctx, created.ID, "owner@google.com")
	if err != nil || got == nil {
		t.Fatalf("GetWorkspace failed: ws=%v err=%v", got, err)
	}
	if spy.getQueries.Load() != 1 {
		t.Errorf("expected GetWorkspace to bypass cache and query repository directly, got %d queries", spy.getQueries.Load())
	}
}

func TestWorkspaceService_FallsThroughOnCacheErrorsAndCorruptPayload(t *testing.T) {
	ctx := context.Background()
	database := &db.Database{Pool: nil}
	repo := db.NewRepository(database)
	svc := NewWorkspaceService(repo)

	// 1. Failing Redis store never fails ListWorkspaces, CreateWorkspace, or UpdateWorkspace,
	//    and skips redundant Set when Get already failed with a transport error.
	failing := &failingCacheStore{
		getErr: errors.New("redis connection refused"),
		setErr: errors.New("redis read-only"),
		delErr: errors.New("redis timeout"),
	}
	svc.ConfigureCache(failing)

	rows, err := svc.ListWorkspaces(ctx, "tester@google.com")
	if err != nil || len(rows) == 0 {
		t.Fatalf("expected clean repository fallthrough on cache error, rows=%d err=%v", len(rows), err)
	}
	if failing.setCalls.Load() != 0 {
		t.Errorf("expected Set skipped when Get failed with transport error, got %d Set calls", failing.setCalls.Load())
	}
	created, err := svc.CreateWorkspace(ctx, &db.Workspace{
		Name:       "Fallthrough WS",
		ReportType: "MQ",
	}, "tester@google.com")
	if err != nil || created == nil {
		t.Fatalf("CreateWorkspace should succeed even when cache Delete fails: err=%v", err)
	}
	updated, err := svc.UpdateWorkspace(ctx, created.ID, map[string]interface{}{"name": "Fallthrough WS 2"})
	if err != nil || updated == nil {
		t.Fatalf("UpdateWorkspace should succeed even when cache Delete fails: err=%v", err)
	}

	// 2. Corrupt JSON in cache falls through cleanly and self-heals.
	mem := cache.NewMemoryStore("conductor:test:")
	defer mem.Close()
	_ = mem.Set(ctx, workspaceListCacheKey, "{not-valid-json", time.Minute)
	svc.ConfigureCache(mem)

	rows, err = svc.ListWorkspaces(ctx, "tester@google.com")
	if err != nil || len(rows) < 2 {
		t.Fatalf("expected clean fallthrough on corrupt cache JSON, rows=%d err=%v", len(rows), err)
	}
}
