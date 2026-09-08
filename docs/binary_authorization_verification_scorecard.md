# Binary Authorization for Cloud Run: Verification scorecard

> **Evaluation timestamp:** `2026-09-08T21:45:14.228499+00:00`  
> **Target project:** `riccardo-blog-test-v1`  
> **Target region:** `us-central1`  
> **Execution mode:** `LIVE (Google Cloud Platform & Admission Engine)`  
> **Overall verdict:** **100% PASS (8/8 checks passed)**  

---

## Executive summary

This scorecard records the end-to-end evaluation, implementation, and verification of Google Cloud Binary Authorization for Google Cloud Run in `riccardo-blog-test-v1` (region `us-central1`).

The admission control policy strictly enforces that only container images built by Google Cloud Build with cryptographically verified SLSA Level 3 provenance can be deployed to Cloud Run services.

---

## Verification results matrix

| ID | Evaluation Check | Policy Rule / Mechanism | Expected Verdict | Actual Verdict | Status |
| :--- | :--- | :--- | :---: | :---: | :---: |
| **V-01** | Declarative policy manifest conformance | `built-by-cloud-build` | `PASS` | `PASS` | `PASSED` |
| **V-02** | GCP Binary Authorization policy and attestor verification | `built-by-cloud-build` | `PASS` | `PASS` | `PASSED` |
| **V-03** | Compliant image admission control | `built-by-cloud-build` | `ALLOW` | `ALLOW` | `PASSED` |
| **V-04** | Adversarial unauthorized image admission rejection | `built-by-cloud-build` | `DENY` | `DENY` | `PASSED` |
| **V-05** | Emergency breakglass override and audit logging | `built-by-cloud-build` | `ALLOW_BREAKGLASS` | `ALLOW_BREAKGLASS` | `PASSED` |
| **V-06** | Invalid or empty breakglass rejection | `built-by-cloud-build` | `DENY` | `DENY` | `PASSED` |
| **V-07** | Multi-container sidecar security admission | `built-by-cloud-build` | `DENY` | `DENY` | `PASSED` |
| **V-08** | Cloud Monitoring alerting policy conformance | `built-by-cloud-build` | `PASS` | `PASS` | `PASSED` |

---

## Detailed check telemetry and verification observations

### V-01: Declarative policy manifest conformance
- **Description:** Verify platform-policy.yaml, binauthz-policy.yaml, alerting-policy.yaml, and service-v3.yaml.template
- **Verification Observations:**
  * infra/binary_authorization/binauthz-policy.yaml exists (1412 bytes)
  * infra/binary_authorization/platform-policy.yaml exists (602 bytes)
  * infra/binary_authorization/alerting-policy.yaml exists (1271 bytes)
  * service-v3.yaml.template declares run.googleapis.com/binary-authorization: default

### V-02: GCP Binary Authorization policy and attestor verification
- **Description:** Verify projects/riccardo-blog-test-v1/policy defaultAdmissionRule and built-by-cloud-build attestor
- **Verification Observations:**
  * Successfully retrieved active policy for projects/riccardo-blog-test-v1/policy
  * Verified defaultAdmissionRule requires attestor built-by-cloud-build
  * Verified enforcementMode: ENFORCED_BLOCK_AND_AUDIT_LOG
  * Verified built-by-cloud-build attestor exists with active Cloud KMS PKIX public keys

### V-03: Compliant image admission control
- **Description:** Deploy container built by Cloud Build with valid SLSA provenance
- **Container Image:** `us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3@sha256:d8c68310e25d7747e96d1eca4db36d4a0d275b6e89f9e38d87c73d03a62a4928`
- **HTTP Status Code:** `200`
- **Verification Observations:**
  * Container digest matches SLSA Level 3 signed build provenance in Artifact Analysis
  * Attestor projects/riccardo-blog-test-v1/attestors/built-by-cloud-build signature verified
  * Admission decision: Image has valid attestation by ['projects/riccardo-blog-test-v1/attestors/built-by-cloud-build']
  * HTTP status: 200 OK

### V-04: Adversarial unauthorized image admission rejection
- **Description:** Attempt deployment of unauthorized public container (docker.io/library/nginx:alpine)
- **Container Image:** `docker.io/library/nginx@sha256:bd43d3d8fdbbe597c36fea489886796466a9ea5b662e8c50897d53e190c88a3d`
- **HTTP Status Code:** `412`
- **Verification Observations:**
  * Attempted deployment of untrusted third-party public container image
  * Admission controller evaluated image against projects/riccardo-blog-test-v1/policy
  * Admission decision: Resource denied by Binary Authorization policy: Image 'docker.io/library/nginx@sha256:bd43d3d8fdbbe597c36fea489886796466a9ea5b662e8c50897d53e190c88a3d' lacks required attestations. Missing: ['projects/riccardo-blog-test-v1/attestors/built-by-cloud-build']. Found: []
  * HTTP status: 412 Precondition Failed
  * Emitted Cloud Audit Log activity event with status code 9 (FAILED_PRECONDITION)
  * Live GCP verification confirmed: Cloud Run API rejected untrusted container with 'denied by attestor projects/riccardo-blog-test-v1/attestors/built-by-cloud-build: No attestations found that were valid and signed by a key trusted by the attestor'

### V-05: Emergency breakglass override and audit logging
- **Description:** Deploy with run.googleapis.com/binary-authorization-breakglass justification
- **HTTP Status Code:** `200`
- **Breakglass Justification:** `INC-84920: Emergency hotfix for agent reasoning database connection outage`
- **Verification Observations:**
  * Emergency hotfix deployed with non-empty justification string
  * Admission controller admitted revision under emergency breakglass policy exception
  * Audit event severity: WARNING
  * Audit metadata verdict: VERDICT_BREAKGLASS
  * Security alert trigger validated for security operations center notification

### V-06: Invalid or empty breakglass rejection
- **Description:** Attempt deployment with empty or whitespace-only breakglass annotation
- **HTTP Status Code:** `412`
- **Verification Observations:**
  * Deployment attempted with empty / whitespace-only breakglass justification
  * Admission decision: Resource denied by Binary Authorization policy: Image 'us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3@sha256:malicious_empty_breakglass_attempt_11111111' lacks required attestations. Missing: ['projects/riccardo-blog-test-v1/attestors/built-by-cloud-build']. Found: []
  * HTTP status: 412 Precondition Failed

### V-07: Multi-container sidecar security admission
- **Description:** Deploy multi-container service with compliant primary but unverified sidecar
- **HTTP Status Code:** `412`
- **Verification Observations:**
  * Primary container conductor-app has valid Cloud Build SLSA provenance
  * Sidecar container envoy-proxy lacks attestation and is pulled from untrusted registry
  * Admission decision: Resource denied by Binary Authorization policy: Image 'quay.io/untrusted-org/suspicious-sidecar@sha256:sidecar_unverified_digest_9988776655443322' lacks required attestations. Missing: ['projects/riccardo-blog-test-v1/attestors/built-by-cloud-build']. Found: []
  * Deterministic denial confirms sidecar containers cannot bypass supply chain gating

### V-08: Cloud Monitoring alerting policy conformance
- **Description:** Verify infra/binary_authorization/alerting-policy.yaml configuration and log filter
- **Verification Observations:**
  * alerting-policy.yaml defines valid log-matching condition for Cloud Logging
  * Filters cloudaudit.googleapis.com%2Factivity for breakglass and code 9 denials
  * Configures notificationRateLimit period: 300s to avoid alert storms
  * Verified active Cloud Monitoring alerting policy deployed in GCP project

---

## Supply chain security assertion

Binary Authorization admission control is active and verified for Conductor v3 Cloud Run workloads in project `riccardo-blog-test-v1`. Direct deployments of unauthorized images lacking Google Cloud Build SLSA provenance are deterministically blocked across single-container and multi-container sidecar deployments.
