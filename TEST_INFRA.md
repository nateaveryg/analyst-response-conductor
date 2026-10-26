# E2E Test Infra: Autonomous Presentation Autopilot (Conductor v3)

## Test Philosophy
- Opaque-box, requirement-driven verification derived directly from `ORIGINAL_REQUEST.md`.
- Zero dependency on implementation shortcuts. Genuine execution against live GCP endpoints and local mock oracles.
- Methodology: Category-Partition + Boundary Value Analysis (BVA) + Pairwise Combinatorial Testing + Workload Testing.

## Feature Inventory
| # | Feature | Source | Tier 1 | Tier 2 | Tier 3 | Tier 4 |
|---|---------|--------|:------:|:------:|:------:|:------:|
| 1 | Workstation Baseline Cleanliness & Sanitization | ORIGINAL_REQUEST R1 | 5 | 5 | ✓ | ✓ |
| 2 | Stage 1 Git Commit Synchronization & Dwell Time | ORIGINAL_REQUEST R1 | 5 | 5 | ✓ | ✓ |
| 3 | Source Tarball Optimization & `.gcloudignore` | ORIGINAL_REQUEST R2 | 5 | 5 | ✓ | ✓ |
| 4 | Live Cloud Build Async Submission & ID Tracking | ORIGINAL_REQUEST R2 | 5 | 5 | ✓ | ✓ |
| 5 | Elimination of Silent Stale Build Fallback | ORIGINAL_REQUEST R2 | 5 | 5 | ✓ | ✓ |
| 6 | Untrusted Image Artifact Registry Pre-population | ORIGINAL_REQUEST R3 | 5 | 5 | ✓ | ✓ |
| 7 | Stage 1 Cloud Workstations Binary Authorization Denial | ORIGINAL_REQUEST R4 | 5 | 5 | ✓ | ✓ |
| 8 | Stage 3 Bastion Operations View Binary Authorization Denial | ORIGINAL_REQUEST R4 | 5 | 5 | ✓ | ✓ |
| 9 | Breakglass Audit Alerting & Runbook Synchronization | ORIGINAL_REQUEST R4 | 5 | 5 | ✓ | ✓ |
| 10 | Offline `--dry-run` Gating & Fast Pacing Integrity | Acceptance Criteria | 5 | 5 | ✓ | ✓ |

## Test Architecture
- Test Runner: `pytest` executed against `tests/`
- Test Files:
  - `tests/test_demo_autopilot.py`: Autopilot unit and contract tests (R1, R2, R3, R4, dry-run, pacing, timeouts, parsing, errors).
  - `tests/test_demo_enablement.py`: Conformance tests for `prepare_customer_demo.sh`, `nokia_ebc_demo_runbook.md`, style rules.
  - `tests/test_demo_autopilot_e2e.py`: Rehearsal integration tests.
- Pass/Fail Semantics: 100% pass rate across all tests with zero warnings or regressions.

## Real-World Application Scenarios (Tier 4)
| # | Scenario | Features Exercised | Complexity |
|---|----------|--------------------|------------|
| 1 | Full offline rehearsal (`python3 scripts/demo_autopilot.py --dry-run`) across all 5 stages | F1, F2, F4, F7, F8, F9, F10 | High |
| 2 | Stage 1 inception flow with clean baseline and real git commit | F1, F2, F7 | Medium |
| 3 | Live Cloud Build asynchronous submission error handling and fail-fast | F3, F4, F5 | Medium |
| 4 | Binary Authorization admission denial prober verification with breakglass audit | F6, F7, F8, F9 | Medium |
| 5 | Workstation provisioning dry-run with unseeded baseline assertions | F1, F9 | Medium |

## Coverage Thresholds
- Tier 1: ≥5 per feature (50 test assertions)
- Tier 2: ≥5 boundary and corner cases (timeouts, empty stdout, JSON error, existing seed, stale fallbacks)
- Tier 3: Pairwise feature combinations (e.g., dry-run with stage filters, pacing with dwell)
- Tier 4: ≥5 realistic application scenarios
