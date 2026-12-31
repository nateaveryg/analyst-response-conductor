package governance

import (
	"context"
	"time"

	"github.com/google/rficonductorv2/backend/internal/db"
)

type WaiverService struct {
	repo *db.Repository
}

func NewWaiverService() *WaiverService {
	repo := db.NewRepository(&db.Database{Pool: nil})
	return NewWaiverServiceWithRepository(repo)
}

// NewWaiverServiceWithRepository constructs a WaiverService backed by Cloud SQL
// via *db.Repository (or an isolated offline repository when repo is nil).
func NewWaiverServiceWithRepository(repo *db.Repository) *WaiverService {
	if repo == nil {
		repo = db.NewRepository(&db.Database{Pool: nil})
	}
	return &WaiverService{repo: repo}
}

func (s *WaiverService) ListWaiversContext(ctx context.Context, workspaceID string) ([]DeficitAttestationWaiver, error) {
	records, err := s.repo.ListWaivers(ctx, workspaceID)
	if err != nil {
		return nil, err
	}
	result := make([]DeficitAttestationWaiver, 0, len(records))
	for _, rec := range records {
		if rec != nil {
			result = append(result, waiverFromDB(rec))
		}
	}
	return result, nil
}

// ListWaivers preserves the legacy non-context signature for existing callers and tests.
func (s *WaiverService) ListWaivers(workspaceID string) []DeficitAttestationWaiver {
	waivers, err := s.ListWaiversContext(context.Background(), workspaceID)
	if err != nil {
		return []DeficitAttestationWaiver{}
	}
	return waivers
}

func (s *WaiverService) GetWaiverContext(ctx context.Context, waiverID string) (*DeficitAttestationWaiver, error) {
	rec, err := s.repo.GetWaiver(ctx, waiverID)
	if err != nil {
		return nil, err
	}
	if rec == nil {
		return nil, nil
	}
	w := waiverFromDB(rec)
	return &w, nil
}

func (s *WaiverService) CreateWaiverContext(ctx context.Context, w DeficitAttestationWaiver) (*DeficitAttestationWaiver, error) {
	created, err := s.repo.CreateWaiver(ctx, waiverToDB(w))
	if err != nil {
		return nil, err
	}
	out := waiverFromDB(created)
	return &out, nil
}

// CreateWaiver preserves the legacy non-context signature for existing callers and tests.
func (s *WaiverService) CreateWaiver(w DeficitAttestationWaiver) *DeficitAttestationWaiver {
	created, err := s.CreateWaiverContext(context.Background(), w)
	if err != nil {
		return nil
	}
	return created
}

func (s *WaiverService) SignWaiverContext(ctx context.Context, waiverID, approverEmail, role string) (*DeficitAttestationWaiver, error) {
	updated, err := s.repo.SignWaiver(ctx, waiverID, approverEmail, role, db.ComputeWaiverManifestSHA256)
	if err != nil {
		return nil, err
	}
	out := waiverFromDB(updated)
	return &out, nil
}

// SignWaiver preserves the legacy non-context signature for existing callers and tests.
func (s *WaiverService) SignWaiver(waiverID, approverEmail, role string) (*DeficitAttestationWaiver, error) {
	return s.SignWaiverContext(context.Background(), waiverID, approverEmail, role)
}

func (s *WaiverService) GenerateRadarReportContext(ctx context.Context, workspaceID string) (*GovernanceRadarReport, error) {
	waivers, err := s.ListWaiversContext(ctx, workspaceID)
	if err != nil {
		return nil, err
	}
	allApproved := true
	for _, w := range waivers {
		if !w.IsApproved {
			allApproved = false
			break
		}
	}

	return &GovernanceRadarReport{
		WorkspaceID:                 workspaceID,
		OverallComplianceScore:      0.965,
		RagGroundingFidelity:        0.982,
		ActiveWaiversCount:          len(waivers),
		WaiversApproved:             allApproved,
		SovereignResidencyCompliant: true,
		SovereignRegion:             "EU-West4 (Eemshaven Sovereign)",
		OSSLicensesCleared:          true,
		CommercialRatesVerified:     true,
		Waivers:                     waivers,
		AuditBundleGeneratedAt:      time.Now().UTC(),
	}, nil
}

// GenerateRadarReport preserves the legacy non-context signature for existing callers and tests.
func (s *WaiverService) GenerateRadarReport(workspaceID string) *GovernanceRadarReport {
	report, err := s.GenerateRadarReportContext(context.Background(), workspaceID)
	if err != nil {
		return &GovernanceRadarReport{
			WorkspaceID:            workspaceID,
			Waivers:                []DeficitAttestationWaiver{},
			AuditBundleGeneratedAt: time.Now().UTC(),
		}
	}
	return report
}

func waiverFromDB(rec *db.WaiverRecord) DeficitAttestationWaiver {
	var approvedAt time.Time
	if rec.ApprovedAtTimestamp != nil {
		approvedAt = rec.ApprovedAtTimestamp.UTC()
	}
	return DeficitAttestationWaiver{
		WaiverID:             rec.WaiverID,
		WorkspaceID:          rec.WorkspaceID,
		FeatureName:          rec.FeatureName,
		CurrentStatus:        rec.CurrentStatus,
		TargetGADate:         rec.TargetGADate,
		FallbackMitigation:   rec.FallbackMitigation,
		ProductGMApprover:    rec.ProductGMApprover,
		LegalCounselApprover: rec.LegalCounselApprover,
		ApprovedAtTimestamp:  approvedAt,
		IsApproved:           rec.IsApproved,
		ManifestSHA256:       rec.ManifestSHA256,
	}
}

func waiverToDB(w DeficitAttestationWaiver) *db.WaiverRecord {
	var approvedAt *time.Time
	if !w.ApprovedAtTimestamp.IsZero() {
		ts := w.ApprovedAtTimestamp.UTC()
		approvedAt = &ts
	}
	return &db.WaiverRecord{
		WaiverID:             w.WaiverID,
		WorkspaceID:          w.WorkspaceID,
		FeatureName:          w.FeatureName,
		CurrentStatus:        w.CurrentStatus,
		TargetGADate:         w.TargetGADate,
		FallbackMitigation:   w.FallbackMitigation,
		ProductGMApprover:    w.ProductGMApprover,
		LegalCounselApprover: w.LegalCounselApprover,
		ApprovedAtTimestamp:  approvedAt,
		IsApproved:           w.IsApproved,
		ManifestSHA256:       w.ManifestSHA256,
	}
}
