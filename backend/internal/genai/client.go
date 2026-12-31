package genai

import (
	"context"
	"errors"
	"fmt"
	"os"
	"strings"

	sdk "google.golang.org/genai"
)

// Client defines the narrow Vertex AI Gemini 4 surface used by Go BFF services
// and RAG embedding pipelines. Production wires NewVertexClient; tests inject fakes.
type Client interface {
	GenerateContent(ctx context.Context, model string, contents []*sdk.Content, cfg *sdk.GenerateContentConfig) (*sdk.GenerateContentResponse, error)
	EmbedContent(ctx context.Context, model string, contents []*sdk.Content, cfg *sdk.EmbedContentConfig) (*sdk.EmbedContentResponse, error)
}

type vertexClient struct {
	sdkClient *sdk.Client
}

// NewVertexClient initializes a production google.golang.org/genai Vertex AI client.
func NewVertexClient(ctx context.Context, project, location string) (Client, error) {
	trimmedProject := strings.TrimSpace(project)
	if trimmedProject == "" {
		return nil, errors.New("vertex AI project is required to initialize live genai client")
	}
	trimmedLocation := strings.TrimSpace(location)
	if trimmedLocation == "" {
		trimmedLocation = "us-central1"
	}

	c, err := sdk.NewClient(ctx, &sdk.ClientConfig{
		Backend:  sdk.BackendVertexAI,
		Project:  trimmedProject,
		Location: trimmedLocation,
	})
	if err != nil {
		return nil, fmt.Errorf("failed to initialize Vertex AI genai client: %w", err)
	}
	return &vertexClient{sdkClient: c}, nil
}

func (v *vertexClient) GenerateContent(
	ctx context.Context,
	model string,
	contents []*sdk.Content,
	cfg *sdk.GenerateContentConfig,
) (*sdk.GenerateContentResponse, error) {
	if v == nil || v.sdkClient == nil || v.sdkClient.Models == nil {
		return nil, errors.New("vertex AI genai client is not initialized")
	}
	return v.sdkClient.Models.GenerateContent(ctx, model, contents, cfg)
}

func (v *vertexClient) EmbedContent(
	ctx context.Context,
	model string,
	contents []*sdk.Content,
	cfg *sdk.EmbedContentConfig,
) (*sdk.EmbedContentResponse, error) {
	if v == nil || v.sdkClient == nil || v.sdkClient.Models == nil {
		return nil, errors.New("vertex AI genai client is not initialized")
	}
	return v.sdkClient.Models.EmbedContent(ctx, model, contents, cfg)
}

// ShouldUseLiveVertex reports whether live Vertex AI Gemini 4 calls should be enabled.
// It defaults to false whenever ENVIRONMENT starts with "test" (case-insensitive)
// unless explicitly overridden with GENAI_MOCK_MODE=false.
func ShouldUseLiveVertex(environment, project string) bool {
	var override *bool
	switch strings.ToLower(strings.TrimSpace(os.Getenv("GENAI_MOCK_MODE"))) {
	case "1", "true", "yes":
		v := true
		override = &v
	case "0", "false", "no":
		v := false
		override = &v
	}
	return ShouldUseLiveVertexWithOverride(environment, project, override)
}

// ShouldUseLiveVertexWithOverride reports whether live Vertex AI Gemini 4 calls should be enabled,
// applying an explicit mockModeOverride (typically Config.GenAIMockMode) when non-nil.
func ShouldUseLiveVertexWithOverride(environment, project string, mockModeOverride *bool) bool {
	trimmedProject := strings.TrimSpace(project)
	if mockModeOverride != nil {
		if *mockModeOverride {
			return false
		}
		return trimmedProject != ""
	}
	if trimmedProject == "" {
		return false
	}
	if strings.HasPrefix(strings.ToLower(strings.TrimSpace(environment)), "test") {
		return false
	}
	return true
}

// MapThinkingLevel converts a ModelRouter thinking level string into the SDK ThinkingLevel enum.
func MapThinkingLevel(level string) (sdk.ThinkingLevel, bool) {
	switch strings.ToUpper(strings.TrimSpace(level)) {
	case "MINIMAL":
		return sdk.ThinkingLevelMinimal, true
	case "LOW":
		return sdk.ThinkingLevelLow, true
	case "MEDIUM":
		return sdk.ThinkingLevelMedium, true
	case "HIGH":
		return sdk.ThinkingLevelHigh, true
	default:
		return sdk.ThinkingLevelUnspecified, false
	}
}

// BuildThinkingConfig constructs a ThinkingConfig for valid ModelRouter thinking levels,
// returning nil when thinking is disabled ("none", "", or unrecognized).
func BuildThinkingConfig(level string) *sdk.ThinkingConfig {
	tl, ok := MapThinkingLevel(level)
	if !ok {
		return nil
	}
	return &sdk.ThinkingConfig{
		ThinkingLevel: tl,
	}
}

// ExtractText safely returns the concatenated non-thought text output from a GenerateContentResponse
// without invoking resp.Text(), avoiding nil-pointer panics on malformed SDK candidate or part slices.
func ExtractText(resp *sdk.GenerateContentResponse) string {
	if resp == nil || len(resp.Candidates) == 0 {
		return ""
	}
	var b strings.Builder
	for _, cand := range resp.Candidates {
		if cand == nil || cand.Content == nil {
			continue
		}
		for _, part := range cand.Content.Parts {
			if part == nil || part.Thought || part.Text == "" {
				continue
			}
			b.WriteString(part.Text)
		}
	}
	return strings.TrimSpace(b.String())
}
