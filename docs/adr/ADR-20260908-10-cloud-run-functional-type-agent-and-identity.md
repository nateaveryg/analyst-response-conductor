# Architectural decision record: Cloud Run functional type declaration and system-managed agent identity

> **ADR ID:** ADR-20260908-10  
> **Status:** Accepted  
> **Date:** 2026-09-08  
> **Deciders:** Solutions Architect, Platform Engineering Lead, and Enterprise Security Architecture Team  
> **Scope:** Cloud Run Serverless Runtime, Gemini Enterprise Agent Platform, Agent Registry, SPIFFE Workload Identity, and ADK Integration  
> **Related:** [ADR-20260829-01](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260829-01-hybrid-go-python-architecture.md), [ADR-20260831-04](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260831-04-application-gateway-vs-agent-platform-gateway.md), [ADR-20260902-06](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260902-06-vertex-agent-engine-lifecycle-and-in-place-updates.md), [ADR-20260903-09](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260903-09-binary-authorization-cloud-run-provenance.md)

---

## 1. Context and problem statement

Conductor v3 employs a decoupled two-tier architecture:
* **Tier 1 (Cloud Run)**: Runs the unified Flutter Web interface and compiled Go backend (`conductor-server`). It handles UI rendering, REST and gRPC endpoints, Model Armor DLP sanitization, and session state.
* **Tier 2 (Vertex AI Agent Engine)**: Runs the Python reasoning engine using the Agent Development Kit (ADK). It executes multi-turn reasoning, tool calling, and evaluation metrics.

Prior to this decision, Google Cloud Run treated all container workloads as generic HTTP web services. This generic posture introduced critical governance and operational limitations:

1. **Lack of enterprise discovery**:
   * Cloud Run services appeared as unclassified web apps in the Google Cloud Console.
   * Central security and platform engineering teams lacked visibility into where AI agents were deployed across enterprise projects.
   * Untracked workloads created shadow AI and unmonitored egress risks.

2. **Manual credential management**:
   * Workloads relied on traditional Google Cloud Service Accounts (`@iam.gserviceaccount.com`).
   * Platform teams had to manually provision and bind IAM roles (`roles/aiplatform.user`, `roles/logging.logWriter`) to invoke Vertex AI models and Agent Engine.
   * Static service account permissions increased the blast radius if credentials were compromised.

3. **Complex inter-service networking**:
   * Connecting an agent to internal tool microservices or secondary agents required complex VPC peering, subnets, and Private Service Connect.
   * The operational burden of managing VPC networks slowed rapid prototyping and deployment.

4. **Coarse perimeter security**:
   * Ingress security applied generically at network boundaries.
   * Services could not bind agent-specific governance policies, such as Model Armor real-time DLP inspection or fine-grained tool authorization.

We must define whether and how Cloud Run's newly released Gemini Enterprise Agent Platform features (`--functional-type agent` and `--identity-type agent-identity`) apply to Conductor v3's architecture.

---

## 2. Decision

We declare Conductor v3's Cloud Run service as an AI Agent by configuring `run.googleapis.com/functional-type: agent` and `run.googleapis.com/identity-type: agent-identity`:

1. **Designate Cloud Run as the primary agent orchestrator**:
   * Even though deep model reasoning executes on Vertex AI Agent Engine, the Go backend on Cloud Run acts as the front door, API gateway, and primary orchestrator.
   * The Cloud Run service handles incoming user requests, manages session state, and invokes downstream tools. It warrants first-class agent identity.

2. **Automate registration in the central Agent Registry**:
   * Tagging the service with `functional-type: agent` automatically registers Conductor v3 in Google Cloud's centralized **Agent Registry**.
   * Platform administrators, security teams, and automated governance dashboards gain immediate catalog visibility across all environments (`dev`, `staging`, and `prod`).

3. **Adopt system-managed SPIFFE identities**:
   * We replace custom service accounts with system-assigned **SPIFFE identities** (`--identity-type AGENT_IDENTITY`).
   * Cloud Run automatically assigns the built-in `roles/run.agent` IAM role. This grants zero-configuration access to Vertex AI Foundation Models and Agent Engine without managing long-lived keys.

4. **Leverage zero-VPC internal mTLS communication**:
   * Cloud Run issues cryptographically bound JWT tokens for agent identity.
   * Services configured with `ingress: internal` communicate with downstream agents and Model Context Protocol (MCP) tool servers using mTLS-bound tokens, eliminating VPC peering overhead.

---

## 3. Before and after comparison

| Operational Dimension | Before (Generic Cloud Run Workload) | After (`--functional-type agent`) |
| :--- | :--- | :--- |
| **Platform Classification** | Treated as a generic HTTP container or web server. | Recognized explicitly as an AI Agent or MCP Server. |
| **Enterprise Discovery** | Untracked workload; invisible to central AI governance. | Automatically indexed in Google Cloud's **Agent Registry**. |
| **Workload Identity** | Requires manual service account creation and key management. | System-managed, cryptographically verifiable **SPIFFE identity**. |
| **Model IAM Permissions** | Requires manual binding of `roles/aiplatform.user`. | Built-in `roles/run.agent` role automatically assigned. |
| **Inter-Service Networking** | Requires VPC peering, subnets, and Private Service Connect. | Secure mTLS-bound JWT tokens without VPC infrastructure. |
| **Tool / MCP Integration** | Requires custom proxy authentication for tool endpoints. | Integrated with Identity-Aware Proxy (IAP) and Unified Access Policy (UAP). |
| **Supply Chain Posture** | Standard container deployment without agent-specific checks. | Combined with Binary Authorization and SLSA Level 3 provenance. |

---

## 4. Architecture and interaction flow

```mermaid
graph TD
    Client["User Browser<br/>(Flutter Web WASM)"] -->|HTTPS / OAuth| CR["Cloud Run Service: conductor-v3<br/>(--functional-type AGENT)<br/>• Front Door & Orchestrator<br/>• System SPIFFE Identity<br/>• Model Armor DLP Filter"]
    
    subgraph Google Cloud Platform
        CR -->|SPIFFE JWT mTLS| MCP["Cloud Run MCP Tool Servers<br/>(--functional-type MCP_SERVER)"]
        CR -->|ADK Client / gRPC| VAE["Vertex AI Agent Engine<br/>• Python Reasoning Engine (ADK)<br/>• Multi-turn Tool Calling<br/>• Golden Eval Metrics"]
        VAE -->|Gemini API| FND["Vertex AI Foundation Models<br/>(Gemini 3.5 Flash)"]
    end

    CR -.->|Automated Registration| AR["Central Agent Registry<br/>(Enterprise Governance Pane)"]
```

---

## 5. Declarative manifest implementation

In [`infra/cloudrun/service-v3.yaml.template`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/cloudrun/service-v3.yaml.template), the settings are declared at both Service and Revision template levels:

```yaml
apiVersion: serving.knative.dev/v1
kind: Service
metadata:
  name: conductor-v3-prod
  labels:
    app: conductor-v3
    functional-type: agent
    runtime: go-cloud-run
  annotations:
    run.googleapis.com/ingress: all
    run.googleapis.com/launch-stage: GA
    run.googleapis.com/binary-authorization: default
    apphub.cloud.google.com/functional-type: agent
spec:
  template:
    metadata:
      labels:
        app: conductor-v3
        functional-type: agent
      annotations:
        run.googleapis.com/functional-type: agent
        run.googleapis.com/identity-type: agent-identity
        run.googleapis.com/identity-certificate-enabled: "true"
        run.googleapis.com/binary-authorization: default
```

### Command line equivalents

```bash
# Update agent orchestrator on Cloud Run
gcloud beta run services update conductor-v3 \
    --functional-type AGENT \
    --identity-type AGENT_IDENTITY

# Deploy a downstream MCP tool server
gcloud beta run services update conductor-mcp-tools \
    --functional-type MCP_SERVER \
    --iap
```

---

## 6. Consequences and trade-offs

### Positive consequences
* **Single-pane governance**: All enterprise agents register automatically in the Agent Registry.
* **Least-privilege security**: SPIFFE identities eliminate static service account keys and simplify audit logging.
* **Simplified architecture**: Agents securely call internal MCP servers across projects without VPC networking overhead.
* **Zero credential friction**: Out-of-the-box `roles/run.agent` binding enables direct access to Vertex AI models.

### Trade-offs and mitigations
* **Public Preview status**: The feature is currently in Public Preview. Deployment manifests isolate feature flags behind declarative templates and automated test suites.
* **Conceptual distinction**: Engineers must understand that Cloud Run hosts the agent orchestrator identity, while Vertex AI Reasoning Engine provides the execution environment for Python ADK tools.
