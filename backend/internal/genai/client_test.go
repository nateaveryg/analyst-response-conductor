package genai

import (
	"context"
	"os"
	"testing"

	sdk "google.golang.org/genai"
)

func clearMockModeEnv(t *testing.T) {
	t.Helper()
	orig, existed := os.LookupEnv("GENAI_MOCK_MODE")
	_ = os.Unsetenv("GENAI_MOCK_MODE")
	t.Cleanup(func() {
		if existed {
			_ = os.Setenv("GENAI_MOCK_MODE", orig)
		} else {
			_ = os.Unsetenv("GENAI_MOCK_MODE")
		}
	})
}

func TestShouldUseLiveVertex(t *testing.T) {
	tests := []struct {
		name        string
		mockModeEnv string
		setMockEnv  bool
		environment string
		project     string
		want        bool
	}{
		{
			name:        "production with project and unset mock mode enables live Vertex AI",
			environment: "production",
			project:     "riccardo-blog-test-v1",
			want:        true,
		},
		{
			name:        "staging with project enables live Vertex AI",
			environment: "staging",
			project:     "riccardo-blog-test-v1",
			want:        true,
		},
		{
			name:        "development with project enables live Vertex AI",
			environment: "development",
			project:     "riccardo-blog-test-v1",
			want:        true,
		},
		{
			name:        "test environment defaults to offline even with project set",
			environment: "test",
			project:     "riccardo-blog-test-v1",
			want:        false,
		},
		{
			name:        "uppercase TEST prefix defaults to offline",
			environment: "TEST-E2E",
			project:     "riccardo-blog-test-v1",
			want:        false,
		},
		{
			name:        "testing environment with whitespace defaults to offline",
			environment: "  testing  ",
			project:     "riccardo-blog-test-v1",
			want:        false,
		},
		{
			name:        "empty project disables live Vertex AI in production",
			environment: "production",
			project:     "   ",
			want:        false,
		},
		{
			name:        "GENAI_MOCK_MODE=true disables live Vertex AI in production",
			setMockEnv:  true,
			mockModeEnv: "true",
			environment: "production",
			project:     "riccardo-blog-test-v1",
			want:        false,
		},
		{
			name:        "GENAI_MOCK_MODE=1 disables live Vertex AI",
			setMockEnv:  true,
			mockModeEnv: "1",
			environment: "production",
			project:     "riccardo-blog-test-v1",
			want:        false,
		},
		{
			name:        "GENAI_MOCK_MODE=yes disables live Vertex AI",
			setMockEnv:  true,
			mockModeEnv: " YES ",
			environment: "production",
			project:     "riccardo-blog-test-v1",
			want:        false,
		},
		{
			name:        "GENAI_MOCK_MODE=false overrides test environment when project is set",
			setMockEnv:  true,
			mockModeEnv: "false",
			environment: "test",
			project:     "riccardo-blog-test-v1",
			want:        true,
		},
		{
			name:        "GENAI_MOCK_MODE=0 still requires non-empty project",
			setMockEnv:  true,
			mockModeEnv: "0",
			environment: "test",
			project:     "",
			want:        false,
		},
		{
			name:        "unrecognized GENAI_MOCK_MODE falls back to environment and project rules",
			setMockEnv:  true,
			mockModeEnv: "unknown",
			environment: "test",
			project:     "riccardo-blog-test-v1",
			want:        false,
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			clearMockModeEnv(t)
			if tc.setMockEnv {
				t.Setenv("GENAI_MOCK_MODE", tc.mockModeEnv)
			}
			got := ShouldUseLiveVertex(tc.environment, tc.project)
			if got != tc.want {
				t.Errorf("ShouldUseLiveVertex(%q, %q) [GENAI_MOCK_MODE=%q] = %v, want %v",
					tc.environment, tc.project, tc.mockModeEnv, got, tc.want)
			}
		})
	}
}

func TestMapThinkingLevelAndBuildThinkingConfig(t *testing.T) {
	tests := []struct {
		in     string
		want   sdk.ThinkingLevel
		wantOK bool
	}{
		{in: "MINIMAL", want: sdk.ThinkingLevelMinimal, wantOK: true},
		{in: " minimal ", want: sdk.ThinkingLevelMinimal, wantOK: true},
		{in: "LOW", want: sdk.ThinkingLevelLow, wantOK: true},
		{in: "Medium", want: sdk.ThinkingLevelMedium, wantOK: true},
		{in: "HIGH", want: sdk.ThinkingLevelHigh, wantOK: true},
		{in: "", want: sdk.ThinkingLevelUnspecified, wantOK: false},
		{in: "none", want: sdk.ThinkingLevelUnspecified, wantOK: false},
		{in: "ULTRA", want: sdk.ThinkingLevelUnspecified, wantOK: false},
	}

	for _, tc := range tests {
		got, ok := MapThinkingLevel(tc.in)
		if got != tc.want || ok != tc.wantOK {
			t.Errorf("MapThinkingLevel(%q) = (%v, %v), want (%v, %v)", tc.in, got, ok, tc.want, tc.wantOK)
		}
		cfg := BuildThinkingConfig(tc.in)
		if tc.wantOK {
			if cfg == nil || cfg.ThinkingLevel != tc.want {
				t.Errorf("BuildThinkingConfig(%q) = %+v, want ThinkingLevel=%v", tc.in, cfg, tc.want)
			}
		} else if cfg != nil {
			t.Errorf("BuildThinkingConfig(%q) = %+v, want nil", tc.in, cfg)
		}
	}
}

func TestExtractText(t *testing.T) {
	tests := []struct {
		name string
		resp *sdk.GenerateContentResponse
		want string
	}{
		{name: "nil response", resp: nil, want: ""},
		{name: "empty candidates", resp: &sdk.GenerateContentResponse{}, want: ""},
		{name: "nil candidate entry", resp: &sdk.GenerateContentResponse{Candidates: []*sdk.Candidate{nil}}, want: ""},
		{name: "candidate with nil content", resp: &sdk.GenerateContentResponse{Candidates: []*sdk.Candidate{{Content: nil}}}, want: ""},
		{
			name: "candidate with nil part entry",
			resp: &sdk.GenerateContentResponse{
				Candidates: []*sdk.Candidate{{Content: &sdk.Content{Parts: []*sdk.Part{nil}}}},
			},
			want: "",
		},
		{
			name: "thought-only parts excluded",
			resp: &sdk.GenerateContentResponse{
				Candidates: []*sdk.Candidate{{Content: &sdk.Content{Parts: []*sdk.Part{{Text: "internal chain of thought", Thought: true}}}}},
			},
			want: "",
		},
		{
			name: "mixed nil, thought, and valid text parts across candidates",
			resp: &sdk.GenerateContentResponse{
				Candidates: []*sdk.Candidate{
					nil,
					{Content: nil},
					{
						Content: &sdk.Content{
							Parts: []*sdk.Part{
								nil,
								{Text: "hidden reasoning", Thought: true},
								{Text: "  hello "},
								nil,
								{Text: "gemini 4  \n"},
							},
						},
					},
				},
			},
			want: "hello gemini 4",
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			if got := ExtractText(tc.resp); got != tc.want {
				t.Errorf("ExtractText(%s) = %q, want %q", tc.name, got, tc.want)
			}
		})
	}
}

func TestShouldUseLiveVertexWithOverride(t *testing.T) {
	boolPtr := func(v bool) *bool { return &v }
	tests := []struct {
		name     string
		env      string
		project  string
		override *bool
		want     bool
	}{
		{name: "explicit true disables live vertex in production", env: "production", project: "proj", override: boolPtr(true), want: false},
		{name: "explicit true disables live vertex in test", env: "test", project: "proj", override: boolPtr(true), want: false},
		{name: "explicit false enables live vertex in test when project set", env: "test", project: "proj", override: boolPtr(false), want: true},
		{name: "explicit false still requires non-empty project", env: "production", project: "   ", override: boolPtr(false), want: false},
		{name: "nil override disables live vertex in test", env: "test", project: "proj", override: nil, want: false},
		{name: "nil override enables live vertex in production with project", env: "production", project: "proj", override: nil, want: true},
		{name: "nil override disables live vertex when project blank", env: "production", project: "", override: nil, want: false},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			if got := ShouldUseLiveVertexWithOverride(tc.env, tc.project, tc.override); got != tc.want {
				t.Errorf("ShouldUseLiveVertexWithOverride(%q, %q, %v) = %v, want %v", tc.env, tc.project, tc.override, got, tc.want)
			}
		})
	}
}

func TestNewVertexClient_RequiresProject(t *testing.T) {
	client, err := NewVertexClient(context.Background(), "   ", "us-central1")
	if err == nil {
		t.Fatalf("expected error when project is blank, got client=%v", client)
	}
	if client != nil {
		t.Fatalf("expected nil client on empty project error")
	}
}
