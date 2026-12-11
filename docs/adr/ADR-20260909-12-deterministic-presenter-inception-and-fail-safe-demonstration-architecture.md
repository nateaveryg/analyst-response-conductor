# Architectural decision record: Deterministic presenter inception and fail-safe demonstration architecture

> **ADR ID:** ADR-20260909-12  
> **Status:** Accepted  
> **Date:** 2026-09-09  
> **Deciders:** Solutions Architect, Enterprise Presenter Engineering Lead, and Dev2Prod Advisory Team  
> **Scope:** Cloud Workstations, Antigravity AI Pairing, Executive Briefing Center (EBC) Demonstration Flow, and Zero-Trust Governance  
> **Related:** [ADR-20260903-08](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260903-08-production-canary-agent-evaluation.md), [ADR-20260903-09](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260903-09-binary-authorization-cloud-run-provenance.md), [ADR-20260908-10](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260908-10-cloud-run-functional-type-agent-and-identity.md), [ADR-20260908-11](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260908-11-cloud-workstations-sovereign-git-delivery-and-developer-connect.md)

---

## 1. Context and problem statement

During executive briefings, presenters showcase the full lifecycle. Demonstrations span developer inception in Cloud Workstations to production canary deployment on Cloud Run.

In initial rehearsal runs, developer inception was triggered via non-interactive headless CLI execution:
```bash
agy -p "Update the RFI Conductor compliance corpus with 3GPP standards and add the corresponding evaluation test."
```

Live evaluation identified three critical architectural and operational failure modes in this approach:

1. **Headless permission deadlocks and quotation sensitivity**:
   * Headless print mode (`-p` / `--print`) cannot prompt for interactive tool execution permissions. Shell tool requests abort with:
     ```text
     error returned - jetski: no output produced a tool required the "command" permission that headless mode cannot prompt for
     ```
   * Furthermore, copy-pasting prompts with typographic curly quotes (`“` and `”`) causes POSIX shell word splitting, triggering:
     ```text
     Error: unexpected argument "the"
     ```

2. **Network latency, dead air, and API timeouts**:
   * Invoking remote LLM inference across private VPC NAT creates non-deterministic latency. Responses can take 30 to 120 seconds during live briefings.
   * Network interruptions or gateway timeouts produce unhandled exceptions:
     ```text
     timeout waiting for response
     ```
   * In C-level briefings, 60 seconds of silent terminal blinking drains executive momentum.

3. **Audience engagement mismatch**:
   * C-level executives (CIOs, CTOs, and CISOs) do not evaluate developer platforms by watching silent terminal text scroll.
   * Headless CLI execution masks agentic intelligence, making transformative AI pairing resemble an opaque batch script.

We must define an architectural standard for interactive executive engagement. The standard guarantees zero dead air, and it provides deterministic demonstration fallbacks.

---

## 2. Decision: The 3-surface demonstration architecture with three-tier inception model

We adopt the **3-Surface Demonstration Architecture** paired with a three-tier inception model:
* **Option A: Interactive Pairing** (`agy -i`) for live human-AI dialogue.
* **Option B: Deterministic Seed Accelerator** (`scripts/seed_3gpp_compliance.py`) for zero-latency fallbacks.
* **Option C: Autonomous Presentation Autopilot** (`scripts/demo_autopilot.py`) for automated rehearsals and recordings.

```mermaid
flowchart TD
    subgraph S1["Surface 1: Sovereign Developer Cockpit (Workstation IDE)"]
        IDE["Cloud Workstation Web IDE (nokia-ebc-demo)"]
        NoCreds["Zero PATs / SSH Keys on Disk (ADR-11)"]
        Cost["IdleAction.SUSPEND (70% Compute Cost Savings)"]
    end

    subgraph S2["Surface 2: High-Trust Inception (Three-Tier Inception Model)"]
        AgyInteractive["Option A: Interactive Pairing (agy -i)"]
        SeedFallback["Option B: Deterministic Seed (<50ms, scripts/seed_3gpp_compliance.py)"]
        Autopilot["Option C: Autonomous Autopilot (scripts/demo_autopilot.py)"]
        VisualDiff["Visual Diff (data/golden_eval_dataset.json)"]
        FastTest["Local Unit & Compliance Tests (Go sub-10ms / Python)"]
    end

    subgraph S3["Surface 3: Enterprise Control Plane (Google Cloud Console)"]
        CB["Cloud Build: SLSA Level 3 Provenance & Syft SBOM"]
        BA["Binary Authorization: Live Denial (HTTP 412)"]
        CR["Cloud Run: SPIFFE Identity & Sub-40ms Runtime"]
    end

    IDE --> S2
    SeedFallback --> VisualDiff
    AgyInteractive --> VisualDiff
    Autopilot --> VisualDiff
    VisualDiff --> FastTest
    FastTest --> S3
```

---

## 3. Core architectural pillars

### Pillar 1: High-contrast 3-surface executive narrative

The presentation maps directly to C-level business outcomes across three dedicated surfaces:

| Presentation surface | Primary audience | Core value proposition & live proof |
| :--- | :--- | :--- |
| **Surface 1: Cloud Workstation IDE** | **CIO & Head of Engineering** | • Instant onboarding: developer coding in 90 seconds without imaging laptops.<br> • Cost governance: `IdleAction.SUSPEND` cuts compute spend by 70%.<br> • Zero secret leakage: no PATs or keys stored on disk (ADR-11). |
| **Surface 2: Visual Inception & Diffs** | **CTO & Chief Architect** | • Context-aware acceleration: agent updates 3GPP standard and writes tests.<br> • High-velocity feedback: Go backend tests pass in under 10ms.<br> • Sovereign commits: clean Git history staged locally without remote tokens. |
| **Surface 3: Cloud Console & Denial** | **CISO & Enterprise Security** | • Supply chain trust: signed SLSA Level 3 provenance and Syft SPDX SBOMs.<br> • Guardrail enforcement: untrusted container denied instantly with HTTP 412.<br> • Runtime governance: SPIFFE workload identity and Model Armor DLP. |

### Pillar 2: Three-tier inception model (interactive TUI, deterministic accelerator, and autonomous autopilot)

Presenters are equipped with three distinct paths inside the workstation:

1. **Option A: Interactive Antigravity Pairing (`agy -i`)**:
   * Uses `-i` / `--prompt-interactive` rather than headless `-p`.
   * Displays the interactive terminal UI, streaming model reasoning and interactive tool confirmation prompts.
   * Best suited when network latency is verified and live human-AI dialogue is desired.

2. **Option B: Deterministic Presenter Accelerator (`scripts/seed_3gpp_compliance.py`)**:
   * Executes locally in under 50 milliseconds with zero external API or network dependencies.
   * Idempotently injects `SCENARIO-013` (3GPP Release 19 & ISO 42001) into `data/golden_eval_dataset.json`.
   * Automatically generates `tests/test_compliance_3gpp.py` verifying semantic groundedness SLAs (0.94 >= 0.90).
   * Supports `--revert` to restore the repository to an untracked, clean baseline state in under 10ms.
   * Eliminates the risk of dead air, quota throttling, or network timeouts during live executive briefings.

3. **Option C: Autonomous Presentation Autopilot (`scripts/demo_autopilot.py`)**:
   * Orchestrates Chrome browser tabs across all five demonstration stages.
   * Executes the actual live Antigravity CLI (`/usr/bin/agy`, v1.1.22) by default in Stage 1.
   * Employs `--dangerously-skip-permissions` to auto-approve tool execution natively without terminal hangs.
   * Protects live execution with a 60-second xterm DOM polling timeout guard.
   * Injects `Control+c` and falls back gracefully to Option B if remote inference times out.
   * Provides `--use-deterministic-seed` (or `--inception-mode=seed`) for instant zero-latency rehearsal.
   * Connects via Chrome DevTools Protocol (CDP) over an SSH reverse tunnel to macOS Chrome.
   * Injects keystrokes into Code-OSS xterm DOM elements with realistic 30–60ms typing intervals.
   * Triggers live regional Cloud Build submissions and navigates Tab 2 to live build logs.
   * Coordinates authentic Cloud Deploy releases and manages pending approval gates in Tab 3.
   * Supports recording, rehearsal, and fast pacing modes alongside headless `--dry-run`.
   * Cleans up state automatically on exit or via `--revert`.

### Pillar 3: Environment PATH and hermetic testing

Workstation developer environments configure `/usr/local/go/bin` in `/home/user/.bashrc`.
Local unit tests (`go test -mod=vendor -v ./internal/governance/...`) execute in under 10 milliseconds. This proves to engineering executives that local developer ergonomics remain instantaneous inside hermetic containers.

### Pillar 4: Autonomous presentation autopilot and remote browser control

The Option C autopilot incorporates four core architectural systems:

1. **Remote browser DevTools Protocol (CDP) architecture and macOS automation**:
   * Cloudtop connects to Chrome running on macOS via an SSH reverse port tunnel (`9222:127.0.0.1:9222`).
   * A dedicated launcher script (`scripts/launch_macos_rehearsal.sh`) automates Chrome startup, port verification, and reverse tunnel creation.
   * A dedicated `--user-data-dir` on macOS prevents singleton conflicts and retains active Google SSO authentication.
   * Autopilot provides a built-in listener (`--wait-for-cdp`) that polls port 9222 with a countdown timer.
   * The controller attaches directly to existing browser contexts, opening and coordinating the five presentation tabs.

2. **Code-OSS browser terminal keystroke injection**:
   * The controller discovers xterm terminal textareas (`textarea.xterm-helper-textarea`) across top-level and nested iframe DOM trees.
   * Keystrokes stream at natural human cadences (30–60ms per character) with interactive prompt detection.
   * If DOM elements are unavailable, the engine falls back to simulated terminal output.

3. **Live Google Cloud Build and Cloud Deploy coordination**:
   * Builds submit asynchronously to `riccardo-blog-test-v1` in `us-central1`, rendering fresh timestamps and SLSA Level 3 provenance.
   * The controller navigates Tab 2 dynamically to the active Google Cloud Console build log URL.
   * Releases advance through `conductor-v3-pipeline`, detect `approvalState: NEEDS_APPROVAL`, and expose Tab 3 approval dialogs.
   * Approval dispatches through dual paths using Playwright DOM button clicks and `gcloud deploy rollouts approve`.

4. **Resilient pacing presets and idempotent state reversion**:
   * Three presets (`recording`, `rehearsal`, `fast`) calibrate dwell times across diffs, test runs, and approval gates.
   * Concurrency locks (`fcntl.flock`) and universal 10.0-second subprocess timeouts prevent race conditions and hangs.
   * Running `--revert` cleans git commits, releases process locks, and cancels unapproved rollouts.

---

## 4. Consequences

### Positive consequences

* **Authentic Antigravity CLI live execution**: Stage 1 executes live Antigravity CLI by default, streaming real model reasoning.
* **Fail-safe timeout protection**: Autopilot automatically cancels stalls and transitions to deterministic seeding if inference exceeds 60 seconds.
* **Zero presentation dead air**: Presenters can fall back immediately to the deterministic generator without audience disruption.
* **Resilient to network and quota anomalies**: Briefings remain 100% operational even during cloud network throttling or API rate limits.
* **Executive-grade visual storytelling**: Replaces terminal scrolling with visual side-by-side diffs, passing test suites, and live Binary Authorization denial screens.
* **Automated rehearsal and screen recording**: Option C enables flawless video recordings and automated end-to-end rehearsals.
* **Idempotent rehearsal reset**: Presenters run `./scripts/demo_autopilot.py --revert` to reset demo state. Baseline restoration completes in milliseconds between briefing sessions.

### Operational constraints

* **Workstation CLI pre-flight**: Ensure `/usr/bin/agy` (v1.1.22) is installed and executable via `prepare_customer_demo.sh` before live briefings.
* **Single-turn auto-approval**: Automated Antigravity invocations must include `--dangerously-skip-permissions` to prevent terminal deadlocks.
* **No unattended headless execution**: Live demonstrations must avoid bare `agy -p` commands without `--dangerously-skip-permissions` and deterministic fallbacks.
* **Quote hygiene**: Documentation and cheat sheets must use straight ASCII single quotes (`'...'`) to prevent shell word splitting.
* **Sovereign commit integrity**: Pre-seeded changes must be staged via `git commit` to maintain alignment with ADR-20260908-11.

---

## 5. Next steps: Presenter-led guided rehearsal

Following the automated verification and audit of Option C, the immediate operational milestone is presenter validation:

1. **Presenter-led guided rehearsal**:
   * The presenter launches the automated rehearsal tunnel on macOS via `./scripts/launch_macos_rehearsal.sh`.
   * Alternatively, the presenter opens Chrome manually with remote debugging and starts the SSH reverse tunnel.
   * The presenter executes `python3 scripts/demo_autopilot.py --wait-for-cdp --pace=rehearsal`.
   * Autopilot awaits tunnel connectivity, attaches to browser tabs, and coordinates all demonstration stages.
   * The presenter reviews tab switching, terminal typing speed, build log presentation, and Cloud Deploy approval prompts.

2. **Rehearsal baseline reset**:
   * The presenter runs `python3 scripts/demo_autopilot.py --revert` to verify clean state restoration.

3. **Final screen recording**:
   * Upon successful rehearsal validation, the presenter executes the recording run (`--pace=recording`) for final publication.

