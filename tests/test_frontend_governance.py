"""
Test suite for Frontend Binary Authorization and AppHub Governance.
Verifies that frontend Cloud Run manifests enforce Binary Authorization,
declare AppHub web-frontend functional types, and Cloud Deploy targets
utilize private worker pools.
"""

import os
import yaml
import pytest
from pathlib import Path

from tests.test_binary_authorization_provenance import (
    BinaryAuthorizationAdmissionController,
    DeploymentRequest,
    EvaluationVerdict,
    load_yaml_file,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_MANIFESTS = [
    'infra/cloudrun/service-frontend-dev.yaml',
    'infra/cloudrun/service-frontend-staging.yaml',
    'infra/cloudrun/service-frontend-prod.yaml',
]
FRONTEND_DEPLOY_MANIFEST = 'clouddeploy-frontend.yaml'


class TestFrontendBinaryAuthorizationAndAppHub:
    """Verifies that frontend manifests enforce Binary Authorization and AppHub standards."""

    @pytest.mark.parametrize('rel_path', FRONTEND_MANIFESTS)
    def test_frontend_manifest_binary_authorization(self, rel_path):
        full_path = REPO_ROOT / rel_path
        assert full_path.exists(), f'Manifest {rel_path} does not exist'

        with open(full_path, 'r') as f:
            manifest = yaml.safe_load(f)

        metadata = manifest.get('metadata', {})
        annotations = metadata.get('annotations', {})

        assert annotations.get('run.googleapis.com/binary-authorization') == 'default', (
            f'{rel_path} missing run.googleapis.com/binary-authorization: default'
        )
        assert annotations.get('apphub.cloud.google.com/functional-type') in {'agent', 'mcp-server'}, (
            f"{rel_path} invalid apphub.cloud.google.com/functional-type: "
            f"{annotations.get('apphub.cloud.google.com/functional-type')!r} (Cloud Run requires 'agent' or 'mcp-server')"
        )
        display_name = str(annotations.get('apphub.cloud.google.com/display-name', ''))
        assert 'Frontend' in display_name, (
            f'{rel_path} missing valid AppHub display name containing Frontend'
        )

    def test_frontend_clouddeploy_worker_pools(self):
        full_path = REPO_ROOT / FRONTEND_DEPLOY_MANIFEST
        assert full_path.exists(), f'{FRONTEND_DEPLOY_MANIFEST} does not exist'

        with open(full_path, 'r') as f:
            docs = list(yaml.safe_load_all(f))

        targets = [doc for doc in docs if doc and doc.get('kind') == 'Target']
        assert len(targets) >= 3, 'Expected at least 3 targets (dev, staging, prod)'

        expected_pool = 'projects/riccardo-blog-test-v1/locations/us-central1/workerPools/cloudbuild-workerpool'
        for t in targets:
            name = t.get('metadata', {}).get('name')
            exec_configs = t.get('executionConfigs', [])
            assert len(exec_configs) > 0, f'Target {name} has no executionConfigs'
            config = exec_configs[0]
            assert config.get('workerPool') == expected_pool, (
                f'Target {name} does not specify private workerPool {expected_pool}'
            )
            assert config.get('executionTimeout') == '600s', (
                f'Target {name} does not specify executionTimeout 600s'
            )

    def test_unattested_frontend_image_blocked_by_admission(self):
        """Asserts that an unvetted public nginx frontend image is denied admission."""
        policy_path = REPO_ROOT / 'infra' / 'binary_authorization' / 'binauthz-policy.yaml'
        policy_config = load_yaml_file(policy_path)[0]

        controller = BinaryAuthorizationAdmissionController(
            policy_dict=policy_config,
            attestation_store={},
        )

        fake_unattested_digest = 'sha256:1111111111111111111111111111111111111111111111111111111111111111'
        request = DeploymentRequest(
            service_name='conductor-v3-frontend-prod',
            image_url='docker.io/library/nginx:1.27-alpine',
            image_digest=fake_unattested_digest,
            annotations={'run.googleapis.com/binary-authorization': 'default'},
        )

        decision = controller.evaluate(request)
        assert decision.allowed is False
        assert decision.verdict == EvaluationVerdict.DENY
        assert decision.status_code == 412
        assert 'No valid attestations' in decision.explanation or 'denied' in decision.explanation.lower()
