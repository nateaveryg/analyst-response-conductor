# Architectural decision record: Cloud Workstations sovereign Git delivery and Developer Connect pattern

> **ADR ID:** ADR-20260908-11  
> **Status:** Accepted  
> **Date:** 2026-09-08  
> **Deciders:** Solutions Architect, Platform Engineering Lead, and Enterprise Security Architecture Team  
> **Scope:** Cloud Workstations, Google Cloud Developer Connect, Cloud Build CI/CD, and Sovereign Network Perimeters  
> **Related:** [ADR-20260829-01](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260829-01-hybrid-go-python-architecture.md), [ADR-20260903-09](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260903-09-binary-authorization-cloud-run-provenance.md), [ADR-20260908-10](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260908-10-cloud-run-functional-type-agent-and-identity.md)

---

## 1. Context and problem statement

Cloud Workstations provides managed, remote development environments for 40,000+ enterprise developers across sovereign telecom workloads (3GPP).

In standard developer environments, engineers push code directly to remote Git repositories using Personal Access Tokens (PATs) or individual SSH keys. This conventional model introduces three critical security vulnerabilities:

1. **Personal credential sprawl and exfiltration risk**:
   * Developers store static access tokens and private SSH keys on ephemeral workstation disks.
   * Compromised workstations or insider threats can exfiltrate tokens, granting unauthorized access to enterprise source code.
   * Enterprise security teams lack unified revocation mechanisms for distributed personal tokens.

2. **Sovereign network perimeter violations**:
   * Cloud Workstation configurations enforce `--disable-public-ip-addresses` to maintain a strict private VPC perimeter.
   * Allowing unrestricted outbound internet egress to public repositories bypasses sovereign data residency controls.
   * Unmonitored outbound TCP traffic creates potential data loss prevention (DLP) blind spots.

3. **Demonstration and operational friction**:
   * In interactive executive briefings (such as the Nokia EBC), prompting presenters for personal GitHub credentials disrupts presentation flow.
   * Unauthenticated `git push` commands fail with credential read errors, obscuring core architectural capabilities.

We must define the enterprise delivery standard for code authored inside private Cloud Workstations.

---

## 2. Decision: Approach A (Local staging with managed pipeline delivery)

We adopt **Approach A: Local Inception and Managed Pipeline Delivery** as our architectural standard:

```mermaid
flowchart LR
    subgraph Workstation["Cloud Workstation (Private VPC)"]
        IDE["Browser IDE (Code OSS)"]
        GitLocal["Local Git Inception (Commit & Diff)"]
        PGA["Private Google Access"]
    end

    subgraph GCP["Google Cloud Managed Platform"]
        DevConn["Developer Connect / Cloud Build Trigger"]
        SLSA["SLSA Level 3 Signer & Syft SBOM"]
        Deploy["Google Cloud Deploy"]
    end

    subgraph Remote["Enterprise Source Management"]
        GitHub["GitHub Enterprise / Sovereign Mirror"]
    end

    IDE --> GitLocal
    GitLocal -. "No Personal Credentials" .-> Remote
    PGA --> DevConn
    DevConn --> GitHub
    DevConn --> SLSA
    SLSA --> Deploy
```

### Core architectural principles

1. **Local workstation ergonomics with zero credential storage**:
   * Developers perform all code editing, static analysis, unit testing, and commits (`git status`, `git commit`) inside the Cloud Workstation browser IDE.
   * Cloud Workstations deliberately omit personal GitHub credentials, PATs, and individual private keys.
   * The persistent disk holds code in development, protected by Customer-Managed Encryption Keys (CMEK).

2. **Centralized delivery via Google Cloud Developer Connect**:
   * Remote code synchronization routes through Google Cloud **Developer Connect**.
   * Developer Connect uses enterprise-managed service account connections and OAuth installations to bridge VPC workloads to Git.
   * No developer manages individual write tokens.

3. **Sovereign perimeter and selective egress controls**:
   * Cloud Workstations subnets retain Private Google Access for all Google Cloud APIs (`cloudbuild.googleapis.com`, `artifactregistry.googleapis.com`).
   * When public Git reachability is required, network traffic routes through Cloud NAT restricted by VPC egress firewall rules matching official GitHub CIDRs (`api.github.com/meta`) or Cloud NGFW FQDN policies.
   * Unrestricted outbound public traffic remains blocked.

4. **Executive demonstration pattern (Nokia EBC)**:
   * During the demonstration, the presenter showcases code editing and staging inside the browser IDE.
   * The presenter highlights the deliberate absence of direct public push as an intentional architectural feature:
     > *"Direct code pushing with personal credentials to public repositories is disabled by policy. Intellectual property is protected, and delivery routes exclusively through our managed enterprise Developer Connect pipeline."*
   * The deployment pipeline is triggered through authenticated enterprise automation rather than ad-hoc desktop pushes.

---

## 3. Before and after comparison

| Operational Dimension | Before (Direct Developer Push) | After (Approach A: Managed Delivery) |
| :--- | :--- | :--- |
| **Credential Management** | Developers store personal PATs and SSH keys in `/home/user/.gitconfig`. | Zero personal credentials stored on workstation disks. |
| **Delivery Mechanism** | Ad-hoc `git push` from developer terminals. | Centralized delivery via Developer Connect and Cloud Build triggers. |
| **Network Perimeter** | Requires broad outbound internet egress to public hosts. | Sovereign private VPC with Private Google Access and selective NAT. |
| **DLP Governance** | High risk of code exfiltration to external accounts. | Air-gapped boundary; intellectual property remains in Google Cloud. |
| **Demo Reliability** | Fragile credential prompts during live executive presentations. | Deterministic, zero-prompt demonstration flow. |

---

## 4. Consequences

### Positive
* **Zero credential leakage**: Developers never handle long-lived personal repository tokens.
* **Audit compliance**: Every code delivery event links directly to IAM identities and Cloud Audit Logs.
* **Hermetic security**: Eliminates unauthorized code egress to external personal repositories.
* **Seamless executive demonstrations**: Eliminates terminal authentication prompts during customer briefings.

### Negative and neutral
* **Workflow adaptation**: Developers accustomed to direct `git push` must use Developer Connect or branch PR workflows managed through enterprise portals.
* **Infrastructure dependency**: Requires Cloud NAT or Developer Connect gateways when interacting with external Git remotes.

---

## 5. Implementation references

* Provisioning script: [`infra/workstations/provision_demo_workstation.sh`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/workstations/provision_demo_workstation.sh)
* Teardown script: [`infra/workstations/teardown_demo_workstation.sh`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/workstations/teardown_demo_workstation.sh)
* Workstation configuration: [`infra/workstations/workstation-config.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/workstations/workstation-config.yaml)
* Executive runbook: [`docs/nokia_ebc_demo_runbook.md`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/nokia_ebc_demo_runbook.md)
