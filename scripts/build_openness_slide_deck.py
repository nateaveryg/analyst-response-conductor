#!/usr/bin/env python3
"""Builds the Cloudstyle 'Openness and Standards' slide in Google Slides format (1440 x 810 PT)."""

import json
from pathlib import Path
import re
import subprocess
from PIL import Image, ImageDraw, ImageFont

GSLIDES_BIN = "/google/bin/releases/gemini-agents-gslides/gslides"
TEMPLATE_DECK_ID = "1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso"
SRC_JPG = Path("/usr/local/google/home/averyn/Desktop/openness_and_standards_slide.jpg")
OUT_STRIP = Path("/usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/images/v4_openness_logos_strip.png")
BASE_SIZE_PT = 236.2204724409449

BLUE = "#4285F4"
CHARCOAL = "#202124"
BODY_TEXT = "#3C4043"
MUTED_GRAY = "#5F6368"
CARD_BG = "#F8F9FA"
CARD_BORDER = "#E8EAED"
WHITE = "#FFFFFF"


def run_cmd(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(cmd)}\nSTDERR: {res.stderr}\nSTDOUT: {res.stdout}")
    return res.stdout


def utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def build_logo_strip() -> None:
    """Extracts the 9 ecosystem icons from openness_and_standards_slide.jpg onto a crisp Cloudstyle pill strip."""
    src = Image.open(SRC_JPG).convert("RGBA")
    # 9 icon boxes in the 960x540 source image: y=414..464 (50x50), x centers spaced across
    icon_x_starts = [62, 160, 258, 356, 457, 555, 653, 750, 849]
    y_start = 414
    box_size = 50

    # Create high-res strip (2592 x 160 px -> 1296 x 80 PT @ 2x)
    W, H = 2592, 160
    strip = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    draw = ImageDraw.Draw(strip)

    # Outer Cloudstyle rounded pill (#F8F9FA fill, #E8EAED border)
    draw.rounded_rectangle(
        [2, 2, W - 3, H - 3],
        radius=36,
        fill=(248, 249, 250, 255),
        outline=(232, 234, 237, 255),
        width=3,
    )

    labels = [
        "Gemini CLI",
        "Flutter",
        "Istio",
        "TensorFlow",
        "Go",
        "Python",
        "Android",
        "Hugging Face",
        "Kubernetes",
    ]

    # Rounded mask for each 104x104 upscaled icon
    icon_target = 104
    mask = Image.new("L", (icon_target, icon_target), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle([0, 0, icon_target - 1, icon_target - 1], radius=22, fill=255)

    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 21)
    except Exception:
        font = ImageFont.load_default()

    # Space the 9 icon+label pairs evenly across W=2592
    margin_x = 56
    slot_w = (W - 2 * margin_x) / 9.0
    for idx, (ix, lbl) in enumerate(zip(icon_x_starts, labels)):
        crop = src.crop((ix, y_start, ix + box_size, y_start + box_size)).resize(
            (icon_target, icon_target), Image.Resampling.LANCZOS
        )
        slot_x = int(margin_x + idx * slot_w)
        iy = (H - icon_target) // 2
        # Draw subtle border behind icon
        draw.rounded_rectangle(
            [slot_x - 2, iy - 2, slot_x + icon_target + 1, iy + icon_target + 1],
            radius=24,
            fill=(255, 255, 255, 255),
            outline=(218, 220, 224, 255),
            width=2,
        )
        strip.paste(crop, (slot_x, iy), mask)
        # Draw label to the right of the icon
        tx = slot_x + icon_target + 12
        # Split 2-word labels onto 2 lines if needed so they fit comfortably
        if " " in lbl:
            lines = lbl.split(" ")
            draw.text((tx, H // 2 - 22), lines[0], fill=(60, 64, 67, 255), font=font)
            draw.text((tx, H // 2 + 2), lines[1], fill=(60, 64, 67, 255), font=font)
        else:
            draw.text((tx, H // 2 - 11), lbl, fill=(60, 64, 67, 255), font=font)

    OUT_STRIP.parent.mkdir(parents=True, exist_ok=True)
    strip.convert("RGB").save(OUT_STRIP, "PNG", optimize=True)
    print(f"Saved logo strip to {OUT_STRIP}")


def add_styled_textbox(
    ops: list[dict],
    slide_id: str,
    box_id: str,
    text: str,
    x: float,
    y: float,
    width: float,
    height: float,
    font_size: float,
    bold: bool,
    color: str,
    font_family: str = "Google Sans",
    alignment: str = "left",
    content_alignment: str = "TOP",
    highlight_phrase: str | None = None,
    highlight_color: str = BLUE,
) -> None:
    ops.append({
        "op": "add-textbox",
        "slide": slide_id,
        "id": box_id,
        "text": text,
        "x": x,
        "y": y,
        "width": width,
        "height": height,
        "font_size": font_size,
        "bold": bold,
        "color": color,
        "font_family": font_family,
        "alignment": alignment,
        "content_alignment": content_alignment,
    })
    ops.append({
        "op": "style-text",
        "element": box_id,
        "font_size": font_size,
        "bold": bold,
        "color": color,
        "font_family": font_family,
    })
    if highlight_phrase and highlight_phrase in text:
        idx = text.index(highlight_phrase)
        start_u16 = utf16_len(text[:idx])
        end_u16 = start_u16 + utf16_len(highlight_phrase)
        ops.append({
            "op": "style-text",
            "element": box_id,
            "start": start_u16,
            "end": end_u16,
            "color": highlight_color,
            "bold": bold,
            "font_size": font_size,
            "font_family": font_family,
        })


def add_cloudstyle_card_bg(
    ops: list[dict],
    slide_id: str,
    card_id: str,
    x: float,
    y: float,
    width: float,
    height: float,
) -> None:
    ops.append({
        "op": "add-shape",
        "slide": slide_id,
        "id": card_id,
        "shape_type": "ROUND_RECTANGLE",
        "x": x,
        "y": y,
        "width": width,
        "height": height,
        "background_color": CARD_BG,
    })
    ops.append({
        "op": "style-shape",
        "element": card_id,
        "background_color": CARD_BG,
        "outline_color": CARD_BORDER,
        "outline_weight": 1.0,
    })


def add_circular_badge(
    ops: list[dict],
    slide_id: str,
    badge_id: str,
    label: str,
    x: float,
    y: float,
    size: float = 36.0,
    font_size: float = 15.0,
) -> None:
    ops.append({
        "op": "add-shape",
        "slide": slide_id,
        "id": badge_id,
        "shape_type": "ELLIPSE",
        "x": x,
        "y": y,
        "width": size,
        "height": size,
        "background_color": BLUE,
    })
    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id=f"{badge_id}_lbl",
        text=label,
        x=x - 3.0,
        y=y,
        width=size + 6.0,
        height=size,
        font_size=font_size,
        bold=True,
        color=WHITE,
        font_family="Google Sans",
        alignment="center",
        content_alignment="MIDDLE",
    )


def main() -> None:
    build_logo_strip()

    title = "Openness and Standards – Cloudstyle Slide (v4)"
    # reuse existing
    m = re.search(r"([a-zA-Z0-9_-]{25,})", copy_out)
    if False:
        raise RuntimeError(f"Could not parse presentation ID from: {copy_out}")
    pres_id = "1HpW37FS4hYRJNx0LwjG3fPqZNGa9dZ3QBKlX-9D-FZY"
    print(f"Created presentation: {pres_id}")

    ast = json.loads(run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"]))
    existing_slides = [s["objectId"] for s in ast.get("slides", [])]

    slide_id = "v4_slide_openness_standards"
    reqs = [
        {
            "createSlide": {
                "objectId": slide_id,
                "insertionIndex": 0,
                "slideLayoutReference": {"layoutId": "h57c6b61f997b5f7c_1_3066"},
            }
        }
    ]
    for old_sid in existing_slides:
        reqs.append({"deleteObject": {"objectId": old_sid}})

    raw_path = Path("/tmp/openness_init_raw.json")
    raw_path.write_text(json.dumps({"requests": reqs}, indent=2))
    run_cmd([GSLIDES_BIN, "mutate", "raw-batch", pres_id, "-f", str(raw_path)])

    ops: list[dict] = []
    ops.append({"op": "set-background", "slide": slide_id, "color": WHITE})

    # Title & Subtitle
    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id="open_title",
        text="Openness and Standards",
        x=72.0,
        y=40.0,
        width=1296.0,
        height=58.0,
        font_size=42.0,
        bold=True,
        color=CHARCOAL,
        font_family="Google Sans",
        highlight_phrase="Standards",
        highlight_color=BLUE,
    )
    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id="open_subtitle",
        text="Built-in interoperability across open-source foundations, tools, languages, marketplaces, and agent protocols",
        x=72.0,
        y=104.0,
        width=1296.0,
        height=38.0,
        font_size=20.0,
        bold=False,
        color=MUTED_GRAY,
        font_family="Google Sans",
    )

    # 5-column layout (x=72..1368, col_w=246.4, gap=16.0)
    col_w = 246.4
    gap = 16.0
    col_xs = [round(72.0 + i * (col_w + gap), 1) for i in range(5)]

    # Card backgrounds first
    # Col 0: Organizations (full height)
    add_cloudstyle_card_bg(ops, slide_id, "open_card_org", col_xs[0], 156.0, col_w, 476.0)
    # Col 1: Platforms & tools (full height)
    add_cloudstyle_card_bg(ops, slide_id, "open_card_plat", col_xs[1], 156.0, col_w, 476.0)
    # Col 2 Top: Operating systems
    add_cloudstyle_card_bg(ops, slide_id, "open_card_os", col_xs[2], 156.0, col_w, 200.0)
    # Col 2 Bottom: Languages
    add_cloudstyle_card_bg(ops, slide_id, "open_card_lang", col_xs[2], 372.0, col_w, 260.0)
    # Col 3: Marketplaces (full height)
    add_cloudstyle_card_bg(ops, slide_id, "open_card_mkt", col_xs[3], 156.0, col_w, 476.0)
    # Col 4: Protocols & formats (full height)
    add_cloudstyle_card_bg(ops, slide_id, "open_card_proto", col_xs[4], 156.0, col_w, 476.0)

    cards_spec = [
        (
            "01",
            "org",
            col_xs[0],
            156.0,
            476.0,
            "Organizations",
            14.5,
            [
                "• CHIPS Alliance",
                "• Cloud Native Computing Foundation",
                "• Eclipse Foundation",
                "• Free Software Foundation Europe",
                "• GDAL (Geospatial Data Abstraction)",
                "• GNOME Foundation",
                "• Kotlin Foundation",
                "• Linux Foundation",
                "• OWASP",
                "• Python Software Foundation",
                "• R Consortium",
                "• Rust Foundation",
            ],
        ),
        (
            "02",
            "plat",
            col_xs[1],
            156.0,
            476.0,
            "Platforms & tools",
            15.5,
            [
                "• Apache Beam",
                "• Bazel",
                "• Chromium",
                "• Forseti Security",
                "• Gemini CLI",
                "• Gerrit",
                "• Istio",
                "• Knative",
                "• Kubernetes",
                "• Open Health Stack",
                "• TensorFlow",
            ],
        ),
        (
            "03",
            "os",
            col_xs[2],
            156.0,
            200.0,
            "Operating systems",
            16.0,
            [
                "• Android",
                "• ChromiumOS",
                "• Fuchsia",
            ],
        ),
        (
            "04",
            "lang",
            col_xs[2],
            372.0,
            260.0,
            "Languages",
            16.0,
            [
                "• Angular",
                "• Dart",
                "• Flutter",
                "• Go",
                "• Java / JavaScript",
                "• Python",
            ],
        ),
        (
            "05",
            "mkt",
            col_xs[3],
            156.0,
            476.0,
            "Marketplaces",
            16.0,
            [
                "• Vertex AI Model Garden",
                "• Open VSX Registry",
                "• Google Cloud Marketplace",
                "• Hugging Face",
                "• Chrome Web Store",
            ],
        ),
        (
            "06",
            "proto",
            col_xs[4],
            156.0,
            476.0,
            "Protocols & formats",
            16.0,
            [
                "• /Commands",
                "• A2A (Agent2Agent)",
                "• A2P",
                "• A2UI",
                "• AGENTS.md",
                "• MCP (Model Context Protocol)",
                "• SKILLS.md",
            ],
        ),
    ]

    for badge_lbl, key, cx, cy, ch, hdr_text, body_fs, bullets in cards_spec:
        add_circular_badge(
            ops,
            slide_id=slide_id,
            badge_id=f"open_bdg_{key}",
            label=badge_lbl,
            x=cx + 16.0,
            y=cy + 16.0,
            size=34.0,
            font_size=14.0,
        )
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"open_hdr_{key}",
            text=hdr_text,
            x=cx + 56.0,
            y=cy + 14.0,
            width=col_w - 68.0,
            height=38.0,
            font_size=19.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
            content_alignment="MIDDLE",
        )
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"open_body_{key}",
            text="\n".join(bullets),
            x=cx + 16.0,
            y=cy + 60.0,
            width=col_w - 32.0,
            height=ch - 72.0,
            font_size=body_fs,
            bold=False,
            color=BODY_TEXT,
            font_family="Google Sans Text",
        )

    # Footer
    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id="open_ftr_left",
        text="Google Cloud | Google Developer Experience",
        x=72.0,
        y=756.0,
        width=480.0,
        height=26.0,
        font_size=16.0,
        bold=False,
        color=MUTED_GRAY,
        font_family="Google Sans",
    )
    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id="open_ftr_right",
        text="Proprietary & Confidential",
        x=820.0,
        y=756.0,
        width=420.0,
        height=26.0,
        font_size=16.0,
        bold=False,
        color=MUTED_GRAY,
        font_family="Google Sans",
        alignment="right",
    )

    batch_path = Path("/tmp/openness_batch.json")
    batch_path.write_text(json.dumps(ops, indent=2))
    run_cmd([GSLIDES_BIN, "mutate", "batch", pres_id, "-f", str(batch_path)])

    # Insert bottom ecosystem logo strip
    before_ast = json.loads(run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"]))
    before_ids = {el["objectId"] for el in before_ast["slides"][0].get("pageElements", [])}
    run_cmd([
        GSLIDES_BIN,
        "mutate",
        "insert-image-from-file",
        pres_id,
        "--slide",
        slide_id,
        "--file",
        str(OUT_STRIP),
    ])
    after_ast = json.loads(run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"]))
    new_img_el = None
    for el in after_ast["slides"][0].get("pageElements", []):
        if el["objectId"] not in before_ids and "image" in el:
            new_img_el = el
            break
    if new_img_el:
        img_id = new_img_el["objectId"]
        w_emu = new_img_el.get("size", {}).get("width", {}).get("magnitude", 3000000)
        h_emu = new_img_el.get("size", {}).get("height", {}).get("magnitude", 3000000)
        base_w_pt = w_emu / 12700.0
        base_h_pt = h_emu / 12700.0
        resize_ops = [{
            "op": "resize-element",
            "element": img_id,
            "x": 72.0,
            "y": 648.0,
            "width": round(1296.0 / base_w_pt, 6),
            "height": round(80.0 / base_h_pt, 6),
        }]
        Path("/tmp/openness_img_resize.json").write_text(json.dumps(resize_ops, indent=2))
        run_cmd([GSLIDES_BIN, "mutate", "batch", pres_id, "-f", "/tmp/openness_img_resize.json"])

    notes = (
        "Main Takeaway: Google Cloud anchors its agentic platform in open-source foundations, open model gardens, and open agent protocols.\n\n"
        "Storylines:\n"
        "• Enterprise leaders want the performance of an integrated AI stack without proprietary lock-in across models, IDEs, or cloud runtimes.\n"
        "• We contribute to and build upon CNCF, Linux Foundation, OWASP, Kubernetes, Istio, Gerrit, Go, Flutter, and Vertex AI Model Garden.\n"
        "• Open agent interoperability standards – including MCP, A2A, A2P, A2UI, AGENTS.md, and SKILLS.md – ensure agents collaborate across ecosystems.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do open protocols like MCP and A2A reduce integration maintenance for enterprise platform teams?\n"
        "• A: Standardized tool and agent protocols let teams register once in Agent Registry and connect across Google Antigravity, Gemini CLI, and third-party harnesses.\n"
        "• Q: How does Google Cloud secure open-source packages and open models in regulated environments?\n"
        "• A: Assured Open Source Software, Vertex AI Model Garden security scanning, and Agent Gateway policy controls govern open components end to end."
    )
    run_cmd([GSLIDES_BIN, "mutate", "set-notes", pres_id, "--slide", slide_id, "--text", notes])

    thumb_path = "/tmp/openness_and_standards_cloudstyle.png"
    run_cmd([GSLIDES_BIN, "readonly", "export-thumbnail", pres_id, thumb_path, "--slide", slide_id])
    print(f"SUCCESS! Presentation ID: {pres_id}")
    print(f"URL: https://docs.google.com/presentation/d/{pres_id}/edit#slide=id.{slide_id}")
    print(f"Thumbnail: {thumb_path}")


if __name__ == "__main__":
    main()
