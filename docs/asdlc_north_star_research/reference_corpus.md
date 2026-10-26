# ASDLC North Star Research Corpus

This corpus consolidates the four mandatory primary sources for the Senior OPM Strategic Input & Deployment Differentiation Deliverable:
1. **Google Cloud ASDLC North Star Document (`13JZApwvymQxAEf-uF2azmmAy086poc_AlKc5rHTQ7IU`)** – Including all 22 inline reviewer comments and footnotes by Nate Avery (`averyn@google.com`) and Vikas Anand (`vikasan@google.com`).
2. **Unscripted Conference (Boston, Sept 16-17, 2026) Field Notes** – Extracted from Gmail message `1a0afd89a5afeb7b` (`Notes from the unscripted conf`, sent by Nathaniel Avery).
3. **Harness AI Positioning (`https://www.harness.io/why-harness`)** – Extracted live on Sept 17, 2026.
4. **Anthropic AI-Native SDLC Playbook (`https://academy.claude.com/courses/ai-native-sdlc-playbook`)** – 14-lesson framework and 6-stage loop extracted live on Sept 17, 2026.

---

## Source 1: Google Cloud ASDLC North Star Doc (`13JZApwvymQxAEf-uF2azmmAy086poc_AlKc5rHTQ7IU`)

### Title: Hardened SDLC in an Agentic World
- **Authors**: Anoosh Saboori, Adam Michelson, Vikas Anand, Nate Avery, Al Huizenga
- **Reviewers**: Joel Friedman, Nick Yesin, Wendy Dembowski

### Core Thesis in Current Draft
- Hardening the SDLC in an agentic world does not mean replacing proven software engineering disciplines; it means hardening the code produced by the SDLC through deterministic guardrails, scaffolding, and provenance.
- "Same verbs, different nouns": Non-deterministic generation + exponential velocity requires deterministic outcomes (SLSA provenance, vulnerability scanning, least-privilege guardrails, compliance enforcement).
- Anchors with **Antigravity (AGY)**, supports external harnesses (Cursor, GitHub, Claude Code, custom harnesses via MCP), and operates alongside **Gemini Enterprise Agent Platform (GEAP)** ("Building with Agents" vs. "Running with Agents").

### Critical Gaps & Strategic Feedback in Inline Comments (Nate Avery & Vikas Anand)
- **[^1] Lessons Learned Deploying Agents Securely**: Incorporate empirical lessons from deploying agents securely (`1BIjTnUTldQ2DBUEH8p9Dh5swLQwcnk1W-ofxcHaYuC8`).
- **[^2] Dynamic Pipelines**: Clarify what a "dynamic pipeline" actually means in operational practice.
- **[^3] & [^15] App Hub Application-to-Owner Mapping & Full-Environment Patch Validation**:
  - Long-term North Star: Recreate the full customer application environment (Frontend, Backend, Databases) for regression testing zero-day patches.
  - Immediate Differentiation Today: Tie vulnerabilities and recommended package updates directly back to **applications and application owners through App Hub**, routing actionable recommendations via PRs or into the customer's Change / Incident Management system (e.g., ServiceNow).
  - Enterprise Reality: Customers have 20+ year-old applications and pin package versions because they are tested and known. They fear upgrading zero-day vulnerabilities without knowing if regression tests across the full multi-tier app (FE, BE, DB) will succeed.
- **[^4] Agent Evaluation During Deployment**: Explicitly highlight the appropriate level of agent evaluation (`continuous evals` + post-deploy verification) during the deployment lifecycle.
- **[^5] Crawl -> Walk -> Run Change Management & Two-Party Approvals**: Approval gates must be customer-defined and routed through the customer's established Change Management System / Change Advisory Board (CAB) until enough trust is earned to enable automated approval ("Crawl -> Walk -> Run" automation enablement).
- **[^8] Code Review**: Code Review is missing as a top-level pillar in the Properties table.
- **[^9] Role of Cloud Workstations**: Clarify why Cloud Workstations is positioned in build/runtime vs. Golden Path developer/agent sandboxing.
- **[^10] Dependency Management & Assured OSS**: Add Dependency Management — **Assured Open Source Software (AOSS)** and **Artifact Registry** as the primary upstream source for packages to prevent dependency confusion attacks and typosquatting.
- **[^11] & [^13] Cloud Deploy as the Centerpiece of Deployment Orchestration**:
  - The current draft focuses heavily on Cloud Build and Binary Authorization while omitting **Cloud Deploy**!
  - **Cloud Deploy** is our premier deployment orchestration engine: offering progressive delivery (canary/blue-green), customer-defined verification steps (`verifyJob` / `postdeployJob`) before phase promotion, promotion across environments (`Dev -> Stage -> Prod`), and enterprise policy guardrails such as **deploy policies blocking deployments during freeze windows** (Black Friday, cyber holidays, network/storage maintenance windows).
- **[^12] & [^18] SBOM-to-Runtime Linkage**: SLSA and SBOM are foundational (not new to ASDLC), but the true unsolved gap is tying the **SBOM to what is actually running in production** and mapping it to App Hub services.
- **[^14] Continuous Compliance Drift via SCC Audit Manager**: Stress continuous management of compliance drift via **Security Command Center (SCC) Audit Manager** for NIST 800-53, SOC 2, PCI-DSS, ISO 42001, and FedRAMP.
- **[^16] GKE alongside Cloud Run & Agent Engine**: Address enterprise customers hosting agentic workloads and open-weight models (vLLM + ADK) on **Google Kubernetes Engine (GKE)** in addition to Cloud Run and Vertex AI Agent Engine.
- **[^17] Expanded Metrics Beyond DORA & Token ROI**: Emphasize that new agentic metrics supplement—not replace—**DORA and SPACE**. Add metrics for: number of experiments authored, number of apps/agents authored by citizen developers, and production adoption/usage rates of citizen-developer agents.
- **[^19] Deterministic Static Analysis vs. Non-Deterministic LLM Scanning**: Security professionals will not abandon deterministic SAST/SCA scanners until LLMs prove predictable cost/benefit and consistent, repeatable results.
- **[^20], [^21], [^22] Competitive & Security Ecosystem**: Explicitly weave in **Wiz** (cloud/runtime security graph), **Claude / Anthropic**, and **"Securing WITH Agents"** alongside **"Securing Agents"**.

---

## Source 2: Unscripted Conference (Boston, Sept 16-17, 2026) Field Notes (`1a0afd89a5afeb7b`)

Key enterprise customer & practitioner observations captured by Nate Avery at Harness `{unscripted}` Boston:
1. **Small Batches & Finishing vs. Starting**: "You still need small batches of code; don't just start more things, but finish more things."
2. **Platform Engineering Owns Guardrails & Context**:
   - Platform teams build the guardrails for both humans and agents.
   - Heavy investment in keeping MCP servers up, governed, and connected.
   - **Context accuracy is existential**: "Bad code can get multiplied across your entire enterprise due to bad / outdated context."
   - **Golden Paths create freedom**: "Golden paths aren't going away... Giving customers the guardrails to veer off of those paths is critical; the company has a lot of old software (20+ years old) and they need a path to move forward. Which databases are allowed to be used? You don't want the agent to spin up a DB type that the company doesn't want. Let agents build given the specs and guardrails so that the agent is pulling from pre-approved items. The freedom to operate comes from having guardrails." (Links directly to Google Cloud **Application Design Center (ADC)** and **Artifact Registry**).
3. **Human-in-the-Loop (HITL) & Accountability**:
   - "Humans still have accountability and that's the hang up."
   - "All things being equal, do you treat deploying code written by a human more than code written by an agent? A payment system change gets humans in the loop. The human has to validate that the intent matches what's written."
   - "The SRE bot still isn't allowed to make all changes automatically — example: there's a missing index on a DB, so add the index, but that locks up the IO on the DB."
   - "Humans in the loop are super valuable when it comes to risk/reward of upgrading a Java version (.NET upgrades incrementally improving)."
   - Citizen developers create more apps, requiring clear ownership traceability ("tell me who was the developer? trace that back to an owner").
4. **Autonomy Maturity Asymmetry (Write L3 vs. Deploy L2 vs. Security L1)**:
   - Industry maturity is uneven: **Software Writing is at L3**, **Deployment is at L2**, and **Security is at L1**.
   - Regulated entities (e.g., banks) are at L1 trying to reach L2, struggling to define governance and get management to accept risk.
   - Impediment to L3 deployment is **risk**, not coding speed.
5. **The Deployment & Change Advisory Board (CAB) Reality**:
   - "A software delivery system needs to be safe, fast, and reliable. The outcome you're looking for is code that lands that doesn't expose your company to security flaws, or takes you out of compliance."
   - "Those controls / guardrails intentionally slow things down so that folks can consider them in the scope of the broader business context and an understanding of what else is going on — like maintenance windows by the Network team, server patching, and storage upgrades. **Change Advisory Boards are about scheduling as much as anything else.**"
   - **Fast Rollback & End-to-End Testing**: "Deployment — can you roll back quickly? Test coverage is huge — it can't just be unit testing. You need end-to-end testing."
6. **Vulnerability Remediation & The Unsolved SBOM-to-Production Gap**:
   - "Agentic solutions to fix a vulnerability — a four-line problem might be fixed by an agent writing 2,000 lines — that's hard to test and validate."
   - "Not solved: **a tie between the SBOM and what's running in production**; 0-days still require bringing in everyone across disciplines. What we are running vs. what we think we are running are often different."
   - "You want a security agent doing review that has the **whole application context**."
   - **Harness Research on LLM Vulnerability Scanning**: Running the same LLM scan on the same repo didn't always lead to the same results, duration, or cost. Deterministic SAST/SCA scanners aren't going away because security leaders need predictable cost and deterministic repeatability.

---

## Source 3: Competitor Analysis — Harness AI (`https://www.harness.io/why-harness`)

- **Core Tagline**: *"Why Harness AI | Make It Safe to Ship Fast — Automate every phase of software delivery so speed and safety stop being a trade-off."*
- **Key Architectural Claims**:
  1. **Software Delivery Knowledge Graph**: Connects CI, CD, Feature Flags, Infrastructure Automation, Database DevOps, Artifact Registry, AI Test Automation, Resilience Testing, AppSec, AI Cost Management, AI SRE, and Internal Developer Portal (IDP).
  2. **Two Agent Classes**:
     - **Expert Agents** (15+ domain specialists) routed via Harness AI Chat or MCP Server (integrating with Cursor, Claude Code, Windsurf).
     - **Worker Agents** executing as governed pipeline steps (Autofix, Code Coverage, Vulnerability Remediation, Code Review).
  3. **Continuous Verification**: Unsupervised ML analyzing observability data to automatically roll back failed deployments (built since 2017, 2.4B+ pipeline executions).
- **Where Harness Is Vulnerable / Where Google Cloud Differentiates**:
  - Harness is a **third-party overlay orchestration layer**; it does not own the underlying cloud runtime (Cloud Run, GKE, Vertex AI Agent Engine), the identity plane (Workload Identity Federation, IAM Agent Identity), the cloud-native application topology graph (**App Hub** + **Wiz** runtime graph), or cryptographic kernel/cluster admission (**Binary Authorization** + **SCC Artifact Guard**).
  - Harness's own research at `{unscripted}` admitted LLM scanning is non-deterministic in cost and output — reinforcing Google Cloud's thesis of combining **deterministic Dev2Prod pipelines (Cloud Build, Artifact Analysis, Binary Authorization, Cloud Deploy)** with **grounded agentic intelligence (Antigravity, Cyber Flash, AutoCloud, Gemini Cloud Assist)**.

---

## Source 4: Competitor Analysis — Anthropic (`https://academy.claude.com/courses/ai-native-sdlc-playbook`)

- **Core Thesis**: Organizations write code with AI at unthinkable speed, so **the bottleneck has shifted from code generation to planning, review, testing, and deployment**, which still run at human speed.
- **The 6-Stage Artifact-Driven Loop (14 Lessons)**:
  1. **Plan**: Capture goals and constraints in versioned `intent.md`.
  2. **Design**: Generate `spec.md` in a single session.
  3. **Build**: Default to Plan Mode (`plan.md`), institutionalize context in `CLAUDE.md` and portable `Skills`, and run parallel subagents.
  4. **Test**: Give agents a local feedback loop + continuous evals in CI.
  5. **Deploy**: AI in the PR review loop, `hooks` as approval gates, and CI/CD integration.
  6. **Maintain**: Close the loop on production metrics by writing breached control bands back as a new `intent.md`.
- **Where Anthropic Stops / Where Google Cloud Differentiates**:
  - Anthropic provides a **model-and-repo-centric developer playbook** (`intent.md`, `CLAUDE.md`, CLI hooks, PR review). It operates inside the Git repository and developer CLI.
  - Anthropic **lacks an enterprise deployment & runtime infrastructure control plane**:
    - CLI hooks are not enterprise Change Advisory Board (CAB) or maintenance-window orchestrators (**Cloud Deploy** + ServiceNow integration).
    - `intent.md` does not solve the **SBOM-to-production runtime gap** or tell a platform team which 20-year-old Java application owner in **App Hub** is impacted by a zero-day CVE.
    - Anthropic cannot spin up **ephemeral full-stack multi-tier replica environments** (Cloud Run/GKE + Cloud SQL + Memorystore via **Application Design Center / Terraform**) to validate that a 4-line or 2,000-line agent patch doesn't lock up database I/O in production.
    - Anthropic lacks cryptographic admission enforcement (**Binary Authorization**) and continuous multi-framework compliance drift monitoring (**SCC Audit Manager** + **Wiz**).
