"""Build map.md - a caption index of every extracted table and figure.

Reads the block manifest written during detection and looks up caption text in
the PDF's own text layer (exact text, no OCR - works for any PDF with a text
layer). Scanned pages without a text layer produce blank captions.
"""
import json
import re
from pathlib import Path

import pymupdf

from core.pdf_to_images import RENDER_DPI

# A caption line starts with its label: "Table 2", "Fig. 3", "Figure A.1",
# "Algorithm 1", ... The number may carry an appendix/supplement letter.
LABEL_RE = re.compile(
    r"^\s*(fig(?:ure)?|tab(?:le)?|scheme|chart|alg(?:orithm)?)\.?\s*(\d+|[A-Za-z]\.?\d+)\b",
    re.IGNORECASE,
)

# Label kinds considered native for each detected class.
PREFERRED_KINDS = {
    "table": {"tab"},
    "figure": {"fig", "scheme", "chart"},
}

# Slack (PDF points) around a detected box that still counts as "inside".
EDGE_SLACK_PT = 6.0

# When a block contains no label line at all (tight detection), look this many
# points above/below the box for the caption.
OUTSIDE_BAND_PT = 40.0

# A wrapped caption line sits this close to the previous one (in line heights).
WRAP_GAP_LINE_HEIGHTS = 0.7

# A caption that hangs below the block (the detection cut through it) may
# extend this far below the block's bottom edge, in label line heights.
CAPTION_TAIL_BELOW_BLOCK_LINE_HEIGHTS = 6.0

# A line counts as belonging to a block only if at least this fraction of its
# width lies inside the block's horizontal range (keeps neighbouring column
# captions out).
MIN_HORIZ_COVER = 0.5

MAP_FILENAME = "map.md"


def _line_text(line):
    """Join a line's spans, respecting hyphenation and existing spaces."""
    text = ""
    for span in line["spans"]:
        piece = span["text"]
        if not piece:
            continue
        if text and not text.endswith((" ", "-", "–", "—")) and not piece.startswith((" ", ".", ",", ")", "]")):
            text += " "
        text += piece
    return text.strip()


def _page_lines(page):
    """All text lines of a page as (index, rect, text), top-to-bottom."""
    lines = []
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:  # text blocks only
            continue
        for line in block["lines"]:
            text = _line_text(line)
            if text:
                lines.append((pymupdf.Rect(line["bbox"]), text))
    lines.sort(key=lambda item: item[0].y0)
    return lines


def _horiz_cover(rect, block_rect):
    """Fraction of the line's width that lies inside the block's x-range."""
    overlap = min(rect.x1, block_rect.x1) - max(rect.x0, block_rect.x0)
    width = rect.x1 - rect.x0
    return overlap / width if width > 0 else 0.0


def _label_info(text, block_class):
    """Parse a caption label from the start of a line, or return None."""
    match = LABEL_RE.match(text)
    if not match:
        return None

    kind = match.group(1).lower()
    kind = "fig" if kind.startswith("fig") else kind
    kind = "tab" if kind.startswith("tab") else kind
    return {
        "kind": kind,
        "number": match.group(2),
        "preferred": kind in PREFERRED_KINDS.get(block_class, set()),
    }


def _clean_caption(text):
    return " ".join(text.split()).replace("|", "\\|")


def _find_caption(lines, block_rect, block_class, used):
    """Find the caption for one detected block.

    Returns (caption, number). Looks for label lines lying inside the block
    region (the model captures the caption with the content). Prefers the
    label type matching the block class, then the line nearest the block's
    top or bottom edge. Wrapped caption lines are absorbed when the caption
    sits at the bottom of the block; at the top they are skipped because the
    next lines below are usually the table body itself.
    """
    candidates = []
    block_center_x = (block_rect.x0 + block_rect.x1) / 2
    for idx, (rect, text) in enumerate(lines):
        if idx in used or not rect.intersects(block_rect):
            continue
        if _horiz_cover(rect, block_rect) < MIN_HORIZ_COVER:
            continue
        info = _label_info(text, block_class)
        if info is None:
            continue
        distance = min(abs(rect.y0 - block_rect.y0), abs(block_rect.y1 - rect.y1))
        # Tie-break same-height labels (two-column figures) by column position.
        center_offset = abs((rect.x0 + rect.x1) / 2 - block_center_x)
        candidates.append((0 if info["preferred"] else 1, distance, center_offset,
                           idx, rect, text, info["number"]))

    if not candidates:
        # Fallback for tight detections: the caption may sit just outside the
        # box. Look in a thin band above and below, requiring horizontal overlap.
        for idx, (rect, text) in enumerate(lines):
            if idx in used:
                continue
            overlaps_x = min(rect.x1, block_rect.x1) - max(rect.x0, block_rect.x0)
            if overlaps_x <= 0:
                continue
            above = block_rect.y0 - rect.y1
            below = rect.y0 - block_rect.y1
            gap = above if 0 <= above <= OUTSIDE_BAND_PT else below if 0 <= below <= OUTSIDE_BAND_PT else None
            if gap is None:
                continue
            info = _label_info(text, block_class)
            if info is None:
                continue
            candidates.append((0 if info["preferred"] else 1, gap, idx, rect, text, info["number"]))

    if not candidates:
        return "", None

    *_, label_idx, label_rect, label_text, number = min(candidates, key=lambda c: c[:3])
    parts = [_clean_caption(label_text)]
    used.add(label_idx)

    label_height = label_rect.y1 - label_rect.y0
    label_center_x = (label_rect.x0 + label_rect.x1) / 2
    label_width = label_rect.x1 - label_rect.x0

    def _same_column(rect):
        """Same column as the label line: starts within its x-span, or is
        centered on it (centered captions). Excludes neighbouring columns."""
        if label_rect.x0 - 5 <= rect.x0 <= label_rect.x1 + 2:
            return True
        return abs((rect.x0 + rect.x1) / 2 - label_center_x) <= 0.5 * label_width

    caption_at_bottom = label_rect.y0 > (block_rect.y0 + block_rect.y1) / 2
    if caption_at_bottom:
        last_bottom = label_rect.y1
        for idx, (rect, text) in enumerate(lines):
            if idx in used or rect.y0 <= label_rect.y0:
                continue
            if rect.y0 - last_bottom > WRAP_GAP_LINE_HEIGHTS * label_height:
                break
            if LABEL_RE.match(text):
                break
            if not _same_column(rect):
                continue
            # Only absorb lines that belong to the block: mostly inside it
            # horizontally, inside it or hanging just below its edge vertically
            # (detections sometimes cut through a bottom caption).
            if _horiz_cover(rect, block_rect) < MIN_HORIZ_COVER:
                continue
            if not (rect.intersects(block_rect)
                    or 0 <= rect.y0 - block_rect.y1
                    <= CAPTION_TAIL_BELOW_BLOCK_LINE_HEIGHTS * label_height):
                continue
            parts.append(_clean_caption(text))
            used.add(idx)
            last_bottom = rect.y1

    caption = " ".join(parts)
    # A period may arrive as its own PDF line/span ("token" + "."); close it up.
    caption = re.sub(r"\s+([.,;:!?])", r"\1", caption)
    return caption, number


def build_map(directories, pdf_path):
    """Write map.md into the output folder and return its path (or None)."""
    root_dir = Path(directories["root"])
    manifest_path = root_dir / "blocks.json"
    if not manifest_path.is_file():
        print("  No block manifest found, skipping caption map")
        return None

    manifest = json.loads(manifest_path.read_text())
    if not manifest:
        print("  No tables or figures detected, skipping caption map")
        return None

    scale = RENDER_DPI / 72.0  # pixel box -> PDF point box
    rows = {"table": [], "figure": []}
    lines_by_page = {}
    used_by_page = {}

    with pymupdf.open(str(pdf_path)) as doc:
        for entry in manifest:
            page_index = int(Path(entry["page"]).stem) - 1
            if page_index >= len(doc):
                continue
            page = doc[page_index]

            if entry["page"] not in lines_by_page:
                lines_by_page[entry["page"]] = _page_lines(page)
                used_by_page[entry["page"]] = set()
            lines = lines_by_page[entry["page"]]

            x1, y1, x2, y2 = entry["box"]
            block_rect = pymupdf.Rect(x1 / scale - EDGE_SLACK_PT, y1 / scale - EDGE_SLACK_PT,
                                      x2 / scale + EDGE_SLACK_PT, y2 / scale + EDGE_SLACK_PT)

            caption, number = _find_caption(lines, block_rect, entry["class"], used_by_page[entry["page"]])
            rows.setdefault(entry["class"].lower(), []).append((caption, entry["crop"], number or ""))

    lines_out = ["# Caption map", ""]
    for section in ("table", "figure"):
        if section not in rows:
            continue
        lines_out += [f"## {section.capitalize()}s", "",
                      "| Caption | Path | Number |", "|---|---|---|"]
        for caption, crop_path, number in rows[section]:
            lines_out.append(f"| {caption} | {crop_path} | {number} |")
        lines_out.append("")

    map_path = root_dir / MAP_FILENAME
    map_path.write_text("\n".join(lines_out))

    counts = ", ".join(f"{len(v)} {k}s" for k, v in rows.items())
    print(f"  {MAP_FILENAME} written ({counts})")
    return map_path
