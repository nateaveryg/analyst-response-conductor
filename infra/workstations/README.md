# Cloud Workstations & Antigravity Developer Inception

## Overview

This directory provides the declarative enterprise workstation configurations for Conductor v3.
It establishes the secure developer starting point for engineering teams at massive enterprise scale.

## Key Capabilities

* **Sovereign Telecom Compliance**: Built for 3GPP standards, strict VPC Service Controls perimeter, and CMEK disk encryption.
* **Antigravity Acceleration**: Pre-configured indexing engine handling massive multi-gigabyte C/C++ and Go code repositories.
* **Hermetic Network Isolation**: `disablePublicIpAddresses: true` guarantees zero direct egress to public networks; all traffic flows through managed Private Service Connect gateways.
* **Seamless Pipeline Handoff**: Local Git commits push through Developer Connect directly into 2nd-generation Cloud Build pipelines (`conductor-v3-ci-trigger`).

## Resources

* `workstation-cluster.yaml`: Private GKE-backed workstation cluster specification.
* `workstation-config.yaml`: Hardware sizing (`e2-standard-16`), persistent SSD storage, and containerized runtime definitions.
* `provision_demo_workstation.sh`: Automation script to provision a live workstation instance for executive demos (Option A).
* `teardown_demo_workstation.sh`: Script to cleanly tear down demo workstation resources after presentations to eliminate idle compute billing.

## Live Demo Workflow (Option A)

To launch a live browser-based IDE before a customer meeting:
```bash
# 1. Spin up workstation instance (~15-20 min for cluster, ~2 min if cluster exists)
./infra/workstations/provision_demo_workstation.sh

# 2. Open IDE URL returned by the script in Chrome

# 3. After the presentation, clean up all resources:
./infra/workstations/teardown_demo_workstation.sh
```
