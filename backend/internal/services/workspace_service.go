package services

import (
	"context"
	"encoding/json"
	"log/slog"
	"sync"
	"time"

	"github.com/google/uuid"

	"github.com/google/rficonductorv2/backend/internal/cache"
	"github.com/google/rficonductorv2/backend/internal/db"
)

const (
	workspaceListCacheKey = "workspaces:list"
	workspaceListCacheTTL = 30 * time.Second
)

type WorkspaceService struct {
	repo     *db.Repository
	mu       sync.RWMutex
	cache    cache.Store
	cacheTTL time.Duration
}

func NewWorkspaceService(repo *db.Repository) *WorkspaceService {
	return &WorkspaceService{
		repo:     repo,
		cacheTTL: workspaceListCacheTTL,
	}
}

// ConfigureCache attaches a cache.Store used to cache raw workspace rows while computing
// per-caller CanEdit RBAC flags freshly on every read.
func (s *WorkspaceService) ConfigureCache(store cache.Store) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.cache = store
}

func (s *WorkspaceService) cacheStore() (cache.Store, time.Duration) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	ttl := s.cacheTTL
	if ttl <= 0 {
		ttl = workspaceListCacheTTL
	}
	return s.cache, ttl
}

func cloneWorkspaceRow(ws *db.Workspace) *db.Workspace {
	if ws == nil {
		return nil
	}
	cp := *ws
	if ws.Description != nil {
		v := *ws.Description
		cp.Description = &v
	}
	if ws.LastActionID != nil {
		v := *ws.LastActionID
		cp.LastActionID = &v
	}
	if ws.ContextDataJSON != nil {
		v := *ws.ContextDataJSON
		cp.ContextDataJSON = &v
	}
	return &cp
}

func (s *WorkspaceService) ListWorkspaces(ctx context.Context, userEmail string) ([]*db.Workspace, error) {
	store, ttl := s.cacheStore()
	cacheGetFailed := false
	if store != nil {
		raw, hit, err := store.Get(ctx, workspaceListCacheKey)
		if err != nil {
			cacheGetFailed = true
			slog.Warn("Workspace list cache read failed; falling through to repository",
				"cache_mode", store.Mode(),
				"error", err,
			)
		} else if hit {
			var cached []*db.Workspace
			if unmarshalErr := json.Unmarshal([]byte(raw), &cached); unmarshalErr == nil {
				result := make([]*db.Workspace, 0, len(cached))
				for _, row := range cached {
					if row == nil {
						continue
					}
					cp := cloneWorkspaceRow(row)
					cp.CanEdit = s.repo.EvaluateCanEdit(cp, userEmail)
					result = append(result, cp)
				}
				return result, nil
			} else {
				slog.Warn("Workspace list cache payload invalid; evicting and falling through to repository",
					"cache_mode", store.Mode(),
					"error", unmarshalErr,
				)
				_ = store.Delete(ctx, workspaceListCacheKey)
			}
		}
	}

	rows, err := s.repo.ListWorkspaces(ctx, userEmail)
	if err != nil {
		return nil, err
	}

	if store != nil && !cacheGetFailed {
		neutral := make([]*db.Workspace, 0, len(rows))
		for _, row := range rows {
			if row == nil {
				continue
			}
			cp := cloneWorkspaceRow(row)
			cp.CanEdit = false
			neutral = append(neutral, cp)
		}
		if payload, marshalErr := json.Marshal(neutral); marshalErr == nil {
			if setErr := store.Set(ctx, workspaceListCacheKey, string(payload), ttl); setErr != nil {
				slog.Warn("Workspace list cache write failed",
					"cache_mode", store.Mode(),
					"error", setErr,
				)
			}
		}
	}

	return rows, nil
}

// GetWorkspace always reads authoritatively from the repository without caching so RBAC
// write authorization checks never operate on stale workspace ownership or co-editor state.
func (s *WorkspaceService) GetWorkspace(ctx context.Context, id uuid.UUID, userEmail string) (*db.Workspace, error) {
	return s.repo.GetWorkspace(ctx, id, userEmail)
}

func (s *WorkspaceService) CreateWorkspace(ctx context.Context, ws *db.Workspace, ownerEmail string) (*db.Workspace, error) {
	created, err := s.repo.CreateWorkspace(ctx, ws, ownerEmail)
	if err != nil {
		return nil, err
	}
	s.invalidateListCache(ctx)
	return created, nil
}

func (s *WorkspaceService) UpdateWorkspace(ctx context.Context, id uuid.UUID, updates map[string]interface{}) (*db.Workspace, error) {
	updated, err := s.repo.UpdateWorkspace(ctx, id, updates)
	if err != nil {
		return nil, err
	}
	s.invalidateListCache(ctx)
	return updated, nil
}

func (s *WorkspaceService) invalidateListCache(ctx context.Context) {
	store, _ := s.cacheStore()
	if store == nil {
		return
	}
	if err := store.Delete(ctx, workspaceListCacheKey); err != nil {
		slog.Warn("Workspace list cache invalidation failed",
			"cache_mode", store.Mode(),
			"error", err,
		)
	}
}
