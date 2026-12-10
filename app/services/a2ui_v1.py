"""Official A2UI 1.0 wire protocol compiler, validator, and sanitizer.

Implements the A2UI v1.0 message specification (GA November 2026) so both the
Web portal (app/static/index.html) and Flutter client (frontend/) consume a
single schema-validated, catalog-governed declarative UI stream:
- createSurface: surface initialization with catalogId and theme tokens
- updateComponents: flat component array with UAX #31 node IDs rooted at `root`
- updateDataModel: sanitized data model state updates (blocking prototype pollution)
- deleteSurface: explicit surface teardown
- userAction: standardized client-to-agent action event envelope
"""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlparse

A2UI_V1_VERSION = "1.0"
A2UI_V1_STANDARD_CATALOG_ID = "https://a2ui.org/specification/v1_0/standard_catalog.json"

A2UI_V1_ALLOWED_COMPONENTS: frozenset[str] = frozenset(
    {
        "Column",
        "Row",
        "Card",
        "Text",
        "Table",
        "TextField",
        "Button",
        "SectionBox",
        "Badge",
        "Divider",
    }
)

_FORBIDDEN_KEYS: frozenset[str] = frozenset({"__proto__", "constructor", "prototype"})
_ALLOWED_URL_SCHEMES: frozenset[str] = frozenset({"http", "https", "mailto", "tel"})
_UAX31_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")


def is_safe_key(key: Any) -> bool:
    if not isinstance(key, str) or not key:
        return False
    if key in _FORBIDDEN_KEYS or ".." in key:
        return False
    return True


def sanitize_uax31_id(raw_id: Any, fallback: str = "node_1") -> str:
    """Normalizes a component ID to a valid A2UI 1.0 UAX #31 identifier."""
    candidate = re.sub(r"[^A-Za-z0-9_]", "_", str(raw_id or "")).strip("_")
    if not candidate or candidate[0].isdigit() or candidate in _FORBIDDEN_KEYS or candidate == "Surface":
        candidate = f"n_{candidate}" if candidate and candidate != "Surface" else fallback
    if not _UAX31_ID_RE.match(candidate):
        return fallback
    return candidate


def sanitize_a2ui_url(raw_url: Any) -> str | None:
    """Enforces A2UI 1.0 OpenUrl safety (http, https, mailto, tel; no control chars)."""
    if not isinstance(raw_url, str):
        return None
    cleaned = raw_url.strip()
    if not cleaned or _CONTROL_CHAR_RE.search(cleaned):
        return None
    # Relative API export links are permitted inside the same origin
    if cleaned.startswith("/api/"):
        return cleaned
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in _ALLOWED_URL_SCHEMES:
        return None
    return cleaned


def sanitize_data_model(data: dict[str, Any] | None) -> dict[str, Any]:
    """Recursively strips prototype pollution keys from data model payloads."""
    if not isinstance(data, dict):
        return {}
    clean: dict[str, Any] = {}
    for k, v in data.items():
        if not is_safe_key(k):
            continue
        if isinstance(v, dict):
            clean[k] = sanitize_data_model(v)
        elif isinstance(v, list):
            clean[k] = [sanitize_data_model(i) if isinstance(i, dict) else i for i in v]
        else:
            clean[k] = v
    return clean


def _flatten_legacy_component(
    node: dict[str, Any],
    idx: int,
    out_components: list[dict[str, Any]],
) -> str | None:
    """Converts a legacy nested A2UI v0.9 component node into flat A2UI 1.0 component objects."""
    if not isinstance(node, dict):
        return None
    comp_obj = node.get("component")
    if not isinstance(comp_obj, dict) or not comp_obj:
        return None

    node_id = sanitize_uax31_id(node.get("id"), fallback=f"n_{idx}")
    if node_id == "root":
        node_id = f"n_root_{idx}"

    if "Text" in comp_obj and isinstance(comp_obj["Text"], dict):
        t = comp_obj["Text"]
        txt_val = t.get("text", {})
        literal = txt_val.get("literalString", "") if isinstance(txt_val, dict) else str(txt_val or "")
        out_components.append(
            {
                "id": node_id,
                "component": "Text",
                "text": str(literal),
                "usageHint": str(t.get("usageHint") or "body"),
            }
        )
        return node_id

    if "Table" in comp_obj and isinstance(comp_obj["Table"], dict):
        tbl = comp_obj["Table"]
        headers = tbl.get("headers") or tbl.get("columns") or []
        rows = tbl.get("rows") or []
        safe_headers = [str(h) for h in headers] if isinstance(headers, list) else []
        safe_rows = [
            [str(c) for c in row]
            for row in rows
            if isinstance(row, list)
        ] if isinstance(rows, list) else []
        out_components.append(
            {
                "id": node_id,
                "component": "Table",
                "headers": safe_headers,
                "rows": safe_rows,
            }
        )
        return node_id

    if "TextField" in comp_obj and isinstance(comp_obj["TextField"], dict):
        tf = comp_obj["TextField"]
        raw_binding = str(tf.get("dataBinding") or "")
        bind_key = raw_binding.replace("/intake/", "").lstrip("/")
        safe_path = f"/intake/{bind_key}" if is_safe_key(bind_key) else f"/intake/{node_id}"
        out_components.append(
            {
                "id": node_id,
                "component": "TextField",
                "label": str(tf.get("label") or "Input"),
                "placeholder": str(tf.get("placeholder") or ""),
                "dataBinding": safe_path,
                "multiline": bool(tf.get("multiline", False)),
                "allowBrowse": bool(tf.get("allowBrowse", False)),
                "value": tf.get("value") or tf.get("initialValue"),
            }
        )
        return node_id

    if "Button" in comp_obj and isinstance(comp_obj["Button"], dict):
        btn = comp_obj["Button"]
        action_obj = btn.get("action") if isinstance(btn.get("action"), dict) else {}
        event_id = str(action_obj.get("eventId") or btn.get("action_id") or "")
        btn_payload: dict[str, Any] = {
            "id": node_id,
            "component": "Button",
            "label": str(btn.get("label") or "Action"),
            "primary": bool(btn.get("primary", True)),
            "style": str(btn.get("style") or ("primary" if btn.get("primary", True) else "secondary")),
            "action": {
                "name": event_id,
                "eventId": event_id,
            },
        }
        if action_obj.get("exportUrl"):
            safe_url = sanitize_a2ui_url(action_obj.get("exportUrl"))
            if safe_url:
                btn_payload["action"]["exportUrl"] = safe_url
        if action_obj.get("copyText"):
            btn_payload["action"]["copyText"] = str(action_obj.get("copyText"))
        out_components.append(btn_payload)
        return node_id

    if "SectionBox" in comp_obj and isinstance(comp_obj["SectionBox"], dict):
        box = comp_obj["SectionBox"]
        raw_items = box.get("items") or []
        items = [str(i) for i in raw_items] if isinstance(raw_items, list) else []
        out_components.append(
            {
                "id": node_id,
                "component": "SectionBox",
                "header": str(box.get("header") or "Details"),
                "items": items,
            }
        )
        return node_id

    if "Row" in comp_obj and isinstance(comp_obj["Row"], dict):
        row = comp_obj["Row"]
        child_ids: list[str] = []
        raw_children = row.get("children") or []
        if isinstance(raw_children, list):
            for c_idx, child in enumerate(raw_children):
                cid = _flatten_legacy_component(child, idx * 100 + c_idx + 1, out_components)
                if cid:
                    child_ids.append(cid)
        out_components.append(
            {
                "id": node_id,
                "component": "Row",
                "children": child_ids,
            }
        )
        return node_id

    return None


def compile_surface_to_v1_messages(
    raw_a2ui_payload: str | dict[str, Any],
    context_data: dict[str, Any] | None = None,
    *,
    phase: int | None = None,
    model_routing: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Compiles a legacy `<a2ui-json>` string or dict into A2UI 1.0 protocol messages."""
    if isinstance(raw_a2ui_payload, str):
        match = re.search(r"<a2ui-json>\s*([\s\S]*?)\s*</a2ui-json>", raw_a2ui_payload)
        json_str = match.group(1) if match else raw_a2ui_payload.strip()
        try:
            surface_data = json.loads(json_str)
        except Exception:
            return []
    elif isinstance(raw_a2ui_payload, dict):
        surface_data = raw_a2ui_payload
    else:
        return []

    if not isinstance(surface_data, dict):
        return []

    # Pass through if already in A2UI 1.0 message format
    if surface_data.get("version") == A2UI_V1_VERSION and any(
        k in surface_data for k in ("createSurface", "updateComponents", "updateDataModel", "deleteSurface")
    ):
        return [surface_data]

    surface_id = sanitize_uax31_id(surface_data.get("surfaceId") or surface_data.get("id"), fallback="surface_card")
    flat_components: list[dict[str, Any]] = []
    root_children: list[str] = []

    raw_components = surface_data.get("components")
    if isinstance(raw_components, list):
        for idx, node in enumerate(raw_components, start=1):
            cid = _flatten_legacy_component(node, idx, flat_components)
            if cid:
                root_children.append(cid)

    # Root container MUST NOT be named "Surface" per A2UI 1.0 specification
    root_component = {
        "id": "root",
        "component": "Column",
        "children": root_children,
    }
    all_components = [root_component] + flat_components

    messages: list[dict[str, Any]] = [
        {
            "version": A2UI_V1_VERSION,
            "createSurface": {
                "surfaceId": surface_id,
                "catalogId": A2UI_V1_STANDARD_CATALOG_ID,
                "theme": {
                    "primaryColor": "#1A73E8",
                    "surfaceTint": "#F8FAFC",
                },
                "metadata": {
                    "phase": phase,
                    "modelRouting": model_routing or {},
                },
            },
        },
        {
            "version": A2UI_V1_VERSION,
            "updateComponents": {
                "surfaceId": surface_id,
                "components": all_components,
            },
        },
    ]

    safe_ctx = sanitize_data_model(context_data)
    if safe_ctx:
        messages.append(
            {
                "version": A2UI_V1_VERSION,
                "updateDataModel": {
                    "surfaceId": surface_id,
                    "path": "/intake",
                    "value": safe_ctx,
                },
            }
        )

    return messages


def validate_a2ui_v1_message(msg: dict[str, Any]) -> tuple[bool, str | None]:
    """Validates an A2UI 1.0 wire envelope against schema and security guardrails."""
    if not isinstance(msg, dict):
        return False, "Message must be a JSON object."
    if msg.get("version") != A2UI_V1_VERSION:
        return False, f"Expected A2UI version '{A2UI_V1_VERSION}', got '{msg.get('version')}'."

    op_keys = [k for k in ("createSurface", "updateComponents", "updateDataModel", "deleteSurface", "userAction") if k in msg]
    if len(op_keys) != 1:
        return False, "A2UI 1.0 message must contain exactly one operation key."

    op = op_keys[0]
    body = msg[op]
    if not isinstance(body, dict):
        return False, f"Operation '{op}' payload must be an object."

    if op == "createSurface":
        if not body.get("surfaceId") or not body.get("catalogId"):
            return False, "createSurface requires surfaceId and catalogId."
        return True, None

    if op == "updateComponents":
        if not body.get("surfaceId") or not isinstance(body.get("components"), list):
            return False, "updateComponents requires surfaceId and components list."
        for comp in body["components"]:
            if not isinstance(comp, dict):
                return False, "Every component entry must be an object."
            cid = comp.get("id")
            ctype = comp.get("component")
            if not isinstance(cid, str) or not _UAX31_ID_RE.match(cid) or cid in _FORBIDDEN_KEYS:
                return False, f"Invalid UAX #31 component id: {cid!r}."
            if ctype == "Surface" or ctype not in A2UI_V1_ALLOWED_COMPONENTS:
                return False, f"Disallowed A2UI 1.0 component type: {ctype!r}."
            if ctype == "Button" and isinstance(comp.get("action"), dict):
                exp = comp["action"].get("exportUrl")
                if exp is not None and sanitize_a2ui_url(exp) is None:
                    return False, f"Unsafe exportUrl scheme rejected: {exp!r}."
        return True, None

    if op == "updateDataModel":
        if not body.get("surfaceId") or not isinstance(body.get("path"), str):
            return False, "updateDataModel requires surfaceId and string path."
        if any(bad in body["path"] for bad in ("__proto__", "constructor", "prototype", "..")):
            return False, "Unsafe path traversal or prototype key in updateDataModel."
        return True, None

    if op == "deleteSurface":
        if not body.get("surfaceId"):
            return False, "deleteSurface requires surfaceId."
        return True, None

    if op == "userAction":
        if not body.get("name"):
            return False, "userAction requires action name."
        return True, None

    return False, "Unhandled A2UI 1.0 operation."


def parse_user_action(raw_action: dict[str, Any] | None) -> dict[str, Any]:
    """Parses an inbound A2UI 1.0 userAction payload safely."""
    if not isinstance(raw_action, dict):
        return {}
    body = raw_action.get("userAction") if isinstance(raw_action.get("userAction"), dict) else raw_action
    return {
        "action_id": str(body.get("name") or body.get("action_id") or "").strip() or None,
        "surface_id": str(body.get("surfaceId") or "").strip() or None,
        "source_component_id": str(body.get("sourceComponentId") or "").strip() or None,
        "context": sanitize_data_model(body.get("context") if isinstance(body.get("context"), dict) else {}),
    }


def get_standard_catalog_definition() -> dict[str, Any]:
    """Returns the supported A2UI 1.0 standard catalog schema for Web and Flutter clients."""
    return {
        "protocol": "A2UI",
        "version": A2UI_V1_VERSION,
        "catalogId": A2UI_V1_STANDARD_CATALOG_ID,
        "supportedRenderers": ["web-core-v1", "flutter-a2ui-v1"],
        "allowedUrlSchemes": sorted(_ALLOWED_URL_SCHEMES),
        "components": sorted(A2UI_V1_ALLOWED_COMPONENTS),
        "operations": ["createSurface", "updateComponents", "updateDataModel", "deleteSurface", "userAction"],
    }
