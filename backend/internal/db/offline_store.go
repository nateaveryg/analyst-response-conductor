package db

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"sort"
	"strings"
	"sync"
	"time"

	"github.com/google/uuid"
	"github.com/pgvector/pgvector-go"

	"github.com/google/rficonductorv2/backend/internal/vector"
)

func ptr[T any](v T) *T {
	return &v
}

func cloneStringPtr(p *string) *string {
	if p == nil {
		return nil
	}
	v := *p
	return &v
}

func cloneUUIDPtr(p *uuid.UUID) *uuid.UUID {
	if p == nil {
		return nil
	}
	v := *p
	return &v
}

func cloneTimePtr(p *time.Time) *time.Time {
	if p == nil {
		return nil
	}
	v := *p
	return &v
}

func cloneFloat64Ptr(p *float64) *float64 {
	if p == nil {
		return nil
	}
	v := *p
	return &v
}

func cloneVectorPtr(v *pgvector.Vector) *pgvector.Vector {
	if v == nil {
		return nil
	}
	src := v.Slice()
	cp := make([]float32, len(src))
	copy(cp, src)
	vec := pgvector.NewVector(cp)
	return &vec
}

func cloneWorkspace(ws *Workspace) *Workspace {
	if ws == nil {
		return nil
	}
	cp := *ws
	cp.Description = cloneStringPtr(ws.Description)
	cp.LastActionID = cloneStringPtr(ws.LastActionID)
	cp.ContextDataJSON = cloneStringPtr(ws.ContextDataJSON)
	return &cp
}

func cloneArtifact(art *SavedArtifact) *SavedArtifact {
	if art == nil {
		return nil
	}
	cp := *art
	cp.WorkspaceID = cloneUUIDPtr(art.WorkspaceID)
	cp.MetadataJSON = cloneStringPtr(art.MetadataJSON)
	return &cp
}

func cloneProduct(p *Product) *Product {
	if p == nil {
		return nil
	}
	cp := *p
	cp.CurrentGADate = cloneTimePtr(p.CurrentGADate)
	return &cp
}

func cloneWaiver(w *WaiverRecord) *WaiverRecord {
	if w == nil {
		return nil
	}
	cp := *w
	cp.ApprovedAtTimestamp = cloneTimePtr(w.ApprovedAtTimestamp)
	return &cp
}

func cloneProvenance(rec *ProvenanceRecord) *ProvenanceRecord {
	if rec == nil {
		return nil
	}
	cp := *rec
	if rec.SourceChunks != nil {
		cp.SourceChunks = make([]ProvenanceGroundingChunk, len(rec.SourceChunks))
		copy(cp.SourceChunks, rec.SourceChunks)
	} else {
		cp.SourceChunks = []ProvenanceGroundingChunk{}
	}
	return &cp
}

func cloneRfiQuestion(q *RfiQuestion) *RfiQuestion {
	if q == nil {
		return nil
	}
	cp := *q
	cp.WorkspaceID = cloneUUIDPtr(q.WorkspaceID)
	cp.AssignedSMEID = cloneStringPtr(q.AssignedSMEID)
	cp.DraftResponse = cloneStringPtr(q.DraftResponse)
	cp.WorksheetTab = cloneStringPtr(q.WorksheetTab)
	cp.SourceRfiTitle = cloneStringPtr(q.SourceRfiTitle)
	cp.SourceQuestionText = cloneStringPtr(q.SourceQuestionText)
	cp.SourceAnswerText = cloneStringPtr(q.SourceAnswerText)
	cp.GroundingConfidenceScore = cloneFloat64Ptr(q.GroundingConfidenceScore)
	return &cp
}

func cloneRagChunk(c *RagDocumentChunk) *RagDocumentChunk {
	if c == nil {
		return nil
	}
	cp := *c
	cp.SourceRfiTitle = cloneStringPtr(c.SourceRfiTitle)
	cp.OriginalQuestionText = cloneStringPtr(c.OriginalQuestionText)
	cp.OriginalAnswerText = cloneStringPtr(c.OriginalAnswerText)
	cp.Embedding = cloneVectorPtr(c.Embedding)
	return &cp
}

func defaultWorkspaceSeed() *Workspace {
	ts := DefaultSeedApprovedAt
	return &Workspace{
		ID:                DefaultWorkspaceID,
		Name:              "Default Enterprise Workspace",
		ReportType:        "DevSecOps Platforms, 2026",
		Description:       ptr("Primary enterprise evaluation workspace for DevSecOps & CNAP MQs"),
		OwnerEmail:        "enterprise-analyst@google.com",
		CoEditorsJSON:     `["*@google.com", "pm-lead@google.com", "devops-lead@google.com"]`,
		IsDefault:         true,
		CurrentPhase:      1,
		LastCompletedStep: "Phase 1: Document Intake",
		LastActionID:      ptr("open_intake"),
		ContextDataJSON:   ptr(`{"report_name": "DevSecOps Platforms, 2026"}`),
		CanEdit:           true,
		CreatedAt:         ts,
		UpdatedAt:         ts,
	}
}

func defaultProductSeeds() []*Product {
	mkDate := func(y int, m time.Month, d int) *time.Time {
		t := time.Date(y, m, d, 0, 0, 0, 0, time.UTC)
		return &t
	}
	mkProduct := func(name string, ga *time.Time, rev, cagr float64, logos int) *Product {
		return &Product{
			ID:                      uuid.NewSHA1(uuid.NameSpaceOID, []byte("product:"+name)),
			Name:                    name,
			CurrentGADate:           ga,
			TotalRevenueUSD:         rev,
			CAGRPercentage:          cagr,
			EnterpriseCustomerCount: logos,
		}
	}
	return []*Product{
		mkProduct("Gemini Code Assist Enterprise (Standard GA)", mkDate(2024, time.November, 15), 35000000.00, 65.0, 620),
		mkProduct("Antigravity 2.0 (Standard GA)", mkDate(2025, time.May, 20), 145000000.00, 110.0, 2100),
		mkProduct("Antigravity IDE (Standard GA)", mkDate(2025, time.August, 14), 88000000.00, 95.0, 1450),
		mkProduct("Gemini Code Assist Agent Mode (Preview)", mkDate(2026, time.April, 15), 8500000.00, 120.0, 410),
		mkProduct("Cloud Legacy Code Helper (Deprecated)", mkDate(2022, time.June, 1), 12000000.00, 15.0, 210),
		mkProduct("Artifact Registry (Standard GA)", mkDate(2020, time.May, 15), 110000000.00, 55.0, 3200),
		mkProduct("Cloud Build (Standard GA)", mkDate(2018, time.July, 24), 95000000.00, 48.0, 2800),
		mkProduct("Cloud Deploy (Standard GA)", mkDate(2021, time.August, 30), 42000000.00, 60.0, 850),
		mkProduct("Developer Connect (Standard GA)", mkDate(2024, time.April, 9), 28000000.00, 75.0, 540),
		mkProduct("Security Command Center (SCC) Enterprise (Standard GA)", mkDate(2023, time.October, 10), 180000000.00, 52.0, 1900),
		mkProduct("Gemini Agent Platform (Standard GA)", mkDate(2025, time.February, 10), 75000000.00, 72.0, 1100),
		mkProduct("Application Design Center (Standard GA)", mkDate(2024, time.August, 15), 42000000.00, 55.0, 650),
		mkProduct("Firebase Genkit & App Hosting (Standard GA)", mkDate(2024, time.May, 10), 85000000.00, 60.0, 1300),
		mkProduct("Autonomous Cloud (AutoCloud) (Standard GA)", mkDate(2025, time.January, 20), 110000000.00, 68.0, 1600),
		mkProduct("Google Cloud Run (Standard GA)", mkDate(2019, time.November, 14), 180000000.00, 85.0, 2400),
		mkProduct("Google Kubernetes Engine (GKE) (Standard GA)", mkDate(2015, time.August, 26), 450000000.00, 65.0, 3800),
	}
}

func defaultWaiverSeed() *WaiverRecord {
	approvedAt := DefaultSeedApprovedAt
	return &WaiverRecord{
		WaiverID:             DefaultWaiverID,
		WorkspaceID:          DefaultWorkspaceIDStr,
		FeatureName:          "Gemini Code Assist Agent Mode",
		CurrentStatus:        "PUBLIC_PREVIEW",
		TargetGADate:         "2026-04-15",
		FallbackMitigation:   "Position in Stage 2 Roadmap Module; committed engineering release branch with daily regression runs",
		ProductGMApprover:    "bradcalder@google.com",
		LegalCounselApprover: "ar-counsel@google.com",
		ApprovedAtTimestamp:  &approvedAt,
		IsApproved:           true,
		ManifestSHA256:       ComputeWaiverManifestSHA256("Gemini Code Assist Agent Mode", "PUBLIC_PREVIEW", "bradcalder@google.com", "ar-counsel@google.com"),
		CreatedAt:            approvedAt,
		UpdatedAt:            approvedAt,
	}
}

func defaultProvenanceSeed(secretKey string) *ProvenanceRecord {
	promptHash := sha256.Sum256([]byte("System Prompt: Enterprise Analyst Response Agent v3"))
	promptHashHex := hex.EncodeToString(promptHash[:])
	generatedAt := DefaultSeedApprovedAt
	sig := ComputeProvenanceSignature(
		secretKey,
		DefaultProvenanceID,
		DefaultWaiverID,
		DefaultProvenanceModel,
		promptHashHex,
		0.985,
		true,
		generatedAt,
	)
	return &ProvenanceRecord{
		ProvenanceID:       DefaultProvenanceID,
		ResponseID:         DefaultWaiverID,
		ModelVersion:       DefaultProvenanceModel,
		SystemPromptSHA256: promptHashHex,
		SourceChunks: []ProvenanceGroundingChunk{
			{
				SourceRfiTitle:   "Gartner MQ 2026 - CNAPP Evaluation Packet",
				SheetTabName:     "Cloud Workload Protection",
				RowIndex:         14,
				CosineSimilarity: 0.992,
				Excerpt:          "Gemini Code Assist Agent Mode enables autonomous multi-step issue remediation.",
			},
		},
		GroundingConfidenceScore: 0.985,
		ModelArmorPassed:         true,
		GeneratedAt:              generatedAt,
		SignatureToken:           sig,
	}
}

func defaultRagChunkSeeds() []*RagDocumentChunk {
	mkChunk := func(
		sourceDocID string,
		pubYear int,
		productTag string,
		gaStatus string,
		chunkType string,
		sourceTitle string,
		origQ string,
		origA string,
		chunkText string,
	) *RagDocumentChunk {
		vecSlice := vector.ComputeSemanticUnitVector(chunkText, vector.Dimensions)
		vec := pgvector.NewVector(vecSlice)
		chunkKey := origQ
		if strings.TrimSpace(chunkKey) == "" {
			chunkKey = chunkText
		}
		return &RagDocumentChunk{
			ID:                      DeterministicRagChunkID(sourceDocID, chunkKey),
			SourceDocumentID:        sourceDocID,
			PublicationYear:         pubYear,
			ProductTag:              productTag,
			GAStatusAtTimeOfWriting: gaStatus,
			ChunkType:               chunkType,
			SourceRfiTitle:          ptr(sourceTitle),
			OriginalQuestionText:    ptr(origQ),
			OriginalAnswerText:      ptr(origA),
			ChunkText:               chunkText,
			Embedding:               &vec,
		}
	}

	return []*RagDocumentChunk{
		mkChunk(
			"GCP_Cloud_Run_Concurrency_Specs_2026",
			2026,
			"Google Cloud Run Serverless",
			"Standard GA",
			"Official_Doc",
			"Google Cloud Run Concurrency & Multi-Region Specs (2026)",
			"Describe serverless container execution model, cold start mitigation, scale-to-zero, and multi-region active-active traffic splitting.",
			"Google Cloud Run directly hosts serverless containers with sub-50ms cold start mitigation, scale-to-zero autoscaling, high per-instance concurrency, multi-region active-active deployment, automatic traffic splitting, and serverless GPU attachment.",
			"Question: Describe serverless container execution model, cold start mitigation, scale-to-zero, and multi-region active-active deployment with automatic traffic splitting controls.\nAnswer: Google Cloud Run directly hosts serverless containers with sub-50ms cold start mitigation, scale-to-zero autoscaling, high per-instance concurrency, multi-region active-active deployment, automatic traffic splitting, and serverless GPU attachment.",
		),
		mkChunk(
			"2025_Gartner_MQ_CNAP_Q6",
			2025,
			"IAM & Workload Identity",
			"Standard GA",
			"Prior_RFI_Answer",
			"2025 Gartner Magic Quadrant for CNAP – [Tab 2: Security & Identity] Q6",
			"Describe authentication methods supported to integrate with enterprise IAM.",
			"Google Cloud directly integrates with enterprise IAM via OIDC, SAML 2.0, Workload Identity Federation, fine-grained RBAC, and Secret Manager for container authentication.",
			"Question: Describe authentication methods supported to integrate with enterprise IAM.\nAnswer: Google Cloud directly integrates with enterprise IAM via OIDC, SAML 2.0, Workload Identity Federation, fine-grained RBAC, and Secret Manager for container authentication.",
		),
		mkChunk(
			"2025_Forrester_Wave_DevSecOps_Q9",
			2025,
			"Gemini Code Assist & Agentic SDLC",
			"Standard GA",
			"Prior_RFI_Answer",
			"2025 Forrester Wave for DevSecOps – [Tab 3: AI Augmentation] Q9",
			"How does the platform support stateful AI reasoning engines, multi-turn agent coordination, model evaluation, safety armor, and grounding verification?",
			"Vertex AI Agent Engine and Gemini Code Assist directly provide stateful AI reasoning engines, custom tool orchestration, multi-turn agent coordination, automated model evaluation, real-time Model Armor safety filters, and RAG grounding verification gates.",
			"Question: How does the platform support stateful AI reasoning engines, custom tools, multi-turn agent coordination, model evaluation, real-time safety armor, and grounding verification gates?\nAnswer: Vertex AI Agent Engine and Gemini Code Assist directly provide stateful AI reasoning engines, custom tool orchestration, multi-turn agent coordination, automated model evaluation, real-time Model Armor safety filters, and RAG grounding verification gates.",
		),
		mkChunk(
			"GCP_DevSecOps_Supply_Chain_SLSA_2026",
			2026,
			"Cloud Build, Artifact Registry & Binary Authorization",
			"Standard GA",
			"Official_Doc",
			"Google Cloud DevSecOps Software Supply Chain & SLSA Level 3 Specs (2026)",
			"Describe automated software supply chain security, SLSA Level 3 build provenance, container registry vulnerability scanning, SBOM export, and admission policy enforcement.",
			"Cloud Build, Artifact Registry, and Binary Authorization directly deliver automated software supply chain security with SLSA Level 3 build provenance attestations, integrated container registry vulnerability scanning, SPDX/CycloneDX SBOM export, and deployment admission policy enforcement.",
			"Question: Describe automated software supply chain security, SLSA Level 3 build provenance, container registry vulnerability scanning, SBOM export, and admission policy enforcement.\nAnswer: Cloud Build, Artifact Registry, and Binary Authorization directly deliver automated software supply chain security with SLSA Level 3 build provenance attestations, integrated container registry vulnerability scanning, SPDX/CycloneDX SBOM export, and deployment admission policy enforcement.",
		),
		mkChunk(
			"GCP_Data_Residency_Specs_2026",
			2026,
			"Assured Workloads & Data Residency",
			"Standard GA",
			"Official_Doc",
			"Google Cloud Assured Workloads & Sovereign Data Residency Specs (2026)",
			"Detail data sovereignty controls, sovereign cloud region guarantees, and customer-managed encryption key support.",
			"Assured Workloads directly enforces data sovereignty controls, sovereign cloud region guarantees, regional geopatriation boundaries, and customer-managed encryption keys (CMEK/EKM) via Cloud KMS.",
			"Question: Detail data sovereignty controls, sovereign cloud region guarantees, and customer-managed encryption key support.\nAnswer: Assured Workloads directly enforces data sovereignty controls, sovereign cloud region guarantees, regional geopatriation boundaries, and customer-managed encryption keys (CMEK/EKM) via Cloud KMS.",
		),
	}
}

// offlineStore provides a mutex-protected, deep-copying in-memory store used ONLY
// when DATABASE_URL is unset and Database.Querier() == nil.
type offlineStore struct {
	mu         sync.RWMutex
	workspaces map[uuid.UUID]*Workspace
	artifacts  map[uuid.UUID]*SavedArtifact
	products   map[uuid.UUID]*Product
	waivers    map[string]*WaiverRecord
	provenance map[string]*ProvenanceRecord
	questions  map[uuid.UUID]*RfiQuestion
	ragChunks  map[uuid.UUID]*RagDocumentChunk
}

func newOfflineStore(provenanceSecret string) *offlineStore {
	s := &offlineStore{
		workspaces: make(map[uuid.UUID]*Workspace),
		artifacts:  make(map[uuid.UUID]*SavedArtifact),
		products:   make(map[uuid.UUID]*Product),
		waivers:    make(map[string]*WaiverRecord),
		provenance: make(map[string]*ProvenanceRecord),
		questions:  make(map[uuid.UUID]*RfiQuestion),
		ragChunks:  make(map[uuid.UUID]*RagDocumentChunk),
	}
	s.ensureDefaultSeeds(provenanceSecret)
	return s
}

func (s *offlineStore) ensureDefaultSeeds(provenanceSecret string) {
	s.mu.Lock()
	defer s.mu.Unlock()

	ws := defaultWorkspaceSeed()
	if _, exists := s.workspaces[ws.ID]; !exists {
		s.workspaces[ws.ID] = cloneWorkspace(ws)
	}
	for _, p := range defaultProductSeeds() {
		if _, exists := s.products[p.ID]; !exists {
			s.products[p.ID] = cloneProduct(p)
		}
	}
	w := defaultWaiverSeed()
	if _, exists := s.waivers[w.WaiverID]; !exists {
		s.waivers[w.WaiverID] = cloneWaiver(w)
	}
	// If provenanceSecret is explicitly supplied via EnsureDefaultSeeds, refresh the default
	// seed signature when only the baseline seed exists so HMAC verification matches cfg.SecuritySecretKey.
	prov := defaultProvenanceSeed(provenanceSecret)
	if _, exists := s.provenance[prov.ProvenanceID]; !exists || strings.TrimSpace(provenanceSecret) != "" {
		s.provenance[prov.ProvenanceID] = cloneProvenance(prov)
	}
	for _, c := range defaultRagChunkSeeds() {
		if _, exists := s.ragChunks[c.ID]; !exists {
			s.ragChunks[c.ID] = cloneRagChunk(c)
		}
	}
}

func (s *offlineStore) listWorkspaces(evalCanEdit func(*Workspace, string) bool, userEmail string) []*Workspace {
	s.mu.RLock()
	defer s.mu.RUnlock()

	result := make([]*Workspace, 0, len(s.workspaces))
	for _, ws := range s.workspaces {
		cp := cloneWorkspace(ws)
		cp.CanEdit = evalCanEdit(cp, userEmail)
		result = append(result, cp)
	}
	sort.Slice(result, func(i, j int) bool {
		if result[i].IsDefault != result[j].IsDefault {
			return result[i].IsDefault
		}
		if !result[i].CreatedAt.Equal(result[j].CreatedAt) {
			return result[i].CreatedAt.Before(result[j].CreatedAt)
		}
		return result[i].ID.String() < result[j].ID.String()
	})
	return result
}

func (s *offlineStore) getWorkspace(id uuid.UUID, evalCanEdit func(*Workspace, string) bool, userEmail string) *Workspace {
	s.mu.RLock()
	defer s.mu.RUnlock()

	ws, ok := s.workspaces[id]
	if !ok {
		return nil
	}
	cp := cloneWorkspace(ws)
	cp.CanEdit = evalCanEdit(cp, userEmail)
	return cp
}

func (s *offlineStore) createWorkspace(ws *Workspace, evalCanEdit func(*Workspace, string) bool) *Workspace {
	s.mu.Lock()
	defer s.mu.Unlock()

	stored := cloneWorkspace(ws)
	s.workspaces[stored.ID] = stored
	out := cloneWorkspace(stored)
	out.CanEdit = evalCanEdit(out, out.OwnerEmail)
	return out
}

func (s *offlineStore) updateWorkspace(id uuid.UUID, updates map[string]interface{}) (*Workspace, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	ws, ok := s.workspaces[id]
	if !ok {
		return nil, fmt.Errorf("workspace not found")
	}

	for k, v := range updates {
		switch k {
		case "name":
			if val, ok := v.(string); ok {
				ws.Name = val
			}
		case "report_type":
			if val, ok := v.(string); ok {
				ws.ReportType = val
			}
		case "description":
			if val, ok := v.(string); ok {
				ws.Description = ptr(val)
			}
		case "current_phase":
			if val, ok := v.(int); ok {
				ws.CurrentPhase = val
			} else if val, ok := v.(float64); ok {
				ws.CurrentPhase = int(val)
			}
		case "last_completed_step":
			if val, ok := v.(string); ok {
				ws.LastCompletedStep = val
			}
		case "last_action_id":
			if val, ok := v.(string); ok {
				ws.LastActionID = ptr(val)
			}
		case "context_data_json":
			if val, ok := v.(string); ok {
				ws.ContextDataJSON = ptr(val)
			}
		case "co_editors_json":
			if val, ok := v.(string); ok {
				ws.CoEditorsJSON = val
			}
		}
	}
	ws.UpdatedAt = time.Now().UTC()
	return cloneWorkspace(ws), nil
}

func (s *offlineStore) listArtifacts(artifactType *string, workspaceID *uuid.UUID) []*SavedArtifact {
	s.mu.RLock()
	defer s.mu.RUnlock()

	result := make([]*SavedArtifact, 0, len(s.artifacts))
	for _, art := range s.artifacts {
		if artifactType != nil && *artifactType != "" && art.ArtifactType != *artifactType {
			continue
		}
		if workspaceID != nil && *workspaceID != uuid.Nil {
			if art.WorkspaceID == nil || *art.WorkspaceID != *workspaceID {
				continue
			}
		}
		result = append(result, cloneArtifact(art))
	}
	sort.Slice(result, func(i, j int) bool {
		if !result[i].CreatedAt.Equal(result[j].CreatedAt) {
			return result[i].CreatedAt.After(result[j].CreatedAt)
		}
		return result[i].ID.String() < result[j].ID.String()
	})
	return result
}

func (s *offlineStore) getArtifact(id uuid.UUID) *SavedArtifact {
	s.mu.RLock()
	defer s.mu.RUnlock()

	art, ok := s.artifacts[id]
	if !ok {
		return nil
	}
	return cloneArtifact(art)
}

func (s *offlineStore) createArtifact(art *SavedArtifact) *SavedArtifact {
	s.mu.Lock()
	defer s.mu.Unlock()

	stored := cloneArtifact(art)
	s.artifacts[stored.ID] = stored
	return cloneArtifact(stored)
}

func (s *offlineStore) updateArtifact(id uuid.UUID, updates map[string]interface{}) (*SavedArtifact, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	art, ok := s.artifacts[id]
	if !ok {
		return nil, fmt.Errorf("artifact not found")
	}

	for k, v := range updates {
		switch k {
		case "title":
			if val, ok := v.(string); ok {
				art.Title = val
			}
		case "artifact_type":
			if val, ok := v.(string); ok {
				art.ArtifactType = val
			}
		case "summary":
			if val, ok := v.(string); ok {
				art.Summary = val
			}
		case "content":
			if val, ok := v.(string); ok {
				art.Content = val
			}
		case "metadata_json":
			if val, ok := v.(string); ok {
				art.MetadataJSON = ptr(val)
			}
		}
	}
	art.UpdatedAt = time.Now().UTC()
	return cloneArtifact(art), nil
}

func (s *offlineStore) deleteArtifact(id uuid.UUID) bool {
	s.mu.Lock()
	defer s.mu.Unlock()

	if _, ok := s.artifacts[id]; ok {
		delete(s.artifacts, id)
		return true
	}
	return false
}

func (s *offlineStore) listProducts() []*Product {
	s.mu.RLock()
	defer s.mu.RUnlock()

	result := make([]*Product, 0, len(s.products))
	for _, p := range s.products {
		result = append(result, cloneProduct(p))
	}
	sort.Slice(result, func(i, j int) bool {
		return result[i].Name < result[j].Name
	})
	return result
}

func (s *offlineStore) listWaivers(workspaceID string) []*WaiverRecord {
	s.mu.RLock()
	defer s.mu.RUnlock()

	result := make([]*WaiverRecord, 0, len(s.waivers))
	for _, w := range s.waivers {
		if workspaceID != "" && w.WorkspaceID != workspaceID {
			continue
		}
		result = append(result, cloneWaiver(w))
	}
	sort.Slice(result, func(i, j int) bool {
		if !result[i].CreatedAt.Equal(result[j].CreatedAt) {
			return result[i].CreatedAt.Before(result[j].CreatedAt)
		}
		return result[i].WaiverID < result[j].WaiverID
	})
	return result
}

func (s *offlineStore) getWaiver(waiverID string) *WaiverRecord {
	s.mu.RLock()
	defer s.mu.RUnlock()

	w, ok := s.waivers[waiverID]
	if !ok {
		return nil
	}
	return cloneWaiver(w)
}

func (s *offlineStore) createWaiver(w *WaiverRecord) (*WaiverRecord, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	if _, exists := s.waivers[w.WaiverID]; exists {
		return nil, fmt.Errorf("waiver %q already exists", w.WaiverID)
	}
	stored := cloneWaiver(w)
	s.waivers[stored.WaiverID] = stored
	return cloneWaiver(stored), nil
}

func (s *offlineStore) signWaiver(
	waiverID string,
	approverEmail string,
	role string,
	manifestHashFn func(feature, status, gm, legal string) string,
) (*WaiverRecord, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	w, ok := s.waivers[waiverID]
	if !ok {
		return nil, fmt.Errorf("waiver [%s] not found", waiverID)
	}

	approverEmail = strings.TrimSpace(approverEmail)
	if approverEmail == "" {
		return nil, fmt.Errorf("approver email is required to sign waiver")
	}

	switch role {
	case "GM", "PRODUCT_GM":
		w.ProductGMApprover = approverEmail
	case "LEGAL", "LEGAL_COUNSEL":
		w.LegalCounselApprover = approverEmail
	default:
		return nil, fmt.Errorf("invalid approver role: %s (must be PRODUCT_GM or LEGAL_COUNSEL)", role)
	}

	if manifestHashFn == nil {
		manifestHashFn = ComputeWaiverManifestSHA256
	}
	now := time.Now().UTC()
	w.IsApproved = w.ProductGMApprover != "" && w.LegalCounselApprover != ""
	if w.IsApproved {
		w.ApprovedAtTimestamp = ptr(now)
	}
	w.ManifestSHA256 = manifestHashFn(w.FeatureName, w.CurrentStatus, w.ProductGMApprover, w.LegalCounselApprover)
	w.UpdatedAt = now

	return cloneWaiver(w), nil
}

func (s *offlineStore) saveProvenance(rec *ProvenanceRecord) *ProvenanceRecord {
	s.mu.Lock()
	defer s.mu.Unlock()

	if existing, ok := s.provenance[rec.ProvenanceID]; ok {
		return cloneProvenance(existing)
	}
	stored := cloneProvenance(rec)
	s.provenance[stored.ProvenanceID] = stored
	return cloneProvenance(stored)
}

func (s *offlineStore) getProvenance(id string) *ProvenanceRecord {
	s.mu.RLock()
	defer s.mu.RUnlock()

	var best *ProvenanceRecord
	for _, rec := range s.provenance {
		if rec.ProvenanceID == id || rec.ResponseID == id {
			if best == nil || rec.GeneratedAt.After(best.GeneratedAt) ||
				(rec.GeneratedAt.Equal(best.GeneratedAt) && rec.ProvenanceID < best.ProvenanceID) {
				best = rec
			}
		}
	}
	if best == nil {
		return nil
	}
	return cloneProvenance(best)
}

func (s *offlineStore) upsertRagChunk(chunk *RagDocumentChunk) {
	s.mu.Lock()
	defer s.mu.Unlock()

	s.ragChunks[chunk.ID] = cloneRagChunk(chunk)
}

func (s *offlineStore) searchRagChunks(queryVec []float32, limit int) []RagMatch {
	s.mu.RLock()
	defer s.mu.RUnlock()

	matches := make([]RagMatch, 0, len(s.ragChunks))
	for _, chunk := range s.ragChunks {
		if chunk.Embedding == nil {
			continue
		}
		sim := vector.ClampCosineSimilarity(vector.CosineSimilarity(queryVec, chunk.Embedding.Slice()))
		matches = append(matches, RagMatch{
			RagDocumentChunk: *cloneRagChunk(chunk),
			CosineSimilarity: sim,
		})
	}
	sort.Slice(matches, func(i, j int) bool {
		if matches[i].CosineSimilarity != matches[j].CosineSimilarity {
			return matches[i].CosineSimilarity > matches[j].CosineSimilarity
		}
		if matches[i].SourceDocumentID != matches[j].SourceDocumentID {
			return matches[i].SourceDocumentID < matches[j].SourceDocumentID
		}
		return matches[i].ID.String() < matches[j].ID.String()
	})
	if len(matches) > limit {
		matches = matches[:limit]
	}
	return matches
}

func (s *offlineStore) listRfiQuestions(workspaceID *uuid.UUID) []*RfiQuestion {
	s.mu.RLock()
	defer s.mu.RUnlock()

	result := make([]*RfiQuestion, 0, len(s.questions))
	for _, q := range s.questions {
		if workspaceID != nil && *workspaceID != uuid.Nil {
			if q.WorkspaceID == nil || *q.WorkspaceID != *workspaceID {
				continue
			}
		}
		result = append(result, cloneRfiQuestion(q))
	}
	sort.Slice(result, func(i, j int) bool {
		if result[i].SectionIdentifier != result[j].SectionIdentifier {
			return result[i].SectionIdentifier < result[j].SectionIdentifier
		}
		return result[i].ID.String() < result[j].ID.String()
	})
	return result
}

func (s *offlineStore) upsertRfiQuestions(workspaceID uuid.UUID, items []*RfiQuestion) []*RfiQuestion {
	s.mu.Lock()
	defer s.mu.Unlock()

	out := make([]*RfiQuestion, 0, len(items))
	for _, item := range items {
		if item == nil {
			continue
		}
		// Match PostgreSQL partial unique index (workspace_id, section_identifier) WHERE workspace_id IS NOT NULL.
		var existingID uuid.UUID
		for id, existing := range s.questions {
			if existing.WorkspaceID != nil && *existing.WorkspaceID == workspaceID &&
				existing.SectionIdentifier == item.SectionIdentifier {
				existingID = id
				break
			}
		}

		stored := cloneRfiQuestion(item)
		if existingID != uuid.Nil {
			stored.ID = existingID
		} else if stored.ID == uuid.Nil {
			stored.ID = uuid.New()
		}
		if stored.EvaluationID == uuid.Nil {
			stored.EvaluationID = workspaceID
		}
		wsCopy := workspaceID
		stored.WorkspaceID = &wsCopy
		if strings.TrimSpace(stored.OfferedNatively) == "" {
			stored.OfferedNatively = "Yes (Built-in)"
		}
		if strings.TrimSpace(stored.ResponseStatus) == "" {
			stored.ResponseStatus = "Draft"
		}

		s.questions[stored.ID] = stored
		out = append(out, cloneRfiQuestion(stored))
	}
	return out
}

func (s *offlineStore) getRfiQuestion(id uuid.UUID) *RfiQuestion {
	s.mu.RLock()
	defer s.mu.RUnlock()

	q, ok := s.questions[id]
	if !ok {
		return nil
	}
	return cloneRfiQuestion(q)
}

func (s *offlineStore) updateRfiQuestion(id uuid.UUID, updates map[string]interface{}) (*RfiQuestion, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	q, ok := s.questions[id]
	if !ok {
		return nil, fmt.Errorf("rfi question not found")
	}

	for k, v := range updates {
		switch k {
		case "assigned_sme", "assigned_sme_id":
			if val, ok := v.(string); ok {
				q.AssignedSMEID = ptr(val)
			}
		case "draft_response":
			if val, ok := v.(string); ok {
				q.DraftResponse = ptr(val)
			}
		case "offered_natively":
			if val, ok := v.(string); ok {
				q.OfferedNatively = val
			}
		case "status", "response_status":
			if val, ok := v.(string); ok {
				q.ResponseStatus = val
			}
		case "worksheet_tab":
			if val, ok := v.(string); ok {
				q.WorksheetTab = ptr(val)
			}
		case "source_rfi_title":
			if val, ok := v.(string); ok {
				q.SourceRfiTitle = ptr(val)
			}
		case "source_question_text":
			if val, ok := v.(string); ok {
				q.SourceQuestionText = ptr(val)
			}
		case "source_answer_text":
			if val, ok := v.(string); ok {
				q.SourceAnswerText = ptr(val)
			}
		case "grounding_confidence_score":
			if val, ok := v.(float64); ok {
				q.GroundingConfidenceScore = ptr(val)
			}
		}
	}

	return cloneRfiQuestion(q), nil
}
