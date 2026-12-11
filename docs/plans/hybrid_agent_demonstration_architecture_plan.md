# Implementation Plan: Hybrid Agent-Supervised Demonstration Architecture & AutoCloud Enablement

> **Status**: Ready for Morning Execution  
> **Target Repository**: `/usr/local/google/home/averyn/agentdemos/rficonductorv2`  
> **Execution Mode**: Planning (`/plan`)  
> **Date**: September 11, 2026  

---

## Morning handoff: Immediate action checklist

When resuming at the start of the official workday, execute the following steps in order:

```mermaid
flowchart TD
    M1["1. Access Request<br/>(Join cloud-console-contrib-policy via Ganpati)"]
    M2["2. AutoCloud Registration<br/>(Run tt-cli add_principals for 105792947502)"]
    M3["3. Event Bridge Setup<br/>(Provision Pub/Sub topic and logging sink)"]
    M4["4. Console UI Verification<br/>(Verify /gemini/autocloud/sessions access)"]
    M5["5. Rehearsal Validation<br/>(Run demo_autopilot.py --dry-run)"]

    M1 --> M2 --> M3 --> M4 --> M5
```

### Action items

1. **Submit access request for `tt-cli` (Immediate)**:
   - Request membership in `cloud-console-contrib-policy` via Ganpati at [`http://g2/group/cloud-console-contrib-policy.prod`](http://g2/group/cloud-console-contrib-policy.prod) or [`go/grc`](https://goto.google.com/grc).
   - *Alternative*: Post in the AutoCloud open chat space at [`https://mail.google.com/mail/u/0/#chat/space/AAQAQ9e6MxM`](https://mail.google.com/mail/u/0/#chat/space/AAQAQ9e6MxM) to request a team member run the command on your behalf.
2. **Execute project registration**:
   - Once membership approves or propagates, run directly on Cloudtop:
     ```bash
     /google/bin/releases/cloud-console-experiments-team/tools/cli add_principals \
       --principals=105792947502 \
       --setting=GCP_AUTOCLOUD \
       --service_target=prod \
       --also_update_nonprod_allowlist
     ```
3. **Verify registration status**:
   ```bash
   /google/bin/releases/cloud-console-experiments-team/tools/cli check_principal \
     --principals=105792947502 \
     --setting=GCP_AUTOCLOUD \
     --service_target=prod
   ```
4. **Provision AutoCloud project event bridge**:
   ```bash
   # Create event topic and subscription in riccardo-blog-test-v1
   gcloud pubsub topics create autocloud-event --project=riccardo-blog-test-v1
   gcloud pubsub subscriptions create autocloud-event-subscription \
     --topic=autocloud-event \
     --project=riccardo-blog-test-v1

   # Create deployment event sink
   gcloud logging sinks create autocloud-deploy-sink \
     pubsub.googleapis.com/projects/riccardo-blog-test-v1/topics/autocloud-event \
     --log-filter='resource.type="cloud_deploy_target" OR jsonPayload.rollout:*' \
     --project=riccardo-blog-test-v1
   ```
5. **Verify Google Cloud Console route**:
   - Navigate to `https://console.cloud.google.com/gemini/autocloud/sessions?project=riccardo-blog-test-v1`.
6. **Validate autopilot sequence**:
   ```bash
   python3 scripts/demo_autopilot.py --dry-run
   pytest tests/
   ```

---


## Goal Description
Evolve the Conductor v3 presentation autopilot (`scripts/demo_autopilot.py`) from a standalone script collection into a **two-tier hybrid demonstration architecture**:
1. **Tier 1 (Deterministic Engine — Primary)**: Preserves the deterministic Python state machine for stage sequencing, exact dwell times, Cloud Build triggers, Cloud Deploy promotion gates, and 846 hermetic regression tests.
2. **Tier 2 (Agentic Supervisor — Extension)**: Adds a lightweight AI supervisor powered by Gemini Vision and Vertex AI Agent Engine. The supervisor provides visual DOM exception recovery (handling unexpected Google Cloud Console dialogs, redesigned buttons, or terms prompts), real-time presenter voice steering, and adaptive audience Q&A.

```mermaid
flowchart TD
    subgraph Presenter["Presenter Interaction"]
        Voice["Voice / Spoken Commands ('Skip to Stage 4')"]
        Obs["Audience Observation & Q&A"]
    end

    subgraph Tier2["Tier 2: Agentic Supervisor (Gemini Vision / Vertex AI Agent Engine)"]
        AS_Listen["Intent Parser & Speech Listener"]
        AS_Vision["Visual DOM Perception (Chrome DevTools MCP / CDP)"]
        AS_Recovery["Exception Resolver (Modal Dismissal, Button Relocation)"]
    end

    subgraph Tier1["Tier 1: Deterministic Engine (Python Core)"]
        SM["State Machine & Stage Barriers (Stage 1 to 5)"]
        PE["Pacing Engine (5–8s Calibrated Dwells)"]
        KE["Keystroke & Terminal Engine (xterm Keystrokes)"]
        GCP["GCP SDK Orchestrator (Cloud Build & Deploy)"]
    end

    subgraph Browser["Executive Presentation Surfaces (Chrome 9222)"]
        T1["Tab 1: Cloud Workstations Browser IDE"]
        T2["Tab 2: Cloud Build & Security Insights"]
        T3["Tab 3: Cloud Deploy Pipelines & Releases"]
        T4["Tab 4: Cloud Run Runtime Governance"]
        T5["Tab 5: Binary Authorization Admission Denial"]
    end

    Presenter -->|Voice Commands| AS_Listen
    AS_Listen -->|Stage Overrides| SM
    SM --> PE --> KE --> Browser
    SM --> GCP --> Browser

    Browser -.->|Unhandled Modal / DOM Drift| AS_Vision
    AS_Vision --> AS_Recovery
    AS_Recovery -.->|Inject Resolved Action| Browser
    AS_Recovery -.->|Resume Progression| SM
```

---

## User Review Required

> [!IMPORTANT]
> **Zero Dead Air Mandate**: The agent supervisor must operate strictly as an *asynchronous observer and fallback handler*. It must never block the primary execution loop during normal deterministic playback to preserve zero dead air during C-level executive briefings.

> [!WARNING]
> **Model Latency & Quota Boundaries**: Visual DOM recovery via Gemini Vision introduces a 1–2 second round-trip latency. Recovery routines must be guarded with strict fallbacks so model latency cannot stall the presentation.

---

## Developer Connect showcase update: Account connectors page

### What's new
Update the Developer Connect showcase sequence to begin on the **Developer Connect Account Connectors** page:  
`https://console.cloud.google.com/developer-connect/account-connectors?project=riccardo-blog-test-v1`  
The demonstration then transitions seamlessly to the **Connections** page (`/developer-connect/connections`).

### Why it matters
Enterprise leaders evaluate Developer Connect as a universal integration hub. Starting on Account Connectors proves that Google Cloud securely integrates a broad ecosystem of services:
- **Source Code Management (SCMs)**: GitHub, GitLab, Bitbucket Cloud, Bitbucket Data Center, GitHub Enterprise, and GitLab Enterprise.
- **Developer & Observability Platforms**: Sentry, Dynatrace, and New Relic.
- **Data & AI Ecosystems**: DataStax and Atlassian Rovo.
- **Enterprise Workspaces**: Google Drive and Google Docs.

This anchors the demo in real configured account connectors in project `riccardo-blog-test-v1` (`code-assist-gitlab-m9j0vqym`, `code-assist-github-m9j0w4sc`, `code-assist-google-m9j0x3fl`, and `code-assist-rovo-m9j0v0d6`).

---

## Investigation and fix: Developer Connect Insights 404 resolution

### What's new
During the live rehearsal, showcase view 2/7 routed to:  
`https://console.cloud.google.com/developer-connect/insights?project=riccardo-blog-test-v1`  
The Google Cloud Console displayed a 404 (Page Not Found) error.

### Why it matters
Broken routes violate the zero dead air invariant during executive demonstrations. The autopilot must render live, authoritative DORA metrics reliably.

---

### Root cause analysis

1. **Missing client-side console route**:
   - Examination of the Google Cloud Console Angular codebase (`cloud/console/web/developerconnect/routes.ts`) confirms `/developer-connect/insights` is not a registered route.
   - The registered routes under Developer Connect are strictly limited to `connections`, `account-connectors`, and setup wizards.
   - Any attempt to navigate directly to `/developer-connect/insights` results in a client-side route mismatch and a 404 page.

2. **DCI console surface architecture**:
   - Official Google Cloud documentation confirms Developer Connect Insights deployment telemetry is displayed within **Cloud Hub** (App Hub) under **Deployments**.
   - This view is available only for App Hub-enabled folders (`https://console.cloud.google.com/hub/deployments?project={project_id}`).
   - Within Developer Connect, Insights is configured at the repository level via the `InsightsConfigService` (`developerconnect.googleapis.com/insightsConfigs`), rather than a standalone dashboard tab.

3. **Missing backend configuration**:
   - Inspection of `riccardo-blog-test-v1` in `us-central1` via `gcloud developer-connect insights-configs list` returned zero active resources.
   - No `InsightsConfig` resource was created or linked to the active GitHub repositories.

4. **Authoritative location for DORA metrics in Cloud Console**:
   - Google Cloud provides native, built-in DORA metrics directly inside **Cloud Deploy**.
   - The delivery pipeline detail view features a built-in **DORA Metrics Scorecard** (`cloud/console/web/cloud_deploy/delivery_pipelines/metrics_scorecard/metrics_scorecard.ng.html`).
   - The scorecard visualizes deployment frequency, deployment failure rate, and rollout velocity over daily, weekly, and monthly periods.
   - Cloud Deploy is already fully configured and active in the demo (`conductor-v3-pipeline` in `us-central1`).

---

### Proposed remediation paths

We evaluate three remediation paths for showcase view 2/7:

| Option | Target URL / Action | Telemetry Displayed | Feasibility & Risk |
| :--- | :--- | :--- | :--- |
| **Option 1 (Recommended): Cloud Deploy DORA Metrics Scorecard** | `https://console.cloud.google.com/deploy/delivery-pipelines/{region}/conductor-v3-pipeline?project={project_id}` | Built-in DORA scorecard (Deployment Frequency, Failure Rate, Rollout Velocity). | **Zero risk**. Built-in feature, fully provisioned, immediately accessible. |
| **Option 2: Developer Connect Repository Overview** | `https://console.cloud.google.com/developer-connect/connections/{region}/Github-testing?project={project_id}` | Sovereign GitHub connections, repository links, and metrics collection toggles. | **Zero risk**. Live connection verified; highlights tokenless security architecture. |
| **Option 3: App Hub Deployments Dashboard** | Provision `insights-configs` via `gcloud` and navigate to `/hub/deployments`. | Cross-service deployment events and commit-to-runtime graph. | **Moderate risk**. Requires folder-level App Hub enablement and CAIS ingestion lag. |

---

### Implementation steps for Option 1 & Account Connectors

1. **Update `scripts/demo_autopilot.py`**:
   - Add `dwell_devconnect_account_connectors_s` to `PacingConfig` (6.0s rehearsal, 8.0s recording).
   - Implement `showcase_developer_connect_account_connectors(self) -> str`:
     - URL: `https://console.cloud.google.com/developer-connect/account-connectors?project={self.project_id}`
     - Highlights multi-service connectivity across GitHub, GitLab, Google Drive, and Atlassian Rovo.
   - Retain `showcase_developer_connect(self) -> str`:
     - URL: `https://console.cloud.google.com/developer-connect/connections?project={self.project_id}`
     - Highlights tokenless repository linking and zero long-lived credentials on disk.
   - Rename `showcase_developer_connect_insights` to `showcase_dora_delivery_metrics`:
     - URL: `https://console.cloud.google.com/deploy/delivery-pipelines/{self.region}/conductor-v3-pipeline?project={self.project_id}`
     - Focuses on the built-in DORA Metrics Scorecard (`cfc-scorecard`).
   - Wire the updated 8-view sequence into the Cloud Build dwell loop:
     1. Account Connectors (Multi-service ecosystem)
     2. Developer Connect Connections (Tokenless repo links)
     3. Cloud Deploy DORA Metrics Scorecard (Velocity & stability)
     4. Cloud Build Security Insights side panel
     5. Artifact Registry conductor-repo summary (Scanning enabled)
     6. Artifact Registry conductor-v3 image digests
     7. Artifact Registry Vulnerabilities & Malicious Packages tab
     8. Artifact Registry Dependencies tab

2. **Update test battery (`tests/test_demo_autopilot.py`)**:
   - Update unit tests covering showcase URLs, pacing presets, and method signatures.
   - Verify 100% test pass rate across the full 846-test regression suite.

---

## AutoCloud project requirements and enablement plan

### What's new
Evaluation of whether the full prerequisites for AutoCloud (Autonomous Cloud) can be enabled in project `riccardo-blog-test-v1` (Project Number: `105792947502`).

### Why it matters
AutoCloud provides autonomous SRE and DevOps worker agents (such as Rollout Reviewer and Incident Manager) across Google Cloud Console, Antigravity CLI, and MCP surfaces. Connecting live AutoCloud capabilities to our demonstration provides executive audiences with a seamless bridge from Dev2Prod to autonomous operations.

### Feasibility and requirement audit for `riccardo-blog-test-v1`

| Requirement Category | Resource / Component | Project State in `riccardo-blog-test-v1` | Can It Be Enabled? |
| :--- | :--- | :--- | :--- |
| **GCP Core APIs** | `cloudaicompanion.googleapis.com` | **Enabled** | **Yes** (Active) |
| **GCP Core APIs** | `clouddeploy.googleapis.com` | **Enabled** | **Yes** (Active) |
| **GCP Core APIs** | `developerconnect.googleapis.com` | **Enabled** | **Yes** (Active) |
| **GCP Core APIs** | `pubsub.googleapis.com` | **Enabled** | **Yes** (Active) |
| **GCP Core APIs** | `artifactregistry.googleapis.com` | **Enabled** | **Yes** (Active) |
| **GCP Core APIs** | `binaryauthorization.googleapis.com` | **Enabled** | **Yes** (Active) |
| **GCP Core APIs** | `cloudbuild.googleapis.com` | **Enabled** | **Yes** (Active) |
| **GCP Core APIs** | `apphub.googleapis.com` | **Enabled** | **Yes** (Active) |
| **GCP Core APIs** | `logging.googleapis.com` & `monitoring.googleapis.com` | **Enabled** | **Yes** (Active) |
| **Event Ingestion Bridge** | Pub/Sub Topic `autocloud-event` | Not yet created | **Yes** (Via `gcloud pubsub topics create`) |
| **Event Ingestion Bridge** | Cloud Logging Sink (Deploy & GKE filters) | Not yet created | **Yes** (Via `gcloud logging sinks create`) |
| **Trusted Tester Allowlist** | Setting `Setting.GCP_AUTOCLOUD` (Proto 827) | Pending TT registration | **Yes** (Via internal `tt-cli` / Buganizer) |
| **Console Route** | `console.cloud.google.com/gemini/autocloud` | Guarded by `canActivateAutocloud` | **Yes** (Active once TT allowlisted) |
| **Demonstration Prober** | `scripts/evaluate_autocloud_rollout.py` | Fully functional (5/5 checks pass) | **Yes** (Integrated into Stage 4) |

### Step-by-step enablement procedure

#### Step 1: Request access and run `tt-cli`
All Trusted Tester registrations in Pantheon are managed exclusively via `tt-cli` ([`go/pan-trustedtesters`](https://goto.google.com/pan-trustedtesters)).
1. Request membership in `cloud-console-contrib-policy` via [`http://g2/group/cloud-console-contrib-policy.prod`](http://g2/group/cloud-console-contrib-policy.prod) or [`go/grc`](https://goto.google.com/grc).
2. Once approved, run the command on Cloudtop:
   ```bash
   /google/bin/releases/cloud-console-experiments-team/tools/cli add_principals \
     --principals=105792947502 \
     --setting=GCP_AUTOCLOUD \
     --service_target=prod \
     --also_update_nonprod_allowlist
   ```
3. *Alternative*: Reach out to the AutoCloud team in the open chat space [`https://mail.google.com/mail/u/0/#chat/space/AAQAQ9e6MxM`](https://mail.google.com/mail/u/0/#chat/space/AAQAQ9e6MxM) or file a ticket in Buganizer under `cloud-boq-clientapi-aichat`.

#### Step 2: Provision project event bridge
Run the following commands in project `riccardo-blog-test-v1` to establish the Pub/Sub topic and logging sink:

```bash
# 1. Create the AutoCloud event topic
gcloud pubsub topics create autocloud-event --project=riccardo-blog-test-v1

# 2. Create the event subscription
gcloud pubsub subscriptions create autocloud-event-subscription \
    --topic=autocloud-event \
    --project=riccardo-blog-test-v1

# 3. Create Cloud Logging sink routing Cloud Deploy events to Pub/Sub
gcloud logging sinks create autocloud-deploy-sink \
    pubsub.googleapis.com/projects/riccardo-blog-test-v1/topics/autocloud-event \
    --log-filter='resource.type="cloud_deploy_target" OR jsonPayload.rollout:*' \
    --project=riccardo-blog-test-v1
```

#### Step 3: Connect AutoCloud Console to presentation autopilot
Once allowlisted, add AutoCloud Sessions as an optional live showcase view in Stage 4:
- URL: `https://console.cloud.google.com/gemini/autocloud/sessions?project=riccardo-blog-test-v1`
- Action: Surfaces active agent sessions, autonomous review plans, and human approval cards.

---

## Open questions

> [!NOTE]
> 1. **DORA Showcase Selection**: Confirming Option 1 (Cloud Deploy DORA Metrics Scorecard) alongside Developer Connect Account Connectors and Connections.
> 2. **AutoCloud Console Showcase**: Once `GCP_AUTOCLOUD` is allowlisted for `105792947502`, should we add `/gemini/autocloud/sessions` as a 9th showcase surface in the autopilot?
> 3. **Interaction Surface**: Should presenter voice steering be enabled via local WebRTC microphone streaming (`mic-serve`) or via terminal hotkey / slash command interrupts?
> 4. **Model Selection for Vision Recovery**: Should visual DOM recovery use Gemini 1.5 Flash (low latency, fast turnarounds) or Gemini 1.5 Pro (complex multi-frame reasoning)?
> 5. **Packaging Target**: Should Tier 2 be hosted as a sidecar process on Cloudtop or deployed as an agent tool on Vertex AI Agent Engine Runtime?

---

## Proposed changes

Grouped across three architectural layers:

---

### Layer 1: Deterministic Core Hook Interface (`scripts/demo_autopilot.py`)

Refactor the orchestrator to expose supervisor lifecycle hooks and dynamic interrupt handlers without altering existing CLI behaviors or pacing.

#### [MODIFY] `scripts/demo_autopilot.py`
- Add `SupervisorDelegate` interface with callbacks:
  - `on_stage_start(stage_id: int)`
  - `on_unhandled_dom_exception(page: Page, exception: Exception) -> bool`
  - `on_presenter_interrupt(command: str) -> Optional[int]`
- Expose external event queue for dynamic stage hopping (e.g., skip from Stage 2 to Stage 4).
- Maintain 100% backward compatibility for `--dry-run`, `--cdp`, and existing `--pace` presets.

```python
# Conceptual Interface Hook
class SupervisorDelegate(Protocol):
    def on_unhandled_dom_state(self, tab_id: int, snapshot: bytes) -> bool:
        """Invoked when standard DOM selectors fail to find expected elements."""
        ...

    def poll_spoken_interrupts(self) -> Optional[DemoCommand]:
        """Polls for asynchronous voice or hotkey stage override commands."""
        ...
```

---

### Layer 2: Agentic Supervisor Module (`agents/presentation_supervisor/`)

Implement the lightweight agent supervisor using Gemini Vision and Chrome DevTools Protocol.

#### [NEW] `agents/presentation_supervisor/__init__.py`
- Module initializer and configuration dataclasses.

#### [NEW] `agents/presentation_supervisor/visual_recovery_agent.py`
- Captures active page screenshot over CDP port 9222 upon DOM timeout.
- Uses Gemini 1.5 Flash Vision to identify unexpected dialogs (e.g. Terms of Service, survey popups, OAuth re-prompts).
- Locates affirmative action buttons (`[Done]`, `[Agree]`, `[Close]`, `[Skip]`) and emits click coordinates.
- Resumes primary state machine execution upon dismissal.

#### [NEW] `agents/presentation_supervisor/voice_steering_listener.py`
- Captures presenter narration via microphone stream.
- Recognizes stage-steering phrases:
  - *"Show Cloud Deploy canary"* -> Jumps immediately to Stage 4.
  - *"Pause here"* -> Extends current view dwell time indefinitely until *"continue"*.
  - *"Verify production health"* -> Advances to Stage 5.

---

### Layer 3: Test Battery & CI Verification (`tests/`)

Author mock supervisor harnesses and integration test suites.

#### [NEW] `tests/test_demo_supervisor_integration.py`
- Mocks CDP visual capture and validates supervisor recovery callback execution.
- Tests dynamic stage override queue under dry-run and mock CDP sessions.
- Validates fail-safe timeout handling if the vision model is unreachable.

#### [MODIFY] `tests/test_demo_autopilot.py`
- Add contract tests ensuring supervisor hooks do not degrade base execution speed.

---

## Verification Plan

### Automated Tests
1. **Unit & Contract Suite**:
   ```bash
   pytest tests/test_demo_supervisor_integration.py -v
   pytest tests/test_demo_autopilot.py -v
   ```
2. **Full Repository Regression**:
   ```bash
   pytest tests/
   ```
   *Expected outcome*: 100% pass across all tests with zero regressions.
3. **Dry-Run Supervisor Simulation**:
   ```bash
   python3 scripts/demo_autopilot.py --dry-run --supervisor=mock
   ```

### Manual Verification
1. **Live Visual Recovery Test**:
   - Inject an intentional mock modal or unexpected overlay into a Chrome tab on port 9222.
   - Run `python3 scripts/demo_autopilot.py --cdp --pace=rehearsal`.
   - Confirm the supervisor detects the modal, dismisses it, and resumes normal execution.
2. **Live Voice Steering Rehearsal**:
   - Speak *"Agent, skip to Cloud Deploy"* during Stage 2.
   - Confirm the orchestrator smoothly transitions Tab 3 into focus.
