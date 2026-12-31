package db

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"math"
	"reflect"
	"sort"
	"strings"
	"sync"
	"testing"
	"time"
	"unicode/utf8"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"github.com/pgvector/pgvector-go"

	"github.com/google/rficonductorv2/backend/internal/vector"
)

type recordedSQL struct {
	op   string
	sql  string
	args []any
}

type fakeRow struct {
	vals []any
	err  error
}

func (r *fakeRow) Scan(dest ...any) error {
	if r.err != nil {
		return r.err
	}
	if len(dest) != len(r.vals) {
		return fmt.Errorf("fakeRow.Scan: dest count %d != value count %d", len(dest), len(r.vals))
	}
	for i := range dest {
		if err := assignValue(dest[i], r.vals[i]); err != nil {
			return fmt.Errorf("fakeRow.Scan col %d: %w", i, err)
		}
	}
	return nil
}

type fakeRows struct {
	rows   [][]any
	idx    int
	closed bool
	err    error
}

func (r *fakeRows) Close()                                       { r.closed = true }
func (r *fakeRows) Err() error                                   { return r.err }
func (r *fakeRows) CommandTag() pgconn.CommandTag                { return pgconn.NewCommandTag("SELECT") }
func (r *fakeRows) FieldDescriptions() []pgconn.FieldDescription { return nil }
func (r *fakeRows) Conn() *pgx.Conn                              { return nil }
func (r *fakeRows) RawValues() [][]byte                          { return nil }
func (r *fakeRows) Values() ([]any, error) {
	if r.idx <= 0 || r.idx > len(r.rows) {
		return nil, errors.New("no current row")
	}
	return r.rows[r.idx-1], nil
}
func (r *fakeRows) Next() bool {
	if r.closed || r.idx >= len(r.rows) {
		return false
	}
	r.idx++
	return true
}
func (r *fakeRows) Scan(dest ...any) error {
	if r.idx <= 0 || r.idx > len(r.rows) {
		return errors.New("fakeRows.Scan called without active row")
	}
	return (&fakeRow{vals: r.rows[r.idx-1]}).Scan(dest...)
}

func assignValue(dest any, src any) error {
	dv := reflect.ValueOf(dest)
	if dv.Kind() != reflect.Ptr || dv.IsNil() {
		return fmt.Errorf("dest must be non-nil pointer, got %T", dest)
	}
	elem := dv.Elem()
	if src == nil {
		elem.Set(reflect.Zero(elem.Type()))
		return nil
	}
	sv := reflect.ValueOf(src)
	if sv.Kind() == reflect.Ptr {
		if sv.IsNil() {
			elem.Set(reflect.Zero(elem.Type()))
			return nil
		}
		if elem.Kind() == reflect.Ptr {
			cp := reflect.New(elem.Type().Elem())
			cp.Elem().Set(sv.Elem())
			elem.Set(cp)
			return nil
		}
		sv = sv.Elem()
	}
	if elem.Kind() == reflect.Ptr {
		cp := reflect.New(elem.Type().Elem())
		if sv.Type().AssignableTo(elem.Type().Elem()) {
			cp.Elem().Set(sv)
			elem.Set(cp)
			return nil
		}
		return fmt.Errorf("cannot assign %T to %T", src, dest)
	}
	if sv.Type().AssignableTo(elem.Type()) {
		elem.Set(sv)
		return nil
	}
	if sv.Type().ConvertibleTo(elem.Type()) {
		elem.Set(sv.Convert(elem.Type()))
		return nil
	}
	return fmt.Errorf("cannot assign %T to %T", src, dest)
}

// fakeDBTX simulates PostgreSQL + pgvector tables in-process so tests verify
// real parameterized SQL queries, conflict clauses, error propagation, and
// persistence across separate Repository instances (simulated container restart).
type fakeDBTX struct {
	mu           sync.Mutex
	calls        []recordedSQL
	failErr      error
	failContains string

	workspaces  map[uuid.UUID]*Workspace
	artifacts   map[uuid.UUID]*SavedArtifact
	products    map[uuid.UUID]*Product
	waivers     map[string]*WaiverRecord
	provenance  map[string]*provenanceSQLRow
	ragChunks   map[uuid.UUID]*RagDocumentChunk
	evaluations map[uuid.UUID]string
	rfi         map[uuid.UUID]*RfiQuestion

	forceSearchSimilarity *float64
}

type provenanceSQLRow struct {
	provenanceID string
	responseID   string
	modelVersion string
	promptSHA256 string
	chunksJSON   string
	score        float64
	armorPassed  bool
	generatedAt  time.Time
	signature    string
}

func newFakeDBTX() *fakeDBTX {
	return &fakeDBTX{
		workspaces:  make(map[uuid.UUID]*Workspace),
		artifacts:   make(map[uuid.UUID]*SavedArtifact),
		products:    make(map[uuid.UUID]*Product),
		waivers:     make(map[string]*WaiverRecord),
		provenance:  make(map[string]*provenanceSQLRow),
		ragChunks:   make(map[uuid.UUID]*RagDocumentChunk),
		evaluations: make(map[uuid.UUID]string),
		rfi:         make(map[uuid.UUID]*RfiQuestion),
	}
}

func (f *fakeDBTX) checkError(sql string) error {
	if f.failErr == nil {
		return nil
	}
	if f.failContains == "" || strings.Contains(strings.ToUpper(sql), strings.ToUpper(f.failContains)) {
		return f.failErr
	}
	return nil
}

func (f *fakeDBTX) record(op, sql string, args []any) {
	cp := make([]any, len(args))
	copy(cp, args)
	f.calls = append(f.calls, recordedSQL{op: op, sql: sql, args: cp})
}

func (f *fakeDBTX) recordedQueries() []recordedSQL {
	f.mu.Lock()
	defer f.mu.Unlock()
	out := make([]recordedSQL, len(f.calls))
	copy(out, f.calls)
	return out
}

func (f *fakeDBTX) Exec(_ context.Context, sql string, args ...any) (pgconn.CommandTag, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.record("Exec", sql, args)
	if err := f.checkError(sql); err != nil {
		return pgconn.CommandTag{}, err
	}

	norm := strings.ToUpper(strings.TrimSpace(sql))
	switch {
	case strings.HasPrefix(norm, "CREATE "), strings.HasPrefix(norm, "ALTER "):
		return pgconn.NewCommandTag("DDL"), nil

	case strings.Contains(norm, "INSERT INTO WORKSPACES"):
		ws := workspaceFromArgs(args)
		if _, exists := f.workspaces[ws.ID]; !exists {
			f.workspaces[ws.ID] = ws
			return pgconn.NewCommandTag("INSERT 0 1"), nil
		}
		return pgconn.NewCommandTag("INSERT 0 0"), nil

	case strings.Contains(norm, "UPDATE WORKSPACES"):
		coEditors := args[0].(string)
		updated := int64(0)
		for _, ws := range f.workspaces {
			if ws.IsDefault && !strings.Contains(ws.CoEditorsJSON, "*@google.com") {
				ws.CoEditorsJSON = coEditors
				updated++
			}
		}
		return pgconn.NewCommandTag(fmt.Sprintf("UPDATE %d", updated)), nil

	case strings.Contains(norm, "INSERT INTO PRODUCTS"):
		p := &Product{
			ID:                      args[0].(uuid.UUID),
			Name:                    args[1].(string),
			CurrentGADate:           cloneTimePtr(args[2].(*time.Time)),
			TotalRevenueUSD:         args[3].(float64),
			CAGRPercentage:          args[4].(float64),
			EnterpriseCustomerCount: args[5].(int),
		}
		if _, exists := f.products[p.ID]; !exists {
			f.products[p.ID] = p
			return pgconn.NewCommandTag("INSERT 0 1"), nil
		}
		return pgconn.NewCommandTag("INSERT 0 0"), nil

	case strings.Contains(norm, "INSERT INTO DEFICIT_ATTESTATION_WAIVERS"):
		w := waiverFromArgs(args)
		if _, exists := f.waivers[w.WaiverID]; !exists {
			f.waivers[w.WaiverID] = w
			return pgconn.NewCommandTag("INSERT 0 1"), nil
		}
		return pgconn.NewCommandTag("INSERT 0 0"), nil

	case strings.Contains(norm, "INSERT INTO CRYPTOGRAPHIC_PROVENANCE"):
		row := &provenanceSQLRow{
			provenanceID: args[0].(string),
			responseID:   args[1].(string),
			modelVersion: args[2].(string),
			promptSHA256: args[3].(string),
			chunksJSON:   args[4].(string),
			score:        args[5].(float64),
			armorPassed:  args[6].(bool),
			generatedAt:  args[7].(time.Time),
			signature:    args[8].(string),
		}
		if _, exists := f.provenance[row.provenanceID]; !exists {
			f.provenance[row.provenanceID] = row
			return pgconn.NewCommandTag("INSERT 0 1"), nil
		}
		return pgconn.NewCommandTag("INSERT 0 0"), nil

	case strings.Contains(norm, "INSERT INTO RAG_DOCUMENT_CHUNKS"):
		vec := args[10].(pgvector.Vector)
		vecCopy := pgvector.NewVector(append([]float32(nil), vec.Slice()...))
		c := &RagDocumentChunk{
			ID:                      args[0].(uuid.UUID),
			SourceDocumentID:        args[1].(string),
			PublicationYear:         args[2].(int),
			ProductTag:              args[3].(string),
			GAStatusAtTimeOfWriting: args[4].(string),
			ChunkType:               args[5].(string),
			SourceRfiTitle:          cloneStringPtr(args[6].(*string)),
			OriginalQuestionText:    cloneStringPtr(args[7].(*string)),
			OriginalAnswerText:      cloneStringPtr(args[8].(*string)),
			ChunkText:               args[9].(string),
			Embedding:               &vecCopy,
		}
		if strings.Contains(norm, "DO NOTHING") {
			if _, exists := f.ragChunks[c.ID]; !exists {
				f.ragChunks[c.ID] = c
				return pgconn.NewCommandTag("INSERT 0 1"), nil
			}
			return pgconn.NewCommandTag("INSERT 0 0"), nil
		}
		f.ragChunks[c.ID] = c
		return pgconn.NewCommandTag("INSERT 0 1"), nil

	case strings.Contains(norm, "INSERT INTO REPORT_EVALUATIONS"):
		id := args[0].(uuid.UUID)
		if _, exists := f.evaluations[id]; !exists {
			f.evaluations[id] = args[2].(string)
			return pgconn.NewCommandTag("INSERT 0 1"), nil
		}
		return pgconn.NewCommandTag("INSERT 0 0"), nil

	case strings.Contains(norm, "DELETE FROM SAVED_ARTIFACTS"):
		id := args[0].(uuid.UUID)
		if _, ok := f.artifacts[id]; ok {
			delete(f.artifacts, id)
			return pgconn.NewCommandTag("DELETE 1"), nil
		}
		return pgconn.NewCommandTag("DELETE 0"), nil

	default:
		return pgconn.CommandTag{}, fmt.Errorf("unexpected Exec SQL: %s", sql)
	}
}

func (f *fakeDBTX) Query(_ context.Context, sql string, args ...any) (pgx.Rows, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.record("Query", sql, args)
	if err := f.checkError(sql); err != nil {
		return nil, err
	}

	norm := strings.ToUpper(strings.TrimSpace(sql))
	switch {
	case strings.Contains(norm, "FROM WORKSPACES"):
		items := make([]*Workspace, 0, len(f.workspaces))
		for _, ws := range f.workspaces {
			items = append(items, cloneWorkspace(ws))
		}
		sort.Slice(items, func(i, j int) bool {
			if items[i].IsDefault != items[j].IsDefault {
				return items[i].IsDefault
			}
			return items[i].ID.String() < items[j].ID.String()
		})
		rows := make([][]any, 0, len(items))
		for _, ws := range items {
			rows = append(rows, workspaceToRow(ws))
		}
		return &fakeRows{rows: rows}, nil

	case strings.Contains(norm, "FROM SAVED_ARTIFACTS"):
		var filterType *string
		var filterWS *uuid.UUID
		for _, a := range args {
			switch v := a.(type) {
			case string:
				s := v
				filterType = &s
			case uuid.UUID:
				id := v
				filterWS = &id
			}
		}
		items := make([]*SavedArtifact, 0, len(f.artifacts))
		for _, art := range f.artifacts {
			if filterType != nil && art.ArtifactType != *filterType {
				continue
			}
			if filterWS != nil && (art.WorkspaceID == nil || *art.WorkspaceID != *filterWS) {
				continue
			}
			items = append(items, cloneArtifact(art))
		}
		rows := make([][]any, 0, len(items))
		for _, art := range items {
			rows = append(rows, artifactToRow(art))
		}
		return &fakeRows{rows: rows}, nil

	case strings.Contains(norm, "FROM PRODUCTS"):
		items := make([]*Product, 0, len(f.products))
		for _, p := range f.products {
			items = append(items, cloneProduct(p))
		}
		sort.Slice(items, func(i, j int) bool { return items[i].Name < items[j].Name })
		rows := make([][]any, 0, len(items))
		for _, p := range items {
			rows = append(rows, []any{p.ID, p.Name, p.CurrentGADate, p.TotalRevenueUSD, p.CAGRPercentage, p.EnterpriseCustomerCount})
		}
		return &fakeRows{rows: rows}, nil

	case strings.Contains(norm, "FROM DEFICIT_ATTESTATION_WAIVERS"):
		var wsFilter string
		if len(args) == 1 {
			wsFilter = args[0].(string)
		}
		items := make([]*WaiverRecord, 0, len(f.waivers))
		for _, w := range f.waivers {
			if wsFilter != "" && w.WorkspaceID != wsFilter {
				continue
			}
			items = append(items, cloneWaiver(w))
		}
		sort.Slice(items, func(i, j int) bool { return items[i].WaiverID < items[j].WaiverID })
		rows := make([][]any, 0, len(items))
		for _, w := range items {
			rows = append(rows, waiverToRow(w))
		}
		return &fakeRows{rows: rows}, nil

	case strings.Contains(norm, "FROM RAG_DOCUMENT_CHUNKS"):
		qVec := args[0].(pgvector.Vector).Slice()
		limit := args[1].(int)
		type scored struct {
			c   *RagDocumentChunk
			sim float64
		}
		list := make([]scored, 0, len(f.ragChunks))
		for _, c := range f.ragChunks {
			if c.Embedding == nil {
				continue
			}
			sim := vector.CosineSimilarity(qVec, c.Embedding.Slice())
			if f.forceSearchSimilarity != nil {
				sim = *f.forceSearchSimilarity
			}
			list = append(list, scored{c: cloneRagChunk(c), sim: sim})
		}
		sort.Slice(list, func(i, j int) bool {
			if list[i].sim != list[j].sim {
				return list[i].sim > list[j].sim
			}
			return list[i].c.SourceDocumentID < list[j].c.SourceDocumentID
		})
		if len(list) > limit {
			list = list[:limit]
		}
		rows := make([][]any, 0, len(list))
		for _, item := range list {
			c := item.c
			rows = append(rows, []any{
				c.ID, c.SourceDocumentID, c.PublicationYear, c.ProductTag,
				c.GAStatusAtTimeOfWriting, c.ChunkType, c.SourceRfiTitle,
				c.OriginalQuestionText, c.OriginalAnswerText, c.ChunkText,
				item.sim,
			})
		}
		return &fakeRows{rows: rows}, nil

	case strings.Contains(norm, "FROM RFI_QUESTIONS"):
		var wsFilter *uuid.UUID
		if len(args) == 1 {
			id := args[0].(uuid.UUID)
			wsFilter = &id
		}
		items := make([]*RfiQuestion, 0, len(f.rfi))
		for _, q := range f.rfi {
			if wsFilter != nil && (q.WorkspaceID == nil || *q.WorkspaceID != *wsFilter) {
				continue
			}
			items = append(items, cloneRfiQuestion(q))
		}
		sort.Slice(items, func(i, j int) bool { return items[i].SectionIdentifier < items[j].SectionIdentifier })
		rows := make([][]any, 0, len(items))
		for _, q := range items {
			rows = append(rows, rfiToRow(q))
		}
		return &fakeRows{rows: rows}, nil

	default:
		return nil, fmt.Errorf("unexpected Query SQL: %s", sql)
	}
}

func (f *fakeDBTX) QueryRow(_ context.Context, sql string, args ...any) pgx.Row {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.record("QueryRow", sql, args)
	if err := f.checkError(sql); err != nil {
		return &fakeRow{err: err}
	}

	norm := strings.ToUpper(strings.TrimSpace(sql))
	switch {
	case norm == "SELECT 1":
		return &fakeRow{vals: []any{1}}

	case strings.Contains(norm, "FROM WORKSPACES") && strings.Contains(norm, "WHERE ID = $1"):
		id := args[0].(uuid.UUID)
		ws, ok := f.workspaces[id]
		if !ok {
			return &fakeRow{err: pgx.ErrNoRows}
		}
		return &fakeRow{vals: workspaceToRow(cloneWorkspace(ws))}

	case strings.Contains(norm, "INSERT INTO WORKSPACES"):
		ws := workspaceFromArgs(args)
		f.workspaces[ws.ID] = ws
		return &fakeRow{vals: workspaceToRow(cloneWorkspace(ws))}

	case strings.Contains(norm, "UPDATE WORKSPACES"):
		id := args[len(args)-1].(uuid.UUID)
		ws, ok := f.workspaces[id]
		if !ok {
			return &fakeRow{err: pgx.ErrNoRows}
		}
		applySetColumns(sql, args[:len(args)-1], func(col string, val any) {
			switch col {
			case "name":
				ws.Name = val.(string)
			case "report_type":
				ws.ReportType = val.(string)
			case "description":
				ws.Description = ptr(val.(string))
			case "current_phase":
				ws.CurrentPhase = val.(int)
			case "last_completed_step":
				ws.LastCompletedStep = val.(string)
			case "last_action_id":
				ws.LastActionID = ptr(val.(string))
			case "context_data_json":
				ws.ContextDataJSON = ptr(val.(string))
			case "co_editors_json":
				ws.CoEditorsJSON = val.(string)
			case "updated_at":
				ws.UpdatedAt = val.(time.Time)
			}
		})
		return &fakeRow{vals: workspaceToRow(cloneWorkspace(ws))}

	case strings.Contains(norm, "FROM SAVED_ARTIFACTS") && strings.Contains(norm, "WHERE ID = $1"):
		id := args[0].(uuid.UUID)
		art, ok := f.artifacts[id]
		if !ok {
			return &fakeRow{err: pgx.ErrNoRows}
		}
		return &fakeRow{vals: artifactToRow(cloneArtifact(art))}

	case strings.Contains(norm, "INSERT INTO SAVED_ARTIFACTS"):
		art := &SavedArtifact{
			ID:           args[0].(uuid.UUID),
			WorkspaceID:  cloneUUIDPtr(args[1].(*uuid.UUID)),
			OwnerEmail:   args[2].(string),
			Title:        args[3].(string),
			ArtifactType: args[4].(string),
			Summary:      args[5].(string),
			Content:      args[6].(string),
			MetadataJSON: cloneStringPtr(args[7].(*string)),
			CreatedAt:    args[8].(time.Time),
			UpdatedAt:    args[9].(time.Time),
		}
		f.artifacts[art.ID] = art
		return &fakeRow{vals: artifactToRow(cloneArtifact(art))}

	case strings.Contains(norm, "UPDATE SAVED_ARTIFACTS"):
		id := args[len(args)-1].(uuid.UUID)
		art, ok := f.artifacts[id]
		if !ok {
			return &fakeRow{err: pgx.ErrNoRows}
		}
		applySetColumns(sql, args[:len(args)-1], func(col string, val any) {
			switch col {
			case "title":
				art.Title = val.(string)
			case "artifact_type":
				art.ArtifactType = val.(string)
			case "summary":
				art.Summary = val.(string)
			case "content":
				art.Content = val.(string)
			case "metadata_json":
				art.MetadataJSON = ptr(val.(string))
			case "updated_at":
				art.UpdatedAt = val.(time.Time)
			}
		})
		return &fakeRow{vals: artifactToRow(cloneArtifact(art))}

	case strings.Contains(norm, "FROM DEFICIT_ATTESTATION_WAIVERS") && strings.Contains(norm, "WHERE WAIVER_ID = $1"):
		id := args[0].(string)
		w, ok := f.waivers[id]
		if !ok {
			return &fakeRow{err: pgx.ErrNoRows}
		}
		return &fakeRow{vals: waiverToRow(cloneWaiver(w))}

	case strings.Contains(norm, "INSERT INTO DEFICIT_ATTESTATION_WAIVERS"):
		w := waiverFromArgs(args)
		f.waivers[w.WaiverID] = w
		return &fakeRow{vals: waiverToRow(cloneWaiver(w))}

	case strings.Contains(norm, "UPDATE DEFICIT_ATTESTATION_WAIVERS"):
		id := args[6].(string)
		w, ok := f.waivers[id]
		if !ok {
			return &fakeRow{err: pgx.ErrNoRows}
		}
		w.ProductGMApprover = args[0].(string)
		w.LegalCounselApprover = args[1].(string)
		w.IsApproved = args[2].(bool)
		w.ApprovedAtTimestamp = cloneTimePtr(args[3].(*time.Time))
		w.ManifestSHA256 = args[4].(string)
		w.UpdatedAt = args[5].(time.Time)
		return &fakeRow{vals: waiverToRow(cloneWaiver(w))}

	case strings.Contains(norm, "FROM CRYPTOGRAPHIC_PROVENANCE"):
		id := args[0].(string)
		var best *provenanceSQLRow
		for _, rec := range f.provenance {
			if rec.provenanceID == id || rec.responseID == id {
				if best == nil || rec.generatedAt.After(best.generatedAt) {
					best = rec
				}
			}
		}
		if best == nil {
			return &fakeRow{err: pgx.ErrNoRows}
		}
		return &fakeRow{vals: []any{
			best.provenanceID, best.responseID, best.modelVersion, best.promptSHA256,
			best.chunksJSON, best.score, best.armorPassed, best.generatedAt, best.signature,
		}}

	case strings.Contains(norm, "INSERT INTO RFI_QUESTIONS"):
		wsID := args[2].(uuid.UUID)
		secID := args[3].(string)
		q := &RfiQuestion{
			ID:                       args[0].(uuid.UUID),
			EvaluationID:             args[1].(uuid.UUID),
			WorkspaceID:              ptr(wsID),
			SectionIdentifier:        secID,
			QuestionText:             args[4].(string),
			AssignedSMEID:            cloneStringPtr(args[5].(*string)),
			DraftResponse:            cloneStringPtr(args[6].(*string)),
			WorksheetTab:             cloneStringPtr(args[7].(*string)),
			SourceRfiTitle:           cloneStringPtr(args[8].(*string)),
			SourceQuestionText:       cloneStringPtr(args[9].(*string)),
			SourceAnswerText:         cloneStringPtr(args[10].(*string)),
			GroundingConfidenceScore: cloneFloat64Ptr(args[11].(*float64)),
			OfferedNatively:          args[12].(string),
			ResponseStatus:           args[13].(string),
		}
		// Enforce partial unique index (workspace_id, section_identifier) WHERE workspace_id IS NOT NULL
		for existingID, existing := range f.rfi {
			if existing.WorkspaceID != nil && *existing.WorkspaceID == wsID && existing.SectionIdentifier == secID {
				q.ID = existingID
				break
			}
		}
		f.rfi[q.ID] = q
		return &fakeRow{vals: rfiToRow(cloneRfiQuestion(q))}

	case strings.Contains(norm, "FROM RFI_QUESTIONS") && strings.Contains(norm, "WHERE ID = $1"):
		id := args[0].(uuid.UUID)
		q, ok := f.rfi[id]
		if !ok {
			return &fakeRow{err: pgx.ErrNoRows}
		}
		return &fakeRow{vals: rfiToRow(cloneRfiQuestion(q))}

	case strings.Contains(norm, "UPDATE RFI_QUESTIONS"):
		id := args[len(args)-1].(uuid.UUID)
		q, ok := f.rfi[id]
		if !ok {
			return &fakeRow{err: pgx.ErrNoRows}
		}
		applySetColumns(sql, args[:len(args)-1], func(col string, val any) {
			switch col {
			case "assigned_sme_id":
				q.AssignedSMEID = ptr(val.(string))
			case "draft_response":
				q.DraftResponse = ptr(val.(string))
			case "offered_natively":
				q.OfferedNatively = val.(string)
			case "response_status":
				q.ResponseStatus = val.(string)
			case "worksheet_tab":
				q.WorksheetTab = ptr(val.(string))
			case "source_rfi_title":
				q.SourceRfiTitle = ptr(val.(string))
			case "source_question_text":
				q.SourceQuestionText = ptr(val.(string))
			case "source_answer_text":
				q.SourceAnswerText = ptr(val.(string))
			case "grounding_confidence_score":
				q.GroundingConfidenceScore = ptr(val.(float64))
			}
		})
		return &fakeRow{vals: rfiToRow(cloneRfiQuestion(q))}

	default:
		return &fakeRow{err: fmt.Errorf("unexpected QueryRow SQL: %s", sql)}
	}
}

func applySetColumns(sql string, setArgs []any, apply func(col string, val any)) {
	upper := strings.ToUpper(sql)
	setIdx := strings.Index(upper, "SET ")
	whereIdx := strings.Index(upper, "WHERE ")
	if setIdx == -1 || whereIdx == -1 || whereIdx <= setIdx {
		return
	}
	setBody := sql[setIdx+4 : whereIdx]
	parts := strings.Split(setBody, ",")
	for i, part := range parts {
		eq := strings.Index(part, "=")
		if eq == -1 || i >= len(setArgs) {
			continue
		}
		col := strings.TrimSpace(part[:eq])
		apply(col, setArgs[i])
	}
}

func workspaceFromArgs(args []any) *Workspace {
	return &Workspace{
		ID:                args[0].(uuid.UUID),
		Name:              args[1].(string),
		ReportType:        args[2].(string),
		Description:       cloneStringPtr(args[3].(*string)),
		OwnerEmail:        args[4].(string),
		CoEditorsJSON:     args[5].(string),
		IsDefault:         args[6].(bool),
		CurrentPhase:      args[7].(int),
		LastCompletedStep: args[8].(string),
		LastActionID:      cloneStringPtr(args[9].(*string)),
		ContextDataJSON:   cloneStringPtr(args[10].(*string)),
		CreatedAt:         args[11].(time.Time),
		UpdatedAt:         args[12].(time.Time),
	}
}

func workspaceToRow(ws *Workspace) []any {
	return []any{
		ws.ID, ws.Name, ws.ReportType, ws.Description, ws.OwnerEmail, ws.CoEditorsJSON,
		ws.IsDefault, ws.CurrentPhase, ws.LastCompletedStep, ws.LastActionID,
		ws.ContextDataJSON, ws.CreatedAt, ws.UpdatedAt,
	}
}

func artifactToRow(a *SavedArtifact) []any {
	return []any{
		a.ID, a.WorkspaceID, a.OwnerEmail, a.Title, a.ArtifactType,
		a.Summary, a.Content, a.MetadataJSON, a.CreatedAt, a.UpdatedAt,
	}
}

func waiverFromArgs(args []any) *WaiverRecord {
	return &WaiverRecord{
		WaiverID:             args[0].(string),
		WorkspaceID:          args[1].(string),
		FeatureName:          args[2].(string),
		CurrentStatus:        args[3].(string),
		TargetGADate:         args[4].(string),
		FallbackMitigation:   args[5].(string),
		ProductGMApprover:    args[6].(string),
		LegalCounselApprover: args[7].(string),
		ApprovedAtTimestamp:  cloneTimePtr(args[8].(*time.Time)),
		IsApproved:           args[9].(bool),
		ManifestSHA256:       args[10].(string),
		CreatedAt:            args[11].(time.Time),
		UpdatedAt:            args[12].(time.Time),
	}
}

func waiverToRow(w *WaiverRecord) []any {
	return []any{
		w.WaiverID, w.WorkspaceID, w.FeatureName, w.CurrentStatus, w.TargetGADate,
		w.FallbackMitigation, w.ProductGMApprover, w.LegalCounselApprover,
		w.ApprovedAtTimestamp, w.IsApproved, w.ManifestSHA256, w.CreatedAt, w.UpdatedAt,
	}
}

func rfiToRow(q *RfiQuestion) []any {
	return []any{
		q.ID, q.EvaluationID, q.WorkspaceID, q.SectionIdentifier, q.QuestionText,
		q.AssignedSMEID, q.DraftResponse, q.WorksheetTab, q.SourceRfiTitle,
		q.SourceQuestionText, q.SourceAnswerText, q.GroundingConfidenceScore,
		q.OfferedNatively, q.ResponseStatus,
	}
}

func TestNewDatabase_WhitespaceAndFailClosed(t *testing.T) {
	ctx := context.Background()

	t.Run("empty or whitespace DATABASE_URL enters explicit offline mode", func(t *testing.T) {
		for _, raw := range []string{"", "   \t\n "} {
			database, err := NewDatabase(ctx, raw, 10)
			if err != nil {
				t.Fatalf("NewDatabase(%q) returned unexpected error: %v", raw, err)
			}
			if database == nil || database.Pool != nil || database.Querier() != nil {
				t.Fatalf("NewDatabase(%q) expected offline Database with nil Pool/Querier", raw)
			}
		}
	})

	t.Run("invalid non-empty DATABASE_URL fails closed with error", func(t *testing.T) {
		database, err := NewDatabase(ctx, "  ://not-a-valid-postgres-url \n", 10)
		if err == nil {
			t.Fatalf("expected error for malformed DATABASE_URL, got nil")
		}
		if database != nil {
			t.Fatalf("expected nil Database when NewDatabase fails closed")
		}
	})
}

func TestDatabaseEnsureSchemaAndSeeds_IdempotentAndRestartDurable(t *testing.T) {
	ctx := context.Background()
	fake := newFakeDBTX()
	dbConn := NewDatabaseWithQuerier(fake)

	if err := dbConn.Ping(ctx); err != nil {
		t.Fatalf("Ping via fake DBTX failed: %v", err)
	}
	if err := dbConn.EnsureSchema(ctx); err != nil {
		t.Fatalf("EnsureSchema failed: %v", err)
	}

	// Verify critical DDL statements were emitted.
	queries := fake.recordedQueries()
	joinedDDL := ""
	for _, q := range queries {
		joinedDDL += "\n" + q.sql
	}
	for _, mustHave := range []string{
		"CREATE EXTENSION IF NOT EXISTS vector",
		"CREATE TABLE IF NOT EXISTS deficit_attestation_waivers",
		"CREATE TABLE IF NOT EXISTS cryptographic_provenance",
		"ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS chunk_type",
		"ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS source_rfi_title",
		"ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS original_question_text",
		"ALTER TABLE rag_document_chunks ADD COLUMN IF NOT EXISTS original_answer_text",
		"ALTER TABLE rfi_questions ADD COLUMN IF NOT EXISTS worksheet_tab",
		"ux_rfi_questions_workspace_section ON rfi_questions (workspace_id, section_identifier) WHERE workspace_id IS NOT NULL",
		"USING hnsw (embedding vector_cosine_ops)",
	} {
		if !strings.Contains(joinedDDL, mustHave) {
			t.Errorf("EnsureSchema missing DDL fragment %q", mustHave)
		}
	}

	// Seed twice using two independent Repository instances to simulate container restart.
	secret := "test-provenance-hmac-secret"
	repo1 := NewRepository(dbConn)
	if err := repo1.EnsureDefaultSeeds(ctx, secret); err != nil {
		t.Fatalf("first EnsureDefaultSeeds failed: %v", err)
	}
	repo2 := NewRepository(NewDatabaseWithQuerier(fake))
	if err := repo2.EnsureDefaultSeeds(ctx, secret); err != nil {
		t.Fatalf("second EnsureDefaultSeeds failed: %v", err)
	}

	products, err := repo2.ListProducts(ctx)
	if err != nil {
		t.Fatalf("ListProducts failed: %v", err)
	}
	if len(products) != 16 {
		t.Errorf("expected 16 seeded products, got %d", len(products))
	}

	// Lookup default provenance by both provenance_id and response_id and verify HMAC.
	for _, lookupID := range []string{DefaultProvenanceID, DefaultWaiverID} {
		prov, err := repo2.GetProvenance(ctx, lookupID)
		if err != nil {
			t.Fatalf("GetProvenance(%q) failed: %v", lookupID, err)
		}
		if prov == nil {
			t.Fatalf("GetProvenance(%q) returned nil", lookupID)
		}
		if prov.ModelVersion != DefaultProvenanceModel {
			t.Errorf("expected default provenance model %q, got %q", DefaultProvenanceModel, prov.ModelVersion)
		}
		expectedSig := ComputeProvenanceSignature(
			secret, prov.ProvenanceID, prov.ResponseID, prov.ModelVersion,
			prov.SystemPromptSHA256, prov.GroundingConfidenceScore, prov.ModelArmorPassed, prov.GeneratedAt,
		)
		if prov.SignatureToken != expectedSig {
			t.Errorf("HMAC mismatch after simulated restart: got %q, want %q", prov.SignatureToken, expectedSig)
		}
	}
}

func TestRepository_SQLPersistenceAcrossSimulatedRestart(t *testing.T) {
	ctx := context.Background()
	fake := newFakeDBTX()
	repo1 := NewRepository(NewDatabaseWithQuerier(fake))
	if err := repo1.EnsureDefaultSeeds(ctx, "restart-secret"); err != nil {
		t.Fatalf("EnsureDefaultSeeds failed: %v", err)
	}

	// 1. Workspace creation + *@google.com RBAC evaluation
	createdWS, err := repo1.CreateWorkspace(ctx, &Workspace{
		Name:          "Forrester Wave Q4 2026",
		ReportType:    "DevSecOps",
		Description:   ptr("Primary wave submission"),
		CoEditorsJSON: `["coeditor@example.com"]`,
		CurrentPhase:  2,
	}, "owner@google.com")
	if err != nil {
		t.Fatalf("CreateWorkspace failed: %v", err)
	}

	// 2. Artifact creation
	createdArt, err := repo1.CreateArtifact(ctx, &SavedArtifact{
		WorkspaceID:  ptr(createdWS.ID),
		OwnerEmail:   "owner@google.com",
		Title:        "Criteria Scorecard",
		ArtifactType: "scorecard",
		Summary:      "GA eligibility results",
		Content:      "# Scorecard",
		MetadataJSON: ptr(`{"phase":1}`),
	})
	if err != nil {
		t.Fatalf("CreateArtifact failed: %v", err)
	}

	// 3. Waiver creation + dual-custody signing
	createdWaiver, err := repo1.CreateWaiver(ctx, &WaiverRecord{
		WorkspaceID:        createdWS.ID.String(),
		FeatureName:        "Gemini 4 Deep Audit",
		CurrentStatus:      "PUBLIC_PREVIEW",
		TargetGADate:       "2026-11-01",
		FallbackMitigation: "Isolate to Stage 2 roadmap",
	})
	if err != nil {
		t.Fatalf("CreateWaiver failed: %v", err)
	}
	if createdWaiver.IsApproved {
		t.Fatalf("newly created unsigned waiver must not be approved")
	}

	afterGM, err := repo1.SignWaiver(ctx, createdWaiver.WaiverID, "gm-lead@google.com", "PRODUCT_GM", nil)
	if err != nil {
		t.Fatalf("SignWaiver(PRODUCT_GM) failed: %v", err)
	}
	if afterGM.IsApproved || afterGM.ProductGMApprover != "gm-lead@google.com" {
		t.Fatalf("single signature should keep IsApproved=false, got %+v", afterGM)
	}

	afterLegal, err := repo1.SignWaiver(ctx, createdWaiver.WaiverID, "legal-lead@google.com", "LEGAL_COUNSEL", nil)
	if err != nil {
		t.Fatalf("SignWaiver(LEGAL_COUNSEL) failed: %v", err)
	}
	if !afterLegal.IsApproved || afterLegal.ApprovedAtTimestamp == nil {
		t.Fatalf("dual-custody signing should approve waiver with timestamp, got %+v", afterLegal)
	}
	expectedHash := ComputeWaiverManifestSHA256("Gemini 4 Deep Audit", "PUBLIC_PREVIEW", "gm-lead@google.com", "legal-lead@google.com")
	if afterLegal.ManifestSHA256 != expectedHash {
		t.Errorf("waiver manifest_sha256 mismatch: got %q, want %q", afterLegal.ManifestSHA256, expectedHash)
	}

	// 4. Provenance save with sub-second timestamp (truncated to UTC seconds for deterministic HMAC)
	promptHash := sha256.Sum256([]byte("system-prompt-v1"))
	promptHex := hex.EncodeToString(promptHash[:])
	genAt := time.Date(2026, 9, 15, 10, 20, 30, 987654321, time.FixedZone("PDT", -7*3600))
	sig := ComputeProvenanceSignature("restart-secret", "prov-restart-1", "resp-restart-1", "gemini-4-hydrogen", promptHex, 0.96, true, genAt)
	if _, err := repo1.SaveProvenance(ctx, &ProvenanceRecord{
		ProvenanceID:             "prov-restart-1",
		ResponseID:               "resp-restart-1",
		ModelVersion:             "gemini-4-hydrogen",
		SystemPromptSHA256:       promptHex,
		SourceChunks:             []ProvenanceGroundingChunk{{SourceRfiTitle: "2026 Cloud Run Specs", RowIndex: 3, CosineSimilarity: 0.97, Excerpt: "Sub-50ms cold starts"}},
		GroundingConfidenceScore: 0.96,
		ModelArmorPassed:         true,
		GeneratedAt:              genAt,
		SignatureToken:           sig,
	}); err != nil {
		t.Fatalf("SaveProvenance failed: %v", err)
	}

	// 5. RFI questions upsert (twice on same section_identifier to verify conflict update)
	score1 := 95.4
	upserted, err := repo1.UpsertRfiQuestions(ctx, createdWS.ID, "DevSecOps", []*RfiQuestion{
		{
			SectionIdentifier:        "1.1.1",
			QuestionText:             "Describe serverless container concurrency.",
			AssignedSMEID:            ptr("serverless-sme@google.com"),
			DraftResponse:            ptr("Initial draft"),
			WorksheetTab:             ptr("Tab 1: Architecture"),
			GroundingConfidenceScore: &score1,
			OfferedNatively:          "Yes (Built-in)",
			ResponseStatus:           "Draft",
		},
	})
	if err != nil || len(upserted) != 1 {
		t.Fatalf("first UpsertRfiQuestions failed: len=%d err=%v", len(upserted), err)
	}
	score2 := 98.6
	upserted2, err := repo1.UpsertRfiQuestions(ctx, createdWS.ID, "DevSecOps", []*RfiQuestion{
		{
			SectionIdentifier:        "1.1.1",
			QuestionText:             "Describe serverless container concurrency.",
			AssignedSMEID:            ptr("serverless-sme@google.com"),
			DraftResponse:            ptr("Updated grounded draft"),
			WorksheetTab:             ptr("Tab 1: Architecture"),
			GroundingConfidenceScore: &score2,
			OfferedNatively:          "Yes (Built-in)",
			ResponseStatus:           "Approved",
		},
	})
	if err != nil || len(upserted2) != 1 {
		t.Fatalf("second UpsertRfiQuestions failed: len=%d err=%v", len(upserted2), err)
	}
	if upserted2[0].ID != upserted[0].ID {
		t.Errorf("partial unique index upsert should preserve row ID %s, got %s", upserted[0].ID, upserted2[0].ID)
	}

	// Verify partial unique index clause and report_evaluations FK seed in recorded SQL.
	hasEvalInsert := false
	hasPartialConflict := false
	for _, q := range fake.recordedQueries() {
		if strings.Contains(q.sql, "INSERT INTO report_evaluations") && strings.Contains(q.sql, "ON CONFLICT (id) DO NOTHING") {
			hasEvalInsert = true
		}
		if strings.Contains(q.sql, "ON CONFLICT (workspace_id, section_identifier) WHERE workspace_id IS NOT NULL") {
			hasPartialConflict = true
		}
	}
	if !hasEvalInsert || !hasPartialConflict {
		t.Errorf("expected report_evaluations FK seed (%v) and partial unique index ON CONFLICT clause (%v)", hasEvalInsert, hasPartialConflict)
	}

	// === SIMULATE CONTAINER RESTART: fresh Repository instance sharing only fakeDBTX ===
	repo2 := NewRepository(NewDatabaseWithQuerier(fake))

	// Default Enterprise Workspace *@google.com RBAC edge cases
	rbacCases := []struct {
		email   string
		canEdit bool
	}{
		{email: "analyst@google.com", canEdit: true},
		{email: "ANALYST@GOOGLE.COM", canEdit: true},
		{email: "user@notgoogle.com", canEdit: false},
		{email: "spoof@evil@google.com", canEdit: false},
		{email: "@google.com", canEdit: false},
		{email: "", canEdit: false},
	}
	for _, tc := range rbacCases {
		ws, err := repo2.GetWorkspace(ctx, DefaultWorkspaceID, tc.email)
		if err != nil || ws == nil {
			t.Fatalf("GetWorkspace(default, %q) failed: ws=%v err=%v", tc.email, ws, err)
		}
		if ws.CanEdit != tc.canEdit {
			t.Errorf("DefaultWorkspace CanEdit(%q) = %v, want %v", tc.email, ws.CanEdit, tc.canEdit)
		}
	}

	// Custom workspace ownership + explicit co-editor after restart
	wsOwner, err := repo2.GetWorkspace(ctx, createdWS.ID, "owner@google.com")
	if err != nil || wsOwner == nil || !wsOwner.CanEdit {
		t.Fatalf("owner should retain edit access after restart: ws=%+v err=%v", wsOwner, err)
	}
	wsCoEd, err := repo2.GetWorkspace(ctx, createdWS.ID, "coeditor@example.com")
	if err != nil || wsCoEd == nil || !wsCoEd.CanEdit {
		t.Fatalf("co-editor should retain edit access after restart: ws=%+v err=%v", wsCoEd, err)
	}
	wsOther, err := repo2.GetWorkspace(ctx, createdWS.ID, "outsider@google.com")
	if err != nil || wsOther == nil || wsOther.CanEdit {
		t.Fatalf("non-editor should be read-only on custom workspace: ws=%+v err=%v", wsOther, err)
	}

	// Artifact persistence + filtering + delete after restart
	artType := "scorecard"
	arts, err := repo2.ListArtifacts(ctx, &artType, &createdWS.ID)
	if err != nil || len(arts) != 1 || arts[0].ID != createdArt.ID {
		t.Fatalf("ListArtifacts after restart failed: arts=%+v err=%v", arts, err)
	}
	deleted, err := repo2.DeleteArtifactErr(ctx, createdArt.ID)
	if err != nil || !deleted {
		t.Fatalf("DeleteArtifactErr failed: deleted=%v err=%v", deleted, err)
	}
	if gone, err := repo2.GetArtifact(ctx, createdArt.ID); err != nil || gone != nil {
		t.Fatalf("expected artifact deleted, got %+v err=%v", gone, err)
	}

	// Waiver persistence after restart
	waivers, err := repo2.ListWaivers(ctx, createdWS.ID.String())
	if err != nil || len(waivers) != 1 || !waivers[0].IsApproved || waivers[0].ManifestSHA256 != expectedHash {
		t.Fatalf("waiver state did not survive simulated restart: waivers=%+v err=%v", waivers, err)
	}

	// Provenance HMAC verification after restart
	loadedProv, err := repo2.GetProvenance(ctx, "resp-restart-1")
	if err != nil || loadedProv == nil {
		t.Fatalf("GetProvenance after restart failed: prov=%+v err=%v", loadedProv, err)
	}
	recomputed := ComputeProvenanceSignature(
		"restart-secret", loadedProv.ProvenanceID, loadedProv.ResponseID, loadedProv.ModelVersion,
		loadedProv.SystemPromptSHA256, loadedProv.GroundingConfidenceScore, loadedProv.ModelArmorPassed, loadedProv.GeneratedAt,
	)
	if recomputed != loadedProv.SignatureToken {
		t.Errorf("provenance HMAC failed after restart: recomputed=%q stored=%q", recomputed, loadedProv.SignatureToken)
	}
	if len(loadedProv.SourceChunks) != 1 || loadedProv.SourceChunks[0].SourceRfiTitle != "2026 Cloud Run Specs" {
		t.Errorf("provenance source chunks corrupted across restart: %+v", loadedProv.SourceChunks)
	}

	// RFI questions persistence after restart
	qs, err := repo2.ListRfiQuestions(ctx, &createdWS.ID)
	if err != nil || len(qs) != 1 || qs[0].ResponseStatus != "Approved" || *qs[0].DraftResponse != "Updated grounded draft" {
		t.Fatalf("RFI question upsert did not survive restart: qs=%+v err=%v", qs, err)
	}
}

func TestRepository_PgvectorUpsertSearchAndZeroVectorGuard(t *testing.T) {
	ctx := context.Background()
	fake := newFakeDBTX()
	repo := NewRepository(NewDatabaseWithQuerier(fake))

	// Invalid embeddings rejected before SQL execution
	zeroVec := pgvector.NewVector(make([]float32, vector.Dimensions))
	shortVec := pgvector.NewVector(make([]float32, 16))
	nanSlice := vector.ComputeSemanticUnitVector("cloud run", vector.Dimensions)
	nanSlice[7] = float32(math.NaN())
	nanVec := pgvector.NewVector(nanSlice)

	for _, bad := range []struct {
		name  string
		chunk *RagDocumentChunk
	}{
		{name: "nil chunk", chunk: nil},
		{name: "nil embedding", chunk: &RagDocumentChunk{SourceDocumentID: "doc", ChunkText: "text"}},
		{name: "zero vector", chunk: &RagDocumentChunk{SourceDocumentID: "doc", ChunkText: "text", Embedding: &zeroVec}},
		{name: "wrong dimension", chunk: &RagDocumentChunk{SourceDocumentID: "doc", ChunkText: "text", Embedding: &shortVec}},
		{name: "NaN vector", chunk: &RagDocumentChunk{SourceDocumentID: "doc", ChunkText: "text", Embedding: &nanVec}},
	} {
		if err := repo.UpsertRagChunk(ctx, bad.chunk); err == nil {
			t.Errorf("%s: expected UpsertRagChunk validation error", bad.name)
		}
	}
	if len(fake.recordedQueries()) != 0 {
		t.Fatalf("expected 0 SQL queries for invalid embeddings, got %d", len(fake.recordedQueries()))
	}

	// Upsert valid 768-d chunk with nil ID -> deterministic UUIDv5 + ON CONFLICT (id)
	vecSlice := vector.ComputeSemanticUnitVector("Cloud Run serverless autoscaling cold start concurrency", vector.Dimensions)
	v := pgvector.NewVector(vecSlice)
	chunk := &RagDocumentChunk{
		SourceDocumentID:        "DOC-CR-2026",
		PublicationYear:         2026,
		ProductTag:              "Google Cloud Run",
		GAStatusAtTimeOfWriting: "Standard GA",
		OriginalQuestionText:    ptr("Describe serverless concurrency"),
		ChunkText:               "Cloud Run serverless autoscaling cold start concurrency",
		Embedding:               &v,
	}
	if err := repo.UpsertRagChunk(ctx, chunk); err != nil {
		t.Fatalf("UpsertRagChunk failed: %v", err)
	}
	wantID := DeterministicRagChunkID("DOC-CR-2026", "Describe serverless concurrency")
	if chunk.ID != wantID {
		t.Errorf("expected deterministic UUIDv5 %s, got %s", wantID, chunk.ID)
	}

	// Zero-vector search short-circuits without touching DBTX
	beforeZeroSearch := len(fake.recordedQueries())
	emptyMatches, err := repo.SearchRagChunks(ctx, make([]float32, vector.Dimensions), 5)
	if err != nil {
		t.Fatalf("SearchRagChunks(zero) returned error: %v", err)
	}
	if len(emptyMatches) != 0 {
		t.Errorf("SearchRagChunks(zero) expected empty slice, got %d", len(emptyMatches))
	}
	if len(fake.recordedQueries()) != beforeZeroSearch {
		t.Errorf("SearchRagChunks(zero) must not issue a SQL <=> query")
	}

	// Non-finite or wrong-length query vectors return errors
	if _, err := repo.SearchRagChunks(ctx, make([]float32, 10), 3); err == nil {
		t.Errorf("expected error for 10-d query vector")
	}
	if _, err := repo.SearchRagChunks(ctx, nanSlice, 3); err == nil {
		t.Errorf("expected error for NaN query vector")
	}

	// Real cosine distance query with limit clamping (100 -> 50)
	matches, err := repo.SearchRagChunks(ctx, vecSlice, 100)
	if err != nil {
		t.Fatalf("SearchRagChunks failed: %v", err)
	}
	if len(matches) != 1 || matches[0].ID != wantID || matches[0].CosineSimilarity < 0.99 {
		t.Fatalf("unexpected SearchRagChunks matches: %+v", matches)
	}

	// Verify <=> operator and clamped limit parameter
	last := fake.recordedQueries()[len(fake.recordedQueries())-1]
	if !strings.Contains(last.sql, "embedding <=> $1") {
		t.Errorf("expected pgvector <=> cosine distance operator in SQL, got: %s", last.sql)
	}
	if len(last.args) != 2 || last.args[1].(int) != 50 {
		t.Errorf("expected limit clamped to 50, got args: %+v", last.args)
	}

	// Verify NaN similarity returned from DB is clamped safely to 0.0
	nanSim := math.NaN()
	fake.forceSearchSimilarity = &nanSim
	sanitized, err := repo.SearchRagChunks(ctx, vecSlice, 0)
	if err != nil || len(sanitized) != 1 || sanitized[0].CosineSimilarity != 0.0 {
		t.Fatalf("expected NaN cosine similarity clamped to 0.0, got %+v err=%v", sanitized, err)
	}
}

func TestRepository_SQLErrorPropagationNoSilentFallback(t *testing.T) {
	ctx := context.Background()
	fake := newFakeDBTX()
	repo := NewRepository(NewDatabaseWithQuerier(fake))
	fake.failErr = errors.New("simulated Cloud SQL connection reset")

	vecSlice := vector.ComputeSemanticUnitVector("serverless cloud run", vector.Dimensions)
	v := pgvector.NewVector(vecSlice)

	if _, err := repo.ListWorkspaces(ctx, "analyst@google.com"); err == nil {
		t.Errorf("ListWorkspaces must propagate SQL error without offline fallback")
	}
	if _, err := repo.GetWorkspace(ctx, DefaultWorkspaceID, "analyst@google.com"); err == nil {
		t.Errorf("GetWorkspace must propagate SQL error")
	}
	if _, err := repo.CreateWorkspace(ctx, &Workspace{Name: "Fail", ReportType: "MQ"}, "a@google.com"); err == nil {
		t.Errorf("CreateWorkspace must propagate SQL error")
	}
	if _, err := repo.ListArtifacts(ctx, nil, nil); err == nil {
		t.Errorf("ListArtifacts must propagate SQL error")
	}
	if _, err := repo.ListProducts(ctx); err == nil {
		t.Errorf("ListProducts must propagate SQL error")
	}
	if _, err := repo.ListWaivers(ctx, ""); err == nil {
		t.Errorf("ListWaivers must propagate SQL error")
	}
	if _, err := repo.SignWaiver(ctx, DefaultWaiverID, "gm@google.com", "PRODUCT_GM", nil); err == nil {
		t.Errorf("SignWaiver must propagate SQL error")
	}
	if _, err := repo.SaveProvenance(ctx, &ProvenanceRecord{ProvenanceID: "p1", ResponseID: "r1"}); err == nil {
		t.Errorf("SaveProvenance must propagate SQL error")
	}
	if _, err := repo.GetProvenance(ctx, "p1"); err == nil {
		t.Errorf("GetProvenance must propagate SQL error")
	}
	if err := repo.UpsertRagChunk(ctx, &RagDocumentChunk{SourceDocumentID: "d", ChunkText: "t", Embedding: &v}); err == nil {
		t.Errorf("UpsertRagChunk must propagate SQL error")
	}
	if _, err := repo.SearchRagChunks(ctx, vecSlice, 3); err == nil {
		t.Errorf("SearchRagChunks must propagate SQL error")
	}
	if _, err := repo.ListRfiQuestions(ctx, nil); err == nil {
		t.Errorf("ListRfiQuestions must propagate SQL error")
	}
	if _, err := repo.UpsertRfiQuestions(ctx, DefaultWorkspaceID, "MQ", []*RfiQuestion{{SectionIdentifier: "1.1", QuestionText: "Q"}}); err == nil {
		t.Errorf("UpsertRfiQuestions must propagate SQL error")
	}
}

func TestRepository_DynamicUpdateAllowlistRejectsSQLInjection(t *testing.T) {
	ctx := context.Background()
	fake := newFakeDBTX()
	repo := NewRepository(NewDatabaseWithQuerier(fake))
	if err := repo.EnsureDefaultSeeds(ctx, "sec"); err != nil {
		t.Fatalf("EnsureDefaultSeeds failed: %v", err)
	}

	maliciousKey := "name = 'pwned'; DROP TABLE workspaces; --"
	updatedWS, err := repo.UpdateWorkspace(ctx, DefaultWorkspaceID, map[string]interface{}{
		maliciousKey:      "ignored",
		"owner_email":     "attacker@evil.com",
		"is_default":      false,
		"current_phase":   3,
		"last_action_id":  "phase3_kickoff",
	})
	if err != nil {
		t.Fatalf("UpdateWorkspace failed: %v", err)
	}
	if updatedWS.CurrentPhase != 3 || updatedWS.OwnerEmail != "enterprise-analyst@google.com" || !updatedWS.IsDefault {
		t.Errorf("unexpected workspace state after allowlisted update: %+v", updatedWS)
	}

	art, err := repo.CreateArtifact(ctx, &SavedArtifact{
		WorkspaceID:  ptr(DefaultWorkspaceID),
		OwnerEmail:   "analyst@google.com",
		Title:        "Orig",
		ArtifactType: "brief",
		Summary:      "Sum",
		Content:      "Body",
	})
	if err != nil {
		t.Fatalf("CreateArtifact failed: %v", err)
	}
	updatedArt, err := repo.UpdateArtifact(ctx, art.ID, map[string]interface{}{
		"title":                                    "Clean Title",
		"owner_email = 'evil@attacker.com'; --":    "injected",
		"owner_email":                              "evil@attacker.com",
	})
	if err != nil {
		t.Fatalf("UpdateArtifact failed: %v", err)
	}
	if updatedArt.Title != "Clean Title" || updatedArt.OwnerEmail != "analyst@google.com" {
		t.Errorf("unexpected artifact state after allowlisted update: %+v", updatedArt)
	}

	upserted, err := repo.UpsertRfiQuestions(ctx, DefaultWorkspaceID, "DevSecOps", []*RfiQuestion{
		{SectionIdentifier: "2.1", QuestionText: "Q", OfferedNatively: "Yes (Built-in)", ResponseStatus: "Draft"},
	})
	if err != nil {
		t.Fatalf("UpsertRfiQuestions failed: %v", err)
	}
	updatedQ, err := repo.UpdateRfiQuestion(ctx, upserted[0].ID, map[string]interface{}{
		"status":                                "Approved",
		"workspace_id = NULL; DROP TABLE rfi;":  "evil",
		"evaluation_id":                         uuid.New().String(),
	})
	if err != nil {
		t.Fatalf("UpdateRfiQuestion failed: %v", err)
	}
	if updatedQ.ResponseStatus != "Approved" {
		t.Errorf("expected Approved status, got %q", updatedQ.ResponseStatus)
	}

	for _, q := range fake.recordedQueries() {
		upper := strings.ToUpper(q.sql)
		if strings.Contains(upper, "DROP TABLE") || strings.Contains(upper, "PWNED") || strings.Contains(upper, "EVIL@ATTACKER") {
			t.Fatalf("malicious SQLi key leaked into query: %s", q.sql)
		}
	}
}

func TestOfflineStore_ConcurrentRaceAndDeepCopySafety(t *testing.T) {
	ctx := context.Background()
	repo := NewRepository(&Database{Pool: nil})
	if err := repo.EnsureDefaultSeeds(ctx, "offline-secret"); err != nil {
		t.Fatalf("EnsureDefaultSeeds failed: %v", err)
	}

	// Verify returned slices/pointers are deep copies (mutating caller copy cannot mutate store).
	ws, err := repo.GetWorkspace(ctx, DefaultWorkspaceID, "analyst@google.com")
	if err != nil || ws == nil {
		t.Fatalf("GetWorkspace offline failed: %v", err)
	}
	*ws.Description = "mutated-by-caller"
	wsAgain, _ := repo.GetWorkspace(ctx, DefaultWorkspaceID, "analyst@google.com")
	if *wsAgain.Description == "mutated-by-caller" {
		t.Fatalf("offlineStore leaked internal pointer; caller mutation corrupted stored workspace")
	}

	prov, _ := repo.GetProvenance(ctx, DefaultProvenanceID)
	if prov != nil && len(prov.SourceChunks) > 0 {
		prov.SourceChunks[0].Excerpt = "tampered"
		provAgain, _ := repo.GetProvenance(ctx, DefaultProvenanceID)
		if provAgain.SourceChunks[0].Excerpt == "tampered" {
			t.Fatalf("offlineStore leaked SourceChunks slice")
		}
	}

	// Hammer concurrent reads/writes under -race detector.
	var wg sync.WaitGroup
	vec := vector.ComputeSemanticUnitVector("Google Cloud Run serverless containers", vector.Dimensions)
	for i := 0; i < 12; i++ {
		wg.Add(1)
		go func(idx int) {
			defer wg.Done()
			_, _ = repo.ListWorkspaces(ctx, "analyst@google.com")
			_, _ = repo.ListProducts(ctx)
			_, _ = repo.ListWaivers(ctx, DefaultWorkspaceIDStr)
			_, _ = repo.GetProvenance(ctx, DefaultProvenanceID)
			_, _ = repo.SearchRagChunks(ctx, vec, 3)

			v := pgvector.NewVector(append([]float32(nil), vec...))
			_ = repo.UpsertRagChunk(ctx, &RagDocumentChunk{
				SourceDocumentID: fmt.Sprintf("concurrent-doc-%d", idx),
				PublicationYear:  2026,
				ProductTag:       "Cloud Run",
				ChunkText:        fmt.Sprintf("Concurrent chunk %d", idx),
				Embedding:        &v,
			})
			_, _ = repo.UpsertRfiQuestions(ctx, DefaultWorkspaceID, "MQ", []*RfiQuestion{
				{
					SectionIdentifier: fmt.Sprintf("C.%d", idx),
					QuestionText:      "Concurrent question",
					AssignedSMEID:     ptr("serverless-sme@google.com"),
					DraftResponse:     ptr("Concurrent draft"),
				},
			})
		}(i)
	}
	wg.Wait()

	qs, err := repo.ListRfiQuestions(ctx, &DefaultWorkspaceID)
	if err != nil {
		t.Fatalf("ListRfiQuestions after concurrent writes failed: %v", err)
	}
	if len(qs) != 12 {
		t.Errorf("expected 12 persisted concurrent RFI questions, got %d", len(qs))
	}
}

func TestRepository_UTF8SafeReportNameAndDuplicateWaiverRejection(t *testing.T) {
	ctx := context.Background()

	t.Run("UpsertRfiQuestions truncates multi-byte UTF-8 reportName by runes without splitting en dash", func(t *testing.T) {
		fake := newFakeDBTX()
		repo := NewRepository(NewDatabaseWithQuerier(fake))
		wsID := uuid.New()
		// 149 ASCII bytes + 3-byte UTF-8 en dash ('–') straddling byte 150
		longUTF8Report := strings.Repeat("A", 149) + "– Gartner MQ 2026"

		_, err := repo.UpsertRfiQuestions(ctx, wsID, longUTF8Report, []*RfiQuestion{
			{SectionIdentifier: "1.1", QuestionText: "UTF-8 boundary test", OfferedNatively: "Yes (Built-in)", ResponseStatus: "Draft"},
		})
		if err != nil {
			t.Fatalf("UpsertRfiQuestions failed: %v", err)
		}

		storedReportType, ok := fake.evaluations[wsID]
		if !ok {
			t.Fatalf("expected report_evaluations row to be seeded for workspace %s", wsID)
		}
		if !utf8.ValidString(storedReportType) {
			t.Fatalf("persisted report_type contains invalid UTF-8 bytes: %x", []byte(storedReportType))
		}
		if runeLen := len([]rune(storedReportType)); runeLen > 150 {
			t.Fatalf("persisted report_type exceeded 150 runes: got %d", runeLen)
		}
		if !strings.HasSuffix(storedReportType, "–") {
			t.Errorf("expected 150th rune to preserve complete en dash '–', got suffix %q", storedReportType[len(storedReportType)-6:])
		}
	})

	t.Run("offlineStore CreateWaiver rejects duplicate WaiverID instead of overwriting seeded waiver", func(t *testing.T) {
		repo := NewRepository(&Database{Pool: nil})
		if err := repo.EnsureDefaultSeeds(ctx, "dup-secret"); err != nil {
			t.Fatalf("EnsureDefaultSeeds failed: %v", err)
		}
		before, err := repo.GetWaiver(ctx, DefaultWaiverID)
		if err != nil || before == nil {
			t.Fatalf("expected seeded waiver %q to exist", DefaultWaiverID)
		}

		_, dupErr := repo.CreateWaiver(ctx, &WaiverRecord{
			WaiverID:      DefaultWaiverID,
			WorkspaceID:   DefaultWorkspaceIDStr,
			FeatureName:   "Overwritten Forged Feature",
			CurrentStatus: "PUBLIC_PREVIEW",
		})
		if dupErr == nil {
			t.Fatalf("expected duplicate WaiverID error, got nil")
		}

		after, err := repo.GetWaiver(ctx, DefaultWaiverID)
		if err != nil || after == nil {
			t.Fatalf("failed to reload seeded waiver: %v", err)
		}
		if after.FeatureName != before.FeatureName || after.ManifestSHA256 != before.ManifestSHA256 {
			t.Errorf("duplicate CreateWaiver corrupted seeded waiver: before=%+v after=%+v", before, after)
		}
	})
}
