# Binary Authorization for Conductor v3 Cloud Run services

This directory defines declarative Binary Authorization policies enforcing container build provenance for Conductor v3 Cloud Run workloads in project `riccardo-blog-test-v1` (region `us-central1`).

---

## Architecture overview

Binary Authorization enforces software supply chain security at deployment admission time:

1. **Google Cloud Build SLSA provenance**:
   - Builds declare `options.requestedVerifyOption: 'VERIFIED'` in `cloudbuild-v3.yaml`.
   - Cloud Build automatically signs container digests with regional Cloud KMS keys.
   - Attestation occurrences are published to Artifact Analysis under note `projects/riccardo-blog-test-v1/notes/built-by-cloud-build`.

2. **Cloud Run admission control**:
   - Cloud Run services configure annotation `run.googleapis.com/binary-authorization: default` in `infra/cloudrun/service-v3.yaml.template`.
   - The Cloud Run control plane queries Binary Authorization before revision creation.
   - Admission checks that container image digests have a valid cryptographic attestation by `projects/riccardo-blog-test-v1/attestors/built-by-cloud-build`.
   - Unverified images, local builds, tampered digests, and external registries are blocked with HTTP 412 Precondition Failed.

3. **Multi-container Cloud Run sidecars**:
   - Cloud Run second-generation execution environments support multi-container sidecars (e.g., Model Armor proxies or telemetry collectors).
   - Binary Authorization evaluates every container image declared in `spec.template.spec.containers`.
   - If any container in the pod specification lacks valid provenance, the entire deployment revision is blocked.

---

## Policy manifests

| File | Policy type | Target resource | Description |
| :--- | :--- | :--- | :--- |
| `binauthz-policy.yaml` | Project policy | `projects/riccardo-blog-test-v1/policy` | Sets `defaultAdmissionRule` to `REQUIRE_ATTESTATION` with `built-by-cloud-build`. |
| `platform-policy.yaml` | Platform policy | `projects/riccardo-blog-test-v1/platforms/cloudRun/policies/conductor-built-by-cloud-build` | Cloud Run declarative platform policy schema for serverless admission. |
| `alerting-policy.yaml` | Alerting policy | `projects/riccardo-blog-test-v1/alertPolicies/*` | Cloud Monitoring log-match alerting policy for breakglass and denial events. |

---

## Applying policies

### Import project policy
To update the project-singleton policy governing default Cloud Run admission:

```bash
gcloud container binauthz policy import infra/binary_authorization/binauthz-policy.yaml \
  --project=riccardo-blog-test-v1
```

### Export current policy
To inspect the active project policy:

```bash
gcloud container binauthz policy export --project=riccardo-blog-test-v1
```

### Deploy Cloud Monitoring alerting policy
To create or update the log-matching security alerting policy:

```bash
gcloud monitoring policies create \
  --policy-from-file=infra/binary_authorization/alerting-policy.yaml \
  --project=riccardo-blog-test-v1
```

---

## Cloud Run service integration

Enable Binary Authorization on Cloud Run services by specifying the annotation under `metadata.annotations`:

```yaml
metadata:
  annotations:
    run.googleapis.com/ingress: all
    run.googleapis.com/launch-stage: GA
    run.googleapis.com/binary-authorization: default
```

---

## Emergency breakglass procedures

In operational emergencies (such as a build infrastructure outage requiring an immediate critical hotfix):

```bash
gcloud run deploy conductor-v3-prod \
  --image="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3:emergency-fix" \
  --region="us-central1" \
  --breakglass="INC-84920: Emergency hotfix for agent reasoning database connection outage"
```

Or annotate the service YAML:
```yaml
metadata:
  annotations:
    run.googleapis.com/binary-authorization: default
    run.googleapis.com/binary-authorization-breakglass: "INC-84920: Emergency hotfix for agent outage"
```

Every breakglass deployment emits a high-priority audit log to `cloudaudit.googleapis.com/activity` and triggers the Cloud Monitoring alerting policy to notify security operations immediately.
