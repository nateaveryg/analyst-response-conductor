"""Unit tests for P2 Cloud Build 2nd-gen triggers, substitution alignment, and path filters."""

import fnmatch
from pathlib import Path
import re
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
TRIGGERS_DIR = REPO_ROOT / "infra" / "triggers"

EXPECTED_REPO_LINK = (
    "projects/riccardo-blog-test-v1/locations/us-east4/connections/github-testing-02/"
    "gitRepositoryLinks/nateaveryg-analyst-response-conductor"
)


def _load_yaml_docs(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as fh:
        return [doc for doc in yaml.safe_load_all(fh) if doc is not None]


def _normalize_git_path(path: str) -> str:
    if not isinstance(path, str):
        return ""
    norm = path.strip()
    while norm.startswith("./") or norm.startswith("/"):
        if norm.startswith("./"):
            norm = norm[2:]
        elif norm.startswith("/"):
            norm = norm[1:]
    return norm


def _matches_glob(path: str, glob_pattern: str) -> bool:
    norm_path = _normalize_git_path(path)
    if not norm_path:
        return False
    if glob_pattern.endswith("/**"):
        prefix = glob_pattern[:-3]
        return norm_path.startswith(prefix + "/")
    return fnmatch.fnmatch(norm_path, glob_pattern)


def _matches_trigger(trigger: dict, path: str) -> bool:
    return any(_matches_glob(path, g) for g in trigger.get("includedFiles", []))


def test_all_three_declarative_trigger_manifests_exist_and_bind_developer_connect():
    """Verifies backend, frontend, and Agent Engine triggers share the us-east4 Developer Connect link."""
    expected = {
        "conductor-v3-ci-trigger.yaml": {
            "name": "conductor-v3-ci-trigger",
            "filename": "cloudbuild-v3.yaml",
        },
        "conductor-v3-frontend-ci-trigger.yaml": {
            "name": "conductor-v3-frontend-ci-trigger",
            "filename": "cloudbuild-frontend.yaml",
        },
        "conductor-agent-engine-ci-trigger.yaml": {
            "name": "conductor-agent-engine-ci-trigger",
            "filename": "cloudbuild-agent-engine.yaml",
        },
    }

    for filename, spec in expected.items():
        trigger_path = TRIGGERS_DIR / filename
        assert trigger_path.exists(), f"Missing trigger manifest: {trigger_path}"

        docs = _load_yaml_docs(trigger_path)
        assert len(docs) == 1, f"{filename} must contain exactly one YAML document"
        trigger = docs[0]

        assert trigger.get("name") == spec["name"]
        assert trigger.get("filename") == spec["filename"]
        assert (REPO_ROOT / spec["filename"]).exists(), (
            f"Build config {spec['filename']} referenced by {filename} must exist"
        )
        assert isinstance(trigger.get("description"), str) and trigger["description"].strip()

        dc = trigger.get("developerConnectEventConfig")
        assert isinstance(dc, dict), f"{filename} must declare developerConnectEventConfig"
        assert dc.get("gitRepositoryLink") == EXPECTED_REPO_LINK
        assert dc.get("push", {}).get("branch") == r"^main$"


def test_agent_engine_trigger_manifest_schema_and_substitutions():
    """Validates conductor-agent-engine-ci-trigger.yaml schema and 1:1 cloudbuild/clouddeploy alignment."""
    trigger = _load_yaml_docs(TRIGGERS_DIR / "conductor-agent-engine-ci-trigger.yaml")[0]

    expected_included = [
        "app/agent_engine_go/**",
        "infra/agent_engine/**",
        "infra/gateway/**",
        "cloudbuild-agent-engine.yaml",
        "clouddeploy-agent-engine.yaml",
    ]
    assert set(trigger.get("includedFiles", [])) == set(expected_included)

    expected_subs = {
        "_REGION": "us-central1",
        "_REPO_NAME": "conductor-repo",
        "_DELIVERY_PIPELINE_NAME": "conductor-agent-engine-pipeline",
    }
    trigger_subs = trigger.get("substitutions", {})
    assert trigger_subs == expected_subs

    cb = _load_yaml_docs(REPO_ROOT / "cloudbuild-agent-engine.yaml")[0]
    cb_subs = cb.get("substitutions", {})
    for key, value in trigger_subs.items():
        assert key in cb_subs, f"Substitution {key} missing from cloudbuild-agent-engine.yaml"
        assert cb_subs[key] == value, (
            f"Substitution {key} value '{value}' drifts from cloudbuild-agent-engine.yaml '{cb_subs[key]}'"
        )

    cd_docs = _load_yaml_docs(REPO_ROOT / "clouddeploy-agent-engine.yaml")
    pipeline_doc = next(d for d in cd_docs if d.get("kind") == "DeliveryPipeline")
    assert trigger_subs["_DELIVERY_PIPELINE_NAME"] == pipeline_doc["metadata"]["name"]


def test_frontend_trigger_manifest_schema_and_substitutions():
    """Validates conductor-v3-frontend-ci-trigger.yaml schema and 1:1 cloudbuild/clouddeploy alignment."""
    trigger = _load_yaml_docs(TRIGGERS_DIR / "conductor-v3-frontend-ci-trigger.yaml")[0]

    expected_included = [
        "frontend/**",
        "infra/frontend/**",
        "infra/cloudrun/service-frontend-*.yaml",
        "Dockerfile.frontend",
        "cloudbuild-frontend.yaml",
        "clouddeploy-frontend.yaml",
        "skaffold-frontend.yaml",
    ]
    assert set(trigger.get("includedFiles", [])) == set(expected_included)

    expected_subs = {
        "_REGION": "us-central1",
        "_REPO_NAME": "conductor-repo",
        "_SERVICE_NAME": "conductor-v3-frontend",
        "_DELIVERY_PIPELINE_NAME": "conductor-v3-frontend-pipeline",
    }
    trigger_subs = trigger.get("substitutions", {})
    assert trigger_subs == expected_subs

    cb = _load_yaml_docs(REPO_ROOT / "cloudbuild-frontend.yaml")[0]
    cb_subs = cb.get("substitutions", {})
    for key, value in trigger_subs.items():
        assert key in cb_subs, f"Substitution {key} missing from cloudbuild-frontend.yaml"
        assert cb_subs[key] == value, (
            f"Substitution {key} value '{value}' drifts from cloudbuild-frontend.yaml '{cb_subs[key]}'"
        )

    cd_docs = _load_yaml_docs(REPO_ROOT / "clouddeploy-frontend.yaml")
    pipeline_doc = next(d for d in cd_docs if d.get("kind") == "DeliveryPipeline")
    assert trigger_subs["_DELIVERY_PIPELINE_NAME"] == pipeline_doc["metadata"]["name"]


def test_frontend_and_agent_engine_branch_regex_precision():
    """Validates ^main$ branch filtering rejects case, prefix, suffix, and ref-path drift."""
    for filename in (
        "conductor-v3-frontend-ci-trigger.yaml",
        "conductor-agent-engine-ci-trigger.yaml",
    ):
        trigger = _load_yaml_docs(TRIGGERS_DIR / filename)[0]
        pattern = re.compile(trigger["developerConnectEventConfig"]["push"]["branch"])

        assert pattern.search("main") is not None
        for rejected in (
            "Main",
            "main-fix",
            "feat/main",
            "origin/main",
            "refs/heads/main",
            "staging",
            "dev",
            "",
        ):
            assert pattern.search(rejected) is None, (
                f"{filename} branch regex unexpectedly matched '{rejected}'"
            )


def test_frontend_trigger_path_filter_positive_and_negative_cases():
    """Validates positive and negative path filtering for conductor-v3-frontend-ci-trigger.yaml."""
    trigger = _load_yaml_docs(TRIGGERS_DIR / "conductor-v3-frontend-ci-trigger.yaml")[0]

    positive_paths = [
        "frontend/lib/main.dart",
        "./frontend/web/index.html",
        "frontend/pubspec.yaml",
        "infra/frontend/automations.yaml",
        "infra/frontend/nginx.conf.template",
        "infra/cloudrun/service-frontend-dev.yaml",
        "infra/cloudrun/service-frontend-staging.yaml",
        "infra/cloudrun/service-frontend-prod.yaml",
        "Dockerfile.frontend",
        "./Dockerfile.frontend",
        "cloudbuild-frontend.yaml",
        "clouddeploy-frontend.yaml",
        "skaffold-frontend.yaml",
    ]
    for path in positive_paths:
        assert _matches_trigger(trigger, path), f"Frontend trigger must match '{path}'"

    negative_paths = [
        "frontend",
        "frontend_legacy/index.html",
        "subfrontend/lib/main.dart",
        "backend/cmd/server/main.go",
        "app/agent_engine_go/main.go",
        "infra/cloudrun/service-v3.yaml",
        "infra/cloudrun/service-v3-prod.yaml",
        "infra/agent_engine/Dockerfile.adk-deployer",
        "infra/gateway/deploy_gateway.py",
        "Dockerfile.frontend.bak",
        "Dockerfile.v3",
        "cloudbuild-v3.yaml",
        "cloudbuild-agent-engine.yaml",
        "clouddeploy-v3.yaml",
        "docs/DEV2PROD_PIPELINE_ONE_PAGER.md",
        "",
        "   ",
    ]
    for path in negative_paths:
        assert not _matches_trigger(trigger, path), f"Frontend trigger must NOT match '{path}'"


def test_agent_engine_trigger_path_filter_positive_and_negative_cases():
    """Validates positive and negative path filtering for conductor-agent-engine-ci-trigger.yaml."""
    trigger = _load_yaml_docs(TRIGGERS_DIR / "conductor-agent-engine-ci-trigger.yaml")[0]

    positive_paths = [
        "app/agent_engine_go/main.go",
        "app/agent_engine_go/agent/agent.go",
        "./app/agent_engine_go/go.mod",
        "infra/agent_engine/Dockerfile.adk-deployer",
        "infra/agent_engine/skaffold-agent-engine.yaml",
        "infra/agent_engine/automations.yaml",
        "infra/gateway/deploy_gateway.py",
        "cloudbuild-agent-engine.yaml",
        "./cloudbuild-agent-engine.yaml",
        "clouddeploy-agent-engine.yaml",
    ]
    for path in positive_paths:
        assert _matches_trigger(trigger, path), f"Agent Engine trigger must match '{path}'"

    negative_paths = [
        "app/agent_engine_go",
        "app/agent_engine_go_v2/main.go",
        "app/services/rfi_architect_agent.py",
        "backend/cmd/server/main.go",
        "frontend/lib/main.dart",
        "infra/frontend/automations.yaml",
        "infra/cloudrun/service-v3.yaml",
        "infra/cloudrun/service-frontend-prod.yaml",
        "Dockerfile.v3",
        "Dockerfile.frontend",
        "cloudbuild-v3.yaml",
        "cloudbuild-frontend.yaml",
        "cloudbuild-agent-engine.yaml.bak",
        "clouddeploy-v3.yaml",
        "clouddeploy-frontend.yaml",
        "docs/DEV2PROD_PIPELINE_ONE_PAGER.md",
        "",
        "   ",
    ]
    for path in negative_paths:
        assert not _matches_trigger(trigger, path), f"Agent Engine trigger must NOT match '{path}'"


def test_cross_trigger_changeset_isolation():
    """Ensures pure app-tier changesets activate only their intended CI trigger."""
    backend_trigger = _load_yaml_docs(TRIGGERS_DIR / "conductor-v3-ci-trigger.yaml")[0]
    frontend_trigger = _load_yaml_docs(TRIGGERS_DIR / "conductor-v3-frontend-ci-trigger.yaml")[0]
    agent_trigger = _load_yaml_docs(TRIGGERS_DIR / "conductor-agent-engine-ci-trigger.yaml")[0]

    def matching_triggers(changeset: list[str]) -> set[str]:
        matched = set()
        for t in (backend_trigger, frontend_trigger, agent_trigger):
            if any(_matches_trigger(t, p) for p in changeset):
                matched.add(t["name"])
        return matched

    assert matching_triggers(["backend/internal/cache/redis.go"]) == {"conductor-v3-ci-trigger"}
    assert matching_triggers(["frontend/lib/widgets/workspace_card.dart"]) == {
        "conductor-v3-frontend-ci-trigger"
    }
    assert matching_triggers(["app/agent_engine_go/agent/agent.go"]) == {
        "conductor-agent-engine-ci-trigger"
    }
    assert matching_triggers(["docs/DEV2PROD_PIPELINE_ONE_PAGER.md", "README.md"]) == set()
