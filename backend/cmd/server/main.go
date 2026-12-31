package main

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"github.com/google/rficonductorv2/backend/internal/api"
	"github.com/google/rficonductorv2/backend/internal/cache"
	"github.com/google/rficonductorv2/backend/internal/config"
	"github.com/google/rficonductorv2/backend/internal/db"
	internalgenai "github.com/google/rficonductorv2/backend/internal/genai"
	"github.com/google/rficonductorv2/backend/internal/observability"
)

// Service version and verification marker definitions
const (
	ServiceVersion     = "3.3.2"
	VerificationMarker = "v3.3.2-verified"
)

func main() {
	observability.InitLogger()
	cfg := config.LoadConfig()

	slog.Info("Starting Analyst Response Agent (ARA) Go backend",
		"environment", cfg.Environment,
		"port", cfg.Port,
		"runtime", cfg.AgentRuntime,
		"version", cfg.Version,
		"verification_marker", cfg.VerificationMarker,
	)

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	isTestEnv := strings.HasPrefix(strings.ToLower(strings.TrimSpace(cfg.Environment)), "test")

	database, err := db.NewDatabase(ctx, cfg.DatabaseURL, cfg.PoolMaxConns)
	if err != nil {
		slog.Error("Database initialization error", "error", err)
		if strings.TrimSpace(cfg.DatabaseURL) != "" && !isTestEnv {
			os.Exit(1)
		}
		database = &db.Database{Pool: nil}
	}
	defer database.Close()

	repository := db.NewRepository(database)

	if database.Querier() != nil {
		bootCtx, bootCancel := context.WithTimeout(ctx, 30*time.Second)
		if err := database.EnsureSchema(bootCtx); err != nil {
			bootCancel()
			slog.Error("Database schema migration failed", "error", err)
			if !isTestEnv {
				os.Exit(1)
			}
		} else if err := repository.EnsureDefaultSeeds(bootCtx, cfg.SecuritySecretKey); err != nil {
			bootCancel()
			slog.Error("Database default seed initialization failed", "error", err)
			if !isTestEnv {
				os.Exit(1)
			}
		} else {
			bootCancel()
			slog.Info("Cloud SQL schema and default seeds verified")
		}
	} else {
		_ = repository.EnsureDefaultSeeds(ctx, cfg.SecuritySecretKey)
	}

	var genaiClient internalgenai.Client
	if internalgenai.ShouldUseLiveVertexWithOverride(cfg.Environment, cfg.VertexAIProject, cfg.GenAIMockMode) {
		genaiCtx, genaiCancel := context.WithTimeout(ctx, 10*time.Second)
		client, genaiErr := internalgenai.NewVertexClient(genaiCtx, cfg.VertexAIProject, cfg.VertexAILocation)
		genaiCancel()
		if genaiErr != nil {
			slog.Warn("Vertex AI Gemini 4 client initialization failed; services will use deterministic fallbacks",
				"project", cfg.VertexAIProject,
				"location", cfg.VertexAILocation,
				"error", genaiErr,
			)
		} else {
			genaiClient = client
			slog.Info("Initialized live Vertex AI Gemini 4 client",
				"project", cfg.VertexAIProject,
				"location", cfg.VertexAILocation,
				"lifecycle_policy", cfg.ModelLifecyclePolicy,
			)
		}
	} else {
		slog.Info("Vertex AI Gemini 4 live client disabled",
			"environment", cfg.Environment,
		)
	}

	cacheStore := cache.NewStore(ctx, cache.Config{
		Addr:        cfg.RedisAddr,
		Password:    cfg.RedisPassword,
		Environment: cfg.Environment,
		KeyPrefix:   cfg.RedisKeyPrefix,
		Revision:    os.Getenv("K_REVISION"),
	})
	defer func() {
		_ = cacheStore.Close()
	}()

	router := api.SetupRouter(&api.RouterDependencies{
		Config:      cfg,
		Database:    database,
		Repository:  repository,
		Cache:       cacheStore,
		GenAIClient: genaiClient,
	})

	srv := &http.Server{
		Addr:         ":" + cfg.Port,
		Handler:      router,
		ReadTimeout:  30 * time.Second,
		WriteTimeout: 60 * time.Second,
		IdleTimeout:  120 * time.Second,
	}

	go func() {
		slog.Info(fmt.Sprintf("Server listening on port %s", cfg.Port))
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			slog.Error("HTTP server failed to listen", "error", err)
			os.Exit(1)
		}
	}()

	// Graceful shutdown
	quit := make(chan os.Signal, 1)
	signal.Notify(quit, syscall.SIGINT, syscall.SIGTERM)
	<-quit

	slog.Info("Shutting down server gracefully...")
	shutdownCtx, shutdownCancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer shutdownCancel()

	if err := srv.Shutdown(shutdownCtx); err != nil {
		slog.Error("Server forced to shutdown", "error", err)
	}
	slog.Info("Server exited cleanly")
}
