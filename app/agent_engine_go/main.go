package main

import (
	"context"
	"encoding/json"
	"iter"
	"log"
	"os"
	"strings"

	"conductor/agent_engine_go/agent"

	adkAgent "google.golang.org/adk/v2/agent"
	"google.golang.org/adk/v2/cmd/launcher"
	"google.golang.org/adk/v2/cmd/launcher/agentengine"
	"google.golang.org/adk/v2/model"
	"google.golang.org/adk/v2/session"
	"google.golang.org/adk/v2/session/vertexai"
	"google.golang.org/genai"
)

func resolveProjectID() string {
	for _, key := range []string{"GOOGLE_CLOUD_PROJECT", "VERTEX_AI_PROJECT"} {
		if v := strings.TrimSpace(os.Getenv(key)); v != "" {
			return v
		}
	}
	return ""
}

func resolveLocation() string {
	for _, key := range []string{
		"GOOGLE_CLOUD_AGENT_ENGINE_LOCATION",
		"VERTEX_AI_LOCATION",
		"GOOGLE_CLOUD_LOCATION",
	} {
		if v := strings.TrimSpace(os.Getenv(key)); v != "" {
			return v
		}
	}
	return "us-central1"
}

func shouldUseLiveVertex(environment, projectID, mockMode string) bool {
	switch strings.ToLower(strings.TrimSpace(mockMode)) {
	case "1", "true", "yes":
		return false
	case "0", "false", "no":
		return strings.TrimSpace(projectID) != ""
	}
	if strings.TrimSpace(projectID) == "" {
		return false
	}
	if strings.HasPrefix(strings.ToLower(strings.TrimSpace(environment)), "test") {
		return false
	}
	return true
}

func main() {
	ctx := context.Background()

	agentEngineID := strings.TrimSpace(os.Getenv("GOOGLE_CLOUD_AGENT_ENGINE_ID"))
	projectID := resolveProjectID()
	location := resolveLocation()
	lifecyclePolicy := strings.TrimSpace(os.Getenv("MODEL_LIFECYCLE_POLICY"))

	engineOpts := []agent.EngineOption{
		agent.WithLifecyclePolicy(lifecyclePolicy),
	}

	if shouldUseLiveVertex(os.Getenv("ENVIRONMENT"), projectID, os.Getenv("GENAI_MOCK_MODE")) {
		genaiClient, err := genai.NewClient(ctx, &genai.ClientConfig{
			Backend:  genai.BackendVertexAI,
			Project:  projectID,
			Location: location,
		})
		if err != nil {
			log.Printf("[WARN] Vertex AI Gemini client unavailable, using offline fallback: %v", err)
		} else {
			engineOpts = append(engineOpts, agent.WithModelsClient(genaiClient.Models))
			log.Printf("[INFO] Configured Vertex AI Gemini 4 client (project=%s, location=%s, policy=%s)", projectID, location, agent.NormalizeLifecyclePolicy(lifecyclePolicy))
		}
	} else {
		log.Printf("[INFO] Starting Conductor ADK Go Agent Engine in offline fallback mode (policy=%s)", agent.NormalizeLifecyclePolicy(lifecyclePolicy))
	}

	engine := agent.NewConductorAgentEngineWithOptions(engineOpts...)

	conductorAgent, err := adkAgent.New(adkAgent.Config{
		Name:        "conductor_agent",
		Description: "Evaluates enterprise analyst questionnaire rubrics across CNAPP, DEVSECOPS, and ENTERPRISE_AI.",
		Run: func(ic adkAgent.InvocationContext) iter.Seq2[*session.Event, error] {
			return func(yield func(*session.Event, error) bool) {
				var userText string
				if ic.UserContent() != nil {
					for _, p := range ic.UserContent().Parts {
						if p != nil && p.Text != "" {
							userText += p.Text
						}
					}
				}
				res, err := engine.Query(ic, userText)
				if err != nil {
					yield(nil, err)
					return
				}
				jsonBytes, err := json.Marshal(res)
				if err != nil {
					yield(nil, err)
					return
				}
				event := session.NewEvent(ic, ic.InvocationID())
				event.Author = ic.Agent().Name()
				event.Branch = ic.Branch()
				event.LLMResponse = model.LLMResponse{
					Content: &genai.Content{
						Role: genai.RoleModel,
						Parts: []*genai.Part{
							{Text: string(jsonBytes)},
						},
					},
				}
				yield(event, nil)
			}
		},
	})
	if err != nil {
		log.Fatalf("Failed to initialize conductor agent: %v", err)
	}

	var sessionService session.Service
	if agentEngineID != "" && projectID != "" {
		sessionService, err = vertexai.NewSessionService(ctx, vertexai.VertexAIServiceConfig{
			ProjectID:       projectID,
			Location:        location,
			ReasoningEngine: agentEngineID,
		})
		if err != nil {
			log.Printf("[WARN] Vertex AI session service unavailable, using InMemoryService: %v", err)
			sessionService = session.InMemoryService()
		}
	} else {
		sessionService = session.InMemoryService()
	}

	config := &launcher.Config{
		SessionService: sessionService,
		AgentLoader:    adkAgent.NewSingleLoader(conductorAgent),
	}

	l := agentengine.NewLauncher(agentEngineID)
	log.Printf("[INFO] Starting Conductor ADK Go Agent Engine v%s", engine.Version)

	if len(os.Args) > 1 {
		if err := l.Execute(ctx, config, os.Args[1:]); err != nil {
			log.Fatalf("Launcher execution failure: %v", err)
		}
		return
	}

	if err := l.Execute(ctx, config, []string{"web", "-port", "8080", "agentengine"}); err != nil {
		log.Fatalf("Default server execution failure: %v", err)
	}
}
