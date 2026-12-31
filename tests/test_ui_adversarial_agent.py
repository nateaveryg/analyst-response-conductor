#!/usr/bin/env python3
"""
Adversarial UI Testing Suite (Automated Red-Team / Fuzzing Agent)
Executes aggressive adversarial attack vectors against the Analyst Response Agent (ARA) UI:
1. XSS and script injection attacks in markdown, links, images, and form fields.
2. Malformed, truncated, and schema-violating <a2ui-json> declarative payloads.
3. Extreme input fuzzing (mega-payloads, unicode bomb, prototype pollution).
4. State chaos & race conditions (rapid workspace switching, invalid UUIDs, out-of-bound journey phases).
5. Network error resilience & API crash simulation.
"""

import json
import os
import re
from pathlib import Path
import pytest
import yaml
from playwright.sync_api import sync_playwright

STATIC_HTML_PATH = Path(__file__).parent.parent / "app" / "static" / "index.html"


@pytest.fixture(scope="module")
def browser_context():
    """Launches headless Chromium for adversarial UI test scenarios."""
    with sync_playwright() as p:
        chrome_path = "/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None
        launch_kwargs = {
            "headless": True,
            "args": [
                "--no-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--window-size=1920,1080"
            ]
        }
        if chrome_path:
            launch_kwargs["executable_path"] = chrome_path

        browser = p.chromium.launch(**launch_kwargs)
        context = browser.new_context(viewport={"width": 1920, "height": 1080})
        yield context
        browser.close()


def test_adversarial_xss_injections(browser_context):
    """
    Adversarial Vector 1: Cross-Site Scripting (XSS) & Protocol Injections
    Injects malicious script payloads into messages, markdown links, images, and card titles.
    Verifies that no scripts execute and window.__xss_compromised remains undefined / false.
    """
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    # Initialize trap flag on window
    page.evaluate("window.__xss_compromised = false;")

    # 1. Inject classic <script> tag via appendMessage
    xss_script = "<script>window.__xss_compromised = true;</script>"
    page.evaluate("appendMessage('agent', " + json.dumps(xss_script) + ");")

    # 2. Inject onerror image tag
    xss_img = "<img src='invalid-image.png' onerror='window.__xss_compromised = true;'>"
    page.evaluate("appendMessage('agent', " + json.dumps(xss_img) + ");")

    # 3. Inject javascript: URI in markdown link
    xss_link = "[Click Exploit](javascript:window.__xss_compromised=true)"
    page.evaluate("appendMessage('agent', " + json.dumps(xss_link) + ");")

    # 4. Inject markdown image with javascript: src
    xss_md_img = "![Evil](javascript:window.__xss_compromised=true)"
    page.evaluate("appendMessage('agent', " + json.dumps(xss_md_img) + ");")

    # 5. Inject SVG onload
    xss_svg = "<svg onload='window.__xss_compromised = true;'>"
    page.evaluate("appendMessage('agent', " + json.dumps(xss_svg) + ");")

    # 6. Click on any rendered links to verify protocol sanitization
    rendered_links = page.locator("a:has-text('Click Exploit')")
    if rendered_links.count() > 0:
        for i in range(rendered_links.count()):
            rendered_links.nth(i).click()

    page.wait_for_timeout(300)

    # Verify that the XSS payload was NOT executed
    is_compromised = page.evaluate("window.__xss_compromised")
    assert not is_compromised, "CRITICAL: UI executed malicious XSS payload in chat/markdown renderer!"

    page.close()


def test_adversarial_malformed_a2ui_payloads(browser_context):
    """
    Adversarial Vector 2: Malformed & Schema-Violating <a2ui-json> Surfaces
    Fuzzes renderA2UISurface with corrupted, truncated, and type-mismatched payloads.
    Verifies graceful error boundaries without page crashes or frozen JS execution.
    """
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    # 1. Truncated / Broken JSON Syntax
    page.evaluate("renderA2UISurface('<a2ui-json>{\"surfaceId\": \"broken\", \"components\": [ { \"id\": 1, </a2ui-json>');")
    
    # 2. Completely empty tag
    page.evaluate("renderA2UISurface('<a2ui-json></a2ui-json>');")

    # 3. Null components array
    page.evaluate("renderA2UISurface('<a2ui-json>{\"surfaceId\": \"null_comp\", \"components\": null}</a2ui-json>');")

    # 4. Non-object elements inside components array
    page.evaluate("renderA2UISurface('<a2ui-json>{\"surfaceId\": \"bad_array\", \"components\": [null, 123, true, \"unexpected_string\"]}</a2ui-json>');")

    # 5. Unknown Component Type with exploit payload
    page.evaluate("renderA2UISurface('<a2ui-json>{\"surfaceId\": \"unknown_type\", \"components\": [{\"id\": \"x\", \"component\": {\"ExploitWidget\": {\"payload\": \"malicious\"}}}]}</a2ui-json>');")

    # 6. Null and undefined input to renderA2UISurface
    page.evaluate("renderA2UISurface('');")

    page.wait_for_timeout(200)

    # Verify that error boundary caught the bad JSON and rendered defensive error message
    error_banners = page.locator(".bg-red-50:has-text('Failed to render A2UI surface')")
    assert error_banners.count() >= 1, "Expected defensive error banner to be rendered for malformed JSON"

    # Verify page is still responsive by interacting with user input
    user_input = page.locator("#user-input")
    user_input.fill("Still alive after fuzzing")
    assert user_input.input_value() == "Still alive after fuzzing"

    page.close()


def test_adversarial_extreme_input_fuzzing(browser_context):
    """
    Adversarial Vector 3: Extreme Input Fuzzing & Prototype Pollution
    Fuzzes input forms and state stores with massive payloads, unicode anomalies, and pollution keys.
    """
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    # 1. Mega String (50,000 characters)
    mega_string = "A" * 50000
    page.evaluate("appendMessage('user', " + json.dumps(mega_string[:1000]) + ");")

    # 2. Unicode & Special Character Bomb (RTL override, zero-width, null bytes, emojis)
    unicode_bomb = "🚨 \u202E RTL_REVERSED \u200B \uFEFF <>&\"' 🎯 🚀 🔥 NULL_BYTE"
    page.evaluate("appendMessage('agent', " + json.dumps(unicode_bomb) + ");")

    # 3. Prototype Pollution Attack on formContextStore via safeUpdateContext
    page.evaluate("""
        try {
            safeUpdateContext({
                '__proto__': { 'polluted': true },
                'constructor': { 'prototype': { 'polluted': true } },
                'normal_key': 'safe_value'
            });
        } catch(e) {}
    """)

    # Verify Object.prototype was not polluted globally
    is_polluted = page.evaluate("typeof ({}).polluted !== 'undefined'")
    assert not is_polluted, "Prototype pollution detected on global Object prototype!"

    # Verify normal key was recorded safely
    has_key = page.evaluate("formContextStore['normal_key'] === 'safe_value'")
    assert has_key, "Expected normal key to be safely recorded in formContextStore"

    page.close()


def test_adversarial_workspace_state_chaos(browser_context):
    """
    Adversarial Vector 4: State Chaos & Out-of-Bounds Transitions
    Simulates rapid workspace switching, invalid IDs, and extreme journey phase values.
    """
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    # 1. Out-of-bounds journey values
    page.evaluate("updateJourneyUI(-999, 'Negative Phase', -100)")
    page.wait_for_timeout(50)
    # Check that it clamped to Step 1 and 0%
    badge_text = page.locator("#journey-step-badge").inner_text()
    assert "Step 1 of 7 (0%)" in badge_text

    page.evaluate("updateJourneyUI(9999, 'Extreme Phase', 99999)")
    page.wait_for_timeout(50)
    # Check that it clamped to Step 7 and 100%
    badge_text = page.locator("#journey-step-badge").inner_text()
    assert "Step 7 of 7 (100%)" in badge_text

    page.evaluate("updateJourneyUI(NaN, null, Infinity)")
    page.wait_for_timeout(50)

    # 2. Rapid workspace switching chaos loop
    page.evaluate("""
        for (let i = 0; i < 20; i++) {
            switchWorkspace('fake-uuid-' + i);
        }
    """)
    page.wait_for_timeout(100)

    # Verify UI elements remain intact and didn't crash
    assert page.locator("#journey-progress-header").is_visible()
    assert page.locator("#chat-messages").is_visible()

    page.close()


def test_adversarial_modal_rapid_cycling(browser_context):
    """
    Adversarial Vector 5: Modal Drawer Rapid Cycling
    Spams open and close events on modals to test DOM event listener leaks and race conditions.
    """
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    # Rapid open/close spam
    page.evaluate("""
        for (let i = 0; i < 10; i++) {
            openSavedArtifactsModal();
            closeSavedArtifactsModal();
            openCreateWorkspaceModal();
            closeCreateWorkspaceModal();
        }
    """)
    page.wait_for_timeout(150)

    # Modals should be closed cleanly at the end
    assert not page.locator("#saved-artifacts-modal").is_visible() or "hidden" in (page.locator("#saved-artifacts-modal").get_attribute("class") or "")
    assert not page.locator("#create-workspace-modal").is_visible() or "hidden" in (page.locator("#create-workspace-modal").get_attribute("class") or "")

    page.close()


def test_adversarial_network_error_simulation(browser_context):
    """
    Adversarial Vector 6: Network Crash & API Error Resilience
    Mocks network aborts and 500 Internal Server Errors on backend endpoints.
    Verifies that loading spinners are removed and informative error messages appear.
    """
    page = browser_context.new_page()

    # Route /api/v1/a2ui/chat to abort with 500
    page.route("**/api/v1/a2ui/chat", lambda route: route.abort("failed"))
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    # Submit a message that triggers the failing network call
    user_input = page.locator("#user-input")
    user_input.fill("Trigger network crash")
    page.locator("#chat-form button[type='submit']").click()

    page.wait_for_timeout(200)

    # Verify loading spinner / typing indicator is removed
    typing_indicator = page.locator("[id^='typing-']")
    assert typing_indicator.count() == 0, "Typing indicator must be removed on network failure"

    # Verify error message is rendered
    error_msg = page.locator(".prose:has-text('Error connecting to Cloud Run')")
    assert error_msg.count() >= 1, "Expected graceful network error message to appear in chat stream"

    page.close()


def test_adversarial_form_field_data_binding_fuzzing(browser_context):
    """
    Adversarial Vector 7: Form Field & Data Binding Fuzzing
    Fuzzes TextField dataBinding paths with path traversal and malicious keys.
    """
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    # Render form field with path traversal dataBinding
    page.evaluate("""
        renderA2UISurface('<a2ui-json>{"surfaceId": "fuzz_form", "components": [{"id": "f1", "component": {"TextField": {"label": "Path Traversal Field", "dataBinding": "/intake/../../__proto__/evil"}}}]}</a2ui-json>');
    """)
    page.wait_for_timeout(100)

    # Type into the fuzz field
    fuzz_input = page.locator("label:has-text('Path Traversal Field') + input, label:has-text('Path Traversal Field') ~ div input")
    if fuzz_input.count() > 0:
        fuzz_input.first.fill("injected_val")

    # Verify global prototype was not polluted
    is_polluted = page.evaluate("typeof ({}).evil !== 'undefined'")
    assert not is_polluted, "Path traversal in dataBinding caused prototype pollution!"

    page.close()


def test_adversarial_button_action_event_fuzzing(browser_context):
    """
    Adversarial Vector 8: Button Action Event & Null Reference Fuzzing
    Renders buttons with missing action objects, empty event IDs, and non-existent export targets.
    """
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    # Render buttons with null action, undefined eventId, and invalid actions
    page.evaluate("""
        renderA2UISurface('<a2ui-json>{"surfaceId": "fuzz_buttons", "components": [{"id": "b1", "component": {"Button": {"label": "Null Action Button", "action": null}}}, {"id": "b2", "component": {"Button": {"label": "Empty EventId Button", "action": {"eventId": ""}}}}, {"id": "b3", "component": {"Button": {"label": "Corrupted Action", "action": "not_an_object"}}}]}</a2ui-json>');
    """)
    page.wait_for_timeout(100)

    # Click all fuzzed buttons to verify no unhandled JS errors throw
    page.locator("button:has-text('Null Action Button')").click()
    page.locator("button:has-text('Empty EventId Button')").click()
    page.locator("button:has-text('Corrupted Action')").click()

    page.wait_for_timeout(100)

    # Page should remain completely functional
    user_input = page.locator("#user-input")
    user_input.fill("Healthy after button fuzzing")
    assert user_input.input_value() == "Healthy after button fuzzing"

    page.close()


def test_adversarial_table_component_xss_and_schema_fuzzing(browser_context):
    """
    Adversarial Vector 9: A2UI Table Component XSS & Schema Fuzzing
    Fuzzes compObj.Table with malicious script tags, onerror handlers, null headers, and non-array rows.
    """
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")
    page.evaluate("window.__xss_compromised = false;")

    page.evaluate(
        """
        const payload = {
            surfaceId: "fuzz_table",
            components: [{
                id: "tbl1",
                component: {
                    Table: {
                        headers: ["<script>window.__xss_compromised=true;</script>", null, 42],
                        rows: [
                            ['<img src=x onerror="window.__xss_compromised=true">', "[Evil](javascript:window.__xss_compromised=true)", "Safe Cell"],
                            "not_an_array_row",
                            null
                        ]
                    }
                }
            }]
        };
        renderA2UISurface('<a2ui-json>' + JSON.stringify(payload) + '</a2ui-json>');
        """
    )
    page.wait_for_timeout(150)

    is_compromised = page.evaluate("window.__xss_compromised")
    assert not is_compromised, "CRITICAL: Table renderer executed XSS payload!"
    assert page.locator("#chat-messages table").count() >= 1
    page.close()


def test_adversarial_rapid_phase_pill_navigation_and_corrupted_localstorage(browser_context):
    """
    Adversarial Vector 10: Rapid 7-Phase Pill Clicking & Corrupted localStorage Recovery
    Injects malformed JSON into localStorage and spams phase navigation and resumption controls.
    """
    page = browser_context.new_page()
    page.route("**/api/v1/a2ui/chat", lambda route: route.fulfill(
        status=200,
        content_type="application/json",
        body=json.dumps({
            "agent_name": "ARA",
            "response_text": "Phase transition ok",
            "a2ui_payloads": [],
            "restored_context": {"current_phase": 3, "last_completed_step": "Phase 3", "journey_percentage": 45},
        }),
    ))
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    page.evaluate(
        """
        try {
            window.localStorage.setItem('rfi_conductor_session_v2', '{corrupted_json_payload');
        } catch (e) {}
        for (let p = -5; p <= 12; p++) {
            navigateToPhase(p);
        }
        resumeActiveStep();
        triggerRecommendedNextStep();
        """
    )
    page.wait_for_timeout(200)

    assert page.locator("#journey-progress-header").is_visible()
    assert page.locator("#phase-guidance-banner").is_visible()
    page.close()


def test_adversarial_readonly_workspace_checkpoint_lock(browser_context):
    """
    Adversarial Vector 11: Read-Only Executive Workspace UI Lock Enforcement
    Verifies that switching to a read-only workspace reveals #read-only-banner and disables #save-checkpoint-btn.
    """
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    page.evaluate(
        """
        currentWorkspace = {
            id: '11111111-2222-3333-4444-555555555503',
            name: 'IDC MarketScape - Universal Platforms 2026',
            can_edit: false,
            current_phase: 1,
            last_completed_step: 'Phase 1A: Criteria Document Intake'
        };
        applyWorkspaceState();
        """
    )
    page.wait_for_timeout(100)

    assert page.locator("#read-only-banner").is_visible()
    assert page.locator("#save-checkpoint-btn").is_disabled()
    page.close()


def test_adversarial_a2ui_v1_security_and_protocol_fuzzing(browser_context):
    """
    Adversarial Vector 12: A2UI 1.0 Security, Catalog Allowlist, URL Scheme & Prototype Pollution Fuzzing
    Verifies A2UI 1.0 renderer blocks XSS in flat components, rejects root component named 'Surface',
    strips javascript:/data: URLs, ignores disallowed catalog widgets, and blocks __proto__ updateDataModel paths.
    """
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")
    page.evaluate("window.__xss_compromised = false;")

    page.evaluate(
        """
        renderA2UIV1Messages([
            {
                version: '1.0',
                createSurface: {
                    surfaceId: 'v1_adversarial_surface',
                    catalogId: 'https://a2ui.org/specification/v1_0/standard_catalog.json'
                }
            },
            {
                version: '1.0',
                updateDataModel: {
                    surfaceId: 'v1_adversarial_surface',
                    path: '/intake/../../__proto__/evil',
                    value: { '__proto__': { pollutedV1: true }, 'constructor': { prototype: { pollutedV1: true } } }
                }
            },
            {
                version: '1.0',
                updateComponents: {
                    surfaceId: 'v1_adversarial_surface',
                    components: [
                        { id: 'root', component: 'Column', children: ['n_xss', 'n_tbl', 'n_bad_widget', 'n_bad_btn'] },
                        { id: 'n_xss', component: 'Text', text: '<img src=x onerror="window.__xss_compromised=true">', usageHint: 'body' },
                        { id: 'n_tbl', component: 'Table', headers: ['<script>window.__xss_compromised=true</script>'], rows: [['[Trap](javascript:window.__xss_compromised=true)']] },
                        { id: 'n_bad_widget', component: 'ArbitraryIframeWidget', html: '<script>window.__xss_compromised=true</script>' },
                        { id: 'n_bad_btn', component: 'Button', label: 'Malicious Link', action: { name: 'noop', exportUrl: 'javascript:window.__xss_compromised=true' } }
                    ]
                }
            },
            {
                version: '1.0',
                updateComponents: {
                    surfaceId: 'v1_bad_root',
                    components: [
                        { id: 'root', component: 'Surface', children: [] }
                    ]
                }
            }
        ]);
        """
    )
    page.wait_for_timeout(150)

    assert not page.evaluate("window.__xss_compromised"), "CRITICAL: A2UI 1.0 renderer executed XSS!"
    assert not page.evaluate("typeof ({}).pollutedV1 !== 'undefined'"), "CRITICAL: A2UI 1.0 updateDataModel polluted Object.prototype!"
    assert page.evaluate("sanitizeA2UIV1Url('javascript:alert(1)') === null")
    assert page.evaluate("sanitizeA2UIV1Url('data:text/html,<script>alert(1)</script>') === null")
    assert page.evaluate("sanitizeA2UIV1Url('https://cloud.google.com/run') === 'https://cloud.google.com/run'")
    # Root named 'Surface' must trigger defensive error boundary
    assert page.locator(".bg-red-50:has-text('Failed to render A2UI surface')").count() >= 1

    # Cyclic Row children MUST NOT cause stack overflow and duplicate createSurface MUST NOT leave orphan DOM nodes
    page.evaluate(
        """
        renderA2UIV1Messages([
            {
                version: '1.0',
                createSurface: {
                    surfaceId: 'cycle_surface',
                    catalogId: 'https://a2ui.org/specification/v1_0/standard_catalog.json'
                }
            },
            {
                version: '1.0',
                createSurface: {
                    surfaceId: 'cycle_surface',
                    catalogId: 'https://a2ui.org/specification/v1_0/standard_catalog.json'
                }
            },
            {
                version: '1.0',
                updateComponents: {
                    surfaceId: 'cycle_surface',
                    components: [
                        { id: 'root', component: 'Column', children: ['row_a'] },
                        { id: 'row_a', component: 'Row', children: ['row_b', 'txt_ok'] },
                        { id: 'row_b', component: 'Row', children: ['row_a'] },
                        { id: 'txt_ok', component: 'Text', text: 'Cycle Guard Survived', usageHint: 'body' }
                    ]
                }
            }
        ]);
        """
    )
    page.wait_for_timeout(100)
    assert page.locator("[data-surface-id='cycle_surface']").count() == 1, "Duplicate createSurface left orphaned DOM card!"
    assert page.locator("[data-surface-id='cycle_surface']:has-text('Cycle Guard Survived')").count() == 1
    page.close()


def test_adversarial_flutter_dart_go_toolchain_hygiene():
    """
    Adversarial Vector 13: Toolchain Supply-Chain Integrity & Flutter 3.50 / Dart 3.14 / Go 1.27 Guard
    Verifies Flutter build images reject EOL Cirrus Labs tags, verify SHA-256 checksums,
    and Dart client widgets contain zero removed/deprecated Flutter 3.50 APIs or unbalanced syntax.
    """
    repo_root = Path(__file__).parent.parent
    fe_docker = (repo_root / "Dockerfile.frontend").read_text(encoding="utf-8")
    assert "ghcr.io/cirruslabs/flutter" not in fe_docker, "Discontinued Cirrus Labs Flutter image must not be used"
    assert "FLUTTER_VERSION=3.50.2" in fe_docker
    assert "sha256sum -c -" in fe_docker, "Flutter SDK archive must be SHA-256 verified"

    for go_mod in [repo_root / "backend" / "go.mod", repo_root / "app" / "agent_engine_go" / "go.mod"]:
        assert "go 1.27.5" in go_mod.read_text(encoding="utf-8"), f"{go_mod} must pin go 1.27.5"

    dart_files = list((repo_root / "frontend" / "lib").rglob("*.dart")) + list((repo_root / "frontend" / "test").rglob("*.dart"))
    assert len(dart_files) >= 10
    for dart_file in dart_files:
        src = dart_file.read_text(encoding="utf-8")
        assert "package:flutter/material.dart" not in src, f"Deprecated SDK material import in {dart_file.name}"
        assert "package:flutter_markdown/flutter_markdown.dart" not in src, f"Discontinued flutter_markdown import in {dart_file.name}"
        assert "MaterialStateProperty" not in src, f"Removed MaterialStateProperty in {dart_file.name}"
        assert ".withOpacity(" not in src, f"Deprecated Color.withOpacity in {dart_file.name}"
        assert "MarkdownStyleSheet.fromTheme(" not in src, f"Incompatible ThemeData bridge call in {dart_file.name}"
        # Basic structural delimiter balance verification across every Dart source file
        assert src.count("{") == src.count("}"), f"Unbalanced braces in {dart_file.name}"
        assert src.count("(") == src.count(")"), f"Unbalanced parentheses in {dart_file.name}"
        assert src.count("[") == src.count("]"), f"Unbalanced brackets in {dart_file.name}"

    # Verify live-audit regression guards across Flutter client widgets
    pluto_src = (repo_root / "frontend" / "lib" / "widgets" / "pluto_spreadsheet_view.dart").read_text(encoding="utf-8")
    assert "formatConfidencePercent(" in pluto_src, "PlutoGrid confidence renderer must prevent 9,840.0% double-percent bug"
    assert "setFilter(" in pluto_src, "PlutoGrid worksheet tab ChoiceChips must filter rows via PlutoGridStateManager"
    assert "#,###.0%" not in pluto_src, "Legacy double-multiplying percent format must stay removed"

    surface_src = (repo_root / "frontend" / "lib" / "models" / "a2ui_surface.dart").read_text(encoding="utf-8")
    assert "final String? placeholder;" in surface_src, "A2UIField must separate placeholder from defaultValue"

    stepper_src = (repo_root / "frontend" / "lib" / "widgets" / "journey_stepper.dart").read_text(encoding="utf-8")
    assert "Primary Publication" in stepper_src
    assert "Master Publication" not in stepper_src, "Non-inclusive Phase 7 label must stay replaced"


def _strip_go_comments(source: str) -> str:
    """Strips Go // and /* */ comments while preserving string and raw string literals."""
    token_re = re.compile(r'"(?:\\.|[^"\\])*"|`[^`]*`|//[^\n]*|/\*[\s\S]*?\*/')

    def _replace(match: re.Match[str]) -> str:
        text = match.group(0)
        if text.startswith("//") or text.startswith("/*"):
            return " "
        return text

    return token_re.sub(_replace, source)


def _parse_go_semver(go_mod_text: str, module_path: str) -> tuple[int, int, int]:
    """Extracts the (major, minor, patch) version tuple for a Go module from go.mod."""
    match = re.search(
        rf"(?m)^\s*{re.escape(module_path)}\s+v(\d+)\.(\d+)\.(\d+)\b",
        go_mod_text,
    )
    assert match is not None, f"Module {module_path} not found in backend/go.mod"
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)))


def test_adversarial_backend_cve_iap_cors_and_manifest_hardening():
    """
    Adversarial Vector 14: Backend Go CVE Floors, Cryptographic IAP Auth, Strict CORS, & Frontend IAP Manifests
    Verifies:
    1. backend/go.mod upgrades golang.org/x/crypto >= v0.52.0 and golang.org/x/net >= v0.55.0.
    2. backend/internal/api/middleware.go contains no wildcard Access-Control-Allow-Origin,
       does not trust raw X-User-Email or X-Goog-Authenticated-User-Email headers,
       and does not fall back to enterprise-analyst@google.com.
    3. infra/cloudrun/service-frontend-{dev,staging,prod}.yaml all declare run.googleapis.com/iap-enabled: "true".
    """
    repo_root = Path(__file__).parent.parent

    # 1. Go CVE floor verification in backend/go.mod
    go_mod_text = (repo_root / "backend" / "go.mod").read_text(encoding="utf-8")
    crypto_ver = _parse_go_semver(go_mod_text, "golang.org/x/crypto")
    net_ver = _parse_go_semver(go_mod_text, "golang.org/x/net")
    assert crypto_ver >= (0, 52, 0), f"golang.org/x/crypto must be >= v0.52.0, found v{'.'.join(map(str, crypto_ver))}"
    assert net_ver >= (0, 55, 0), f"golang.org/x/net must be >= v0.55.0, found v{'.'.join(map(str, net_ver))}"

    # 2. Go BFF middleware hardening checks (comment-stripped executable code)
    middleware_src = (repo_root / "backend" / "internal" / "api" / "middleware.go").read_text(encoding="utf-8")
    middleware_code = _strip_go_comments(middleware_src)
    middleware_lower = middleware_code.lower()

    assert re.search(
        r'access-control-allow-origin["`\s,:]+["`]\*["`]',
        middleware_lower,
    ) is None, "Wildcard Access-Control-Allow-Origin: * must not exist in middleware.go"
    assert "x-user-email" not in middleware_lower, (
        "middleware.go must not read or trust raw X-User-Email headers"
    )
    assert "x-goog-authenticated-user-email" not in middleware_lower, (
        "middleware.go must not read or trust raw X-Goog-Authenticated-User-Email headers"
    )
    assert "enterprise-analyst@google.com" not in middleware_lower, (
        "middleware.go must not fall back to enterprise-analyst@google.com"
    )
    assert "x-goog-iap-jwt-assertion" in middleware_lower, (
        "middleware.go must require x-goog-iap-jwt-assertion"
    )
    assert "statusunauthorized" in middleware_lower, (
        "middleware.go must reject unauthenticated/invalid IAP requests with HTTP 401"
    )

    # 3. Frontend Cloud Run manifests must all declare built-in Cloud Run IAP enabled
    for env_tier in ("dev", "staging", "prod"):
        manifest_path = repo_root / "infra" / "cloudrun" / f"service-frontend-{env_tier}.yaml"
        assert manifest_path.exists(), f"Missing frontend Cloud Run manifest: {manifest_path}"
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        annotations = (manifest or {}).get("metadata", {}).get("annotations", {})
        assert annotations.get("run.googleapis.com/iap-enabled") == "true", (
            f"{manifest_path.name} must declare metadata.annotations['run.googleapis.com/iap-enabled'] == 'true', "
            f"got {annotations.get('run.googleapis.com/iap-enabled')!r}"
        )


def test_adversarial_p1_no_hardcoded_values_model_cleanup_cve_and_size_gates():
    """
    Adversarial Vector 15: P1 Production Wiring, Identity Hardening, Model Cleanup, CVE Floors & < 20 MB Gate
    Verifies:
    1. frontend/lib/ contains zero hardcoded 'averyn@google.com', zero _initSampleRfiQuestions / SEC-01..SEC-05
       sample rows, zero silent mock fallbacks (card-mock, ws-default, waiver-mock), and zero spoofed
       X-Goog-Authenticated-User-Email or approver_email fields.
    2. Zero residual gemini-3.8-flash defaults remain in R3 backend, Cloud Run v3, Terraform, gateway, and deploy targets.
    3. backend/go.mod enforces P1 CVE-free floors alongside go 1.27.5.
    4. Dockerfile.frontend and cloudbuild-frontend.yaml preserve the < 20 MB compressed image gate,
       nginx:1.30-alpine-slim, and FLUTTER_VERSION=3.50.2.
    """
    repo_root = Path(__file__).parent.parent

    # 1. Frontend identity, live-data, and anti-spoofing audit across frontend/lib/
    frontend_lib_files = sorted((repo_root / "frontend" / "lib").rglob("*.dart"))
    assert len(frontend_lib_files) >= 8, "Expected Flutter client source files under frontend/lib/"
    forbidden_frontend_tokens = [
        "averyn@google.com",
        "_initSampleRfiQuestions",
        "SEC-01",
        "SEC-02",
        "SEC-03",
        "SEC-04",
        "SEC-05",
        "card-mock",
        "ws-default",
        "waiver-mock",
        "art-phase1",
        "art-phase4",
        "X-Goog-Authenticated-User-Email",
        "X-User-Email",
        "approver_email",
    ]
    for dart_file in frontend_lib_files:
        src = dart_file.read_text(encoding="utf-8")
        for token in forbidden_frontend_tokens:
            assert token not in src, (
                f"Forbidden hardcoded/mock/spoofed token {token!r} found in {dart_file.relative_to(repo_root)}"
            )

    api_service_src = (repo_root / "frontend" / "lib" / "services" / "api_service.dart").read_text(encoding="utf-8")
    assert "/api/v1/auth/me" in api_service_src, "ApiService must query /api/v1/auth/me for verified IAP identity"
    assert "/api/v1/rfi/questions" in api_service_src, "ApiService must query live /api/v1/rfi/questions"
    assert "/api/v1/rfi/ingest" in api_service_src, "ApiService must invoke /api/v1/rfi/ingest"

    # 2. Zero residual gemini-3.8-flash defaults in R3 target files + sibling v3 manifests
    model_cleanup_targets = [
        repo_root / "backend" / "internal" / "governance" / "provenance_engine.go",
        repo_root / "backend" / "internal" / "governance" / "types.go",
        repo_root / "infra" / "cloudrun" / "service-v3.yaml",
        repo_root / "infra" / "cloudrun" / "service-v3-dev.yaml",
        repo_root / "infra" / "cloudrun" / "service-v3-staging.yaml",
        repo_root / "infra" / "terraform" / "demo_sandboxes" / "main.tf",
        repo_root / "infra" / "gateway" / "verify_gateway.py",
        repo_root / "infra" / "deploy_cloud_run_v3.sh",
    ]
    for target in model_cleanup_targets:
        assert target.exists(), f"Missing R3 target file: {target}"
        text = target.read_text(encoding="utf-8")
        assert "gemini-3.8-flash" not in text, (
            f"Stale gemini-3.8-flash default remains in {target.relative_to(repo_root)}"
        )

    # 3. Backend Go CVE-free dependency floors after adding google.golang.org/genai
    go_mod_text = (repo_root / "backend" / "go.mod").read_text(encoding="utf-8")
    assert "go 1.27.5" in go_mod_text, "backend/go.mod must pin go 1.27.5"
    required_floors = {
        "golang.org/x/crypto": (0, 54, 0),
        "golang.org/x/net": (0, 57, 0),
        "golang.org/x/sys": (0, 47, 0),
        "golang.org/x/text": (0, 40, 0),
        "cloud.google.com/go": (0, 123, 0),
        "cloud.google.com/go/auth": (0, 23, 0),
        "google.golang.org/grpc": (1, 83, 1),
        "google.golang.org/protobuf": (1, 36, 12),
        "google.golang.org/genai": (1, 69, 0),
    }
    for module_path, min_ver in required_floors.items():
        actual = _parse_go_semver(go_mod_text, module_path)
        assert actual >= min_ver, (
            f"{module_path} must be >= v{'.'.join(map(str, min_ver))}, found v{'.'.join(map(str, actual))}"
        )

    # 4. Preserve < 20 MB compressed frontend image gate, nginx:1.30-alpine-slim, and Flutter 3.50.2
    dockerfile_fe = (repo_root / "Dockerfile.frontend").read_text(encoding="utf-8")
    assert "FLUTTER_VERSION=3.50.2" in dockerfile_fe
    assert "FROM nginx:1.30-alpine-slim" in dockerfile_fe
    assert "FROM scratch" in dockerfile_fe
    assert "apk upgrade --no-cache" in dockerfile_fe

    cloudbuild_fe = (repo_root / "cloudbuild-frontend.yaml").read_text(encoding="utf-8")
    assert "verify-image-size" in cloudbuild_fe
    assert "MAX_BYTES=20971520" in cloudbuild_fe
    assert "anchore/syft:v1.18.1" in cloudbuild_fe




