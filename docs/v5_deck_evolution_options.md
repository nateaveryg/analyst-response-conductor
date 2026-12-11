# Options to Evolve the Agentic Governance v4 Deck into v5

* **What's new**: Cataloged the four strategic options to evolve your 57-slide **Agentic Governance for the Enterprise (v4)** presentation into **v5**, incorporating Vikas Anand and John Day's **Cloud Foundations Advisory Council 2026 Uber Narrative** and takeaways from the Friday CAB Session Leads Sync.
* **Why it matters**: Aligning v5 with the Cloud Foundations Uber narrative ensures your deck serves both immediate **CAB 2026** sessions (locking October 8, 2026) and the **Cloud Next 2027** tentpole storyline while keeping your 57-slide v4 baseline untouched.

---

## 1. Reference links and baselines

| Resource | Link / ID | Notes |
| :--- | :--- | :--- |
| **Agentic Governance v4 Deck (57 slides, with your edits)** | [Open in Google Slides](https://docs.google.com/presentation/d/1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso/edit?usp=sharing&resourcekey=0-jwawFJmvlzbEiNsbBmeN1Q) (`1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso`) | Includes your new **Slide 08 (Openness and Standards)**, **Slide 11 (Our Hypothesis)**, expanded **Slide 07** full-stack context notes, and streamlined **Key Takeaways** titles. |
| **Openness and Standards Standalone Cloudstyle Deck** | [Open in Google Slides](https://docs.google.com/presentation/d/1HpW37FS4hYRJNx0LwjG3fPqZNGa9dZ3QBKlX-9D-FZY/edit#slide=id.v4_slide_openness_standards) (`1HpW37FS4hYRJNx0LwjG3fPqZNGa9dZ3QBKlX-9D-FZY`) | Built via [`build_openness_slide_deck.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/scripts/build_openness_slide_deck.py). |
| **Cloud Foundations Advisory Council 2026 – Uber Narrative** | [Open `CF Narrative` Tab](https://docs.google.com/document/d/1qcDL1nkY4ETiA4FxygEZvDH1KdO61qpZNGzrqrzRPRo/edit?resourcekey=0-zUjt1qkkL7kFx1dSKTs1dQ&tab=t.ndl71duqb65k) (`1qcDL1nkY4ETiA4FxygEZvDH1KdO61qpZNGzrqrzRPRo`) | Main agenda is in tab `t.0`; speaker instructions are in tab `t.diuf3hbh4x4n` (*Know before you go*). |
| **Friday CAB Session Leads Sync – Video Recording** | [Open in Google Drive](https://drive.google.com/file/d/1zMMVlHf7XXyKT6LgTI-VKUHxcrmLvFhc/view) (`1zMMVlHf7XXyKT6LgTI-VKUHxcrmLvFhc`) | Recorded October 2, 2026 ([Gemini Meeting Notes](https://docs.google.com/document/d/1z1X3OeBvO8X1zoxgRh6x9gmvsMz40JpWctaPIgLtvsA/edit)). |
| **North America CAB Master Working Deck** | [Open in Google Slides](https://docs.google.com/presentation/d/1cFMKyBPhNqbDHP4MecweYfAx21SSOqkKAB3BjEJmTlA/edit?resourcekey=0-c221WDehNhUjm_X93ybA5g) (`1cFMKyBPhNqbDHP4MecweYfAx21SSOqkKAB3BjEJmTlA`) | Slide lock deadline: **Thursday, October 8, 2026**. |
| **Cloud Foundations 2027 Strategy Plan** | [Open in Google Slides](https://docs.google.com/presentation/d/1oiVrEk7NzAqd893NjJc5Mfk882BLGvN5RbXHkPT8OvE/edit) (`1oiVrEk7NzAqd893NjJc5Mfk882BLGvN5RbXHkPT8OvE`) | Referenced in Section 8 of Vikas's Uber narrative. |

---

## 2. Options to evolve the v4 deck into v5

All options preserve [`1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso`](https://docs.google.com/presentation/d/1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso/edit) untouched as a protected baseline and clone it into a new **v5** presentation.

### Option 1: Expand to the 4-pillar Cloud Foundations lifecycle (`Build → Secure Deploy → Operate → Optimize`)
* **What changes**:
  * Add a dedicated **Stage 4 – Optimize (Cost, Tokenomics, and the Quality Flywheel)** section or integrate it into the lifecycle alongside *Build*, *Secure Deploy*, and *Operate*.
  * Add product and capability spotlights from Vikas's narrative:
    * **Model Router & Token Manager**: Dynamic prompt routing across Gemini, Gemma, Mistral, and third-party models with shared token budgets and task-level cost attribution.
    * **Financial Circuit Breakers & Online Trust Clustering**: Preventing bot-driven Economic Denial of Service (EDoS), cutting quota friction from 35% to 15% via Dynamic Shared Quotas, and dropping token abuse from 27% to 0.7%.
    * **Evaluation Services, Agent Simulation & AutoRaters**: Offline golden datasets, synthetic user simulation, trajectory evaluation, and continuous quality flywheels that feed directly back into Cloud Deploy canary release gates.
    * **App Optimize & Flexible Savings Plan**: Autonomous infrastructure right-sizing via AutoCloud.
* **Best for**: Making v5 the complete, end-to-end Cloud Foundations reference blueprint covering every pillar of the 2026 CAB and 2027 Strategy Plan.

### Option 2: Add the "Old Way vs. New Way with Cloud Foundations" executive framing
* **What changes**:
  * Translate Section 6 of Vikas's narrative into a high-impact Cloudstyle comparison slide (or 2-slide visual matrix) in Part 3 of the deck:
    1. **Innovation velocity**: *19-step greenfield setup & manual ticketing* vs. *7-step brownfield onboarding & open MCP/A2A integration across any coding harness or model*.
    2. **Deterministic delivery (Dev2Prod)**: *Manual CAB review bottlenecks & unverified AI code* vs. *Cloud Workstations anti-exfiltration, Assured OSS, SLSA L3 SBOMs, Skaffold canary verification sandboxes, and Binary Authorization admission gates*.
    3. **Security & scalability**: *Static service accounts & perimeter firewalls* vs. *SPIFFE Agent Identity, Agent Registry (scaling 5 to 500+ agents), Agent Gateway, Model Armor, and Security Command Center + Wiz*.
    4. **Autonomous operations & cost**: *84% manual ops toil, disconnected logs, and unmonitored token burn* vs. *AutoCloud Operator Agent behind HITL gates, App Hub + OpenTelemetry trajectory tracing, AutoRaters, and Model Router*.
* **Best for**: Giving executives a single-slide anchor that contrasts legacy human-gated cloud operations with the new Cloud Foundations operating model.

### Option 3: Weave 2026/2027 telemetry proof points and 2027 roadmap pillars into v5
* **What changes**:
  * Enrich existing v4 slides and speaker notes with the verified proof points from Vikas's narrative:
    * **Market & developer velocity**: *43.2M GitHub PRs merged monthly (+23% YoY)*; *40%–50% industry AI code generation*; *75% of new code at Google AI-generated*; *95% isolated greenfield pilot failure rate (MIT)*; *40%+ agentic project cancellation risk by 2027 (Gartner)*.
    * **Cloud Foundations adoption scale**: *5.5M+ active developers across Cloud Run and Firebase*; *560K+ active agent projects (+49% MoM on Cloud Run)*; *767M Gemini API calls YTD on Firebase*; *30M Google-hosted projects running with zero console toil*.
    * **Security & governance scale**: *88,000+ organizations on Security Command Center*; *Model Armor up 3x YTD inspecting 400B tokens daily*; *regional policy isolation expanding across 280+ services*.
    * **Autonomous operations & Customer Zero**: *84% developer week spent on maintenance toil (Chainguard)*; *89% automated resolution rate and 50%–90% faster RCA at Waze and Palo Alto Networks*; *12K+ internal Google SRE/support DAUs, >14% ticket reduction, >90% faster SOC threat mitigation, and 3M+ physical machines patched continuously*; *90% non-defect ticket redirection target by June 2027*.
  * Update **Slide 54 (Enterprise Adoption Roadmap)** or add a **2027 Strategic Roadmap** slide highlighting the 4 pillars from Section 8 (*Model-agnostic Agent Platform everywhere*, *Zero-SPOF regional resilience & automated compliance*, *Autonomous Cloud Operator & AI-native Console*, and *Web-platform simplicity on hyperscale infrastructure*).
  * Align **Slide 38** header from *Secure Deploy Key Takeaways: Progressive Delivery & Trust* to **Key Takeaways: Progressive Delivery & Trust** to match your edits on Slides 28 and 48.
* **Best for**: Strengthening every section of the 57-slide deck with hard data and 2027 strategic alignment without bloated slide counts.

### Option 4: Extract a condensed CAB Opening / Session deck for the October 8 deadline
* **What changes**:
  * Alongside the comprehensive v5 reference deck, generate a focused **8–12 slide CAB deck** tailored to the [North America CAB Working Deck](https://docs.google.com/presentation/d/1cFMKyBPhNqbDHP4MecweYfAx21SSOqkKAB3BjEJmTlA/edit?resourcekey=0-c221WDehNhUjm_X93ybA5g) format (**30% presentation / 70% interactive discussion**):
    * **Sub-option 4A – CAB Opening Keynote Deck** (for Michael Bachman, Ines Envid, and Vikas Anand): Visualizes Vikas's 9-section Uber narrative into a crisp 10-slide opening deck that sets the pace for the two-day council.
    * **Sub-option 4B – Agentic SDLC Session Deck** (Day 2, 3:15–4:00 PM PT): Condenses our *Hypothesis*, *Autonomy Persona Gap*, and *Build / Secure Deploy / Operate* CUJs into the standard CAB session template (*What did we release? → Why does it matter? → What do we want to build? → Our hypothesis → 5 Key questions*), ready for embedded backup demo videos.
* **Best for**: Meeting the **October 8, 2026** hard stop for the North America CAB in Sunnyvale (Oct 14–15).

---

## 3. Recommended feedback to add to Vikas's `CF Narrative` document

1. **Add the DORA "Trust Split" to Section 3 (*The state of the market*)**: Pair the GitHub PR velocity stat (43.2M PRs/month) with the DORA finding from your Slide 11 – **76%–90% of engineers use AI daily, yet only 24% report high trust in AI-generated output** (the DORA Trust Paradox).
2. **Add "Deterministic Delivery & Release Verification (Dev2Prod)" to Section 6 (*Old way vs. New way*)**: Bridge the gap between coding harnesses and production hosting by contrasting manual CAB reviews with decoupled **Cloud Deploy** pipelines, **Skaffold** canary verification sandboxes, **SLSA Level 3** provenance, and **Binary Authorization** admission gates.
3. **Include Cloud Workstations, Assured OSS, and SBOM provenance in the Section 1 (*Build*) outcome**: Highlight zero-exfiltration developer workspaces and signed supply-chain attestations alongside OneMCP, ADC, and Dev2Prod.
4. **Explicitly name App Hub in Section 2 (*Operate*) and rename Section 3 to "Secure and Scale"**: Anchor the dynamic Application Topology graph in **App Hub**, adopt Anoosh's **"Secure and Scale"** title endorsed by Vikas on the Friday call, and fix the bullet typo on line 128 (`*What you* use), Agent Identity,Auth Manager...`).
5. **Connect Section 4 (*Optimize*) evaluation metrics back to automated release gating**: Show how **Evaluation Services**, **Agent Simulation**, and **AutoRaters** act as continuous verification gates in **Cloud Deploy** so accuracy regressions or runaway token loops trigger automatic rollbacks.
