"""Bulk mode: process every document in a folder.

    python main_bulk.py <docs_folder> [root_output_folder]
"""
import argparse
import re
from pathlib import Path

from core.doc_to_pdf import CONVERTIBLE_SUFFIXES
from utils.config import TFGC_MODEL_PATH

from main import run

SUPPORTED_SUFFIXES = CONVERTIBLE_SUFFIXES | {".pdf"}


def parse_args():
    parser = argparse.ArgumentParser(
        description="Extract tables and figures from every document in a folder. "
                    "Each document gets its own subfolder under the output root."
    )
    parser.add_argument("input_dir", type=Path,
                        help="Folder containing the documents to process (PDF, DOCX, PPTX, ...).")
    parser.add_argument("output_dir", type=Path, nargs="?", default=Path("output"),
                        help="Root folder for the results (default: output/). "
                             "sample_1.pdf lands in <root>/sample_1/.")
    parser.add_argument("--model", type=Path, default=Path(TFGC_MODEL_PATH),
                        help="YOLO weights for the table/figure detector "
                             f"(default: {TFGC_MODEL_PATH}).")
    parser.add_argument("--map", action="store_true",
                        help="Write map.md in every document's output folder: each crop "
                             "with its caption, relative path and figure/table number.")
    return parser.parse_args()


def find_documents(input_dir):
    """Top-level files in input_dir that this tool can handle, in name order."""
    return sorted(
        path for path in input_dir.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES
    )


def build_root_map(root_output, doc_stems):
    """Combine every document's map.md into one map.md at the output root.

    Each document's tables and figures sit under a heading named after it, and
    its crop paths are prefixed with the document folder so they resolve from
    the root.
    """
    sections = []
    for stem in doc_stems:
        doc_map = root_output / stem / "map.md"
        if not doc_map.is_file():
            continue
        body = []
        for line in doc_map.read_text().splitlines():
            if line.startswith("# "):
                continue  # per-document title; the document heading replaces it
            if line.startswith("## "):
                body.append("#" + line)  # Tables/Figures become third level
                continue
            if line.startswith("| ") and line.count("|") >= 4:
                cells = re.split(r"(?<!\\)\|", line.strip())
                path_cell = cells[2].strip() if len(cells) > 3 else ""
                if re.match(r"[a-z_]+s/", path_cell):
                    cells[2] = f" {stem}/{path_cell} "
                    line = "|".join(cells)
            body.append(line)
        if any(line.startswith("### ") for line in body):
            sections.append(f"## {stem}\n" + "\n".join(body).strip())

    if not sections:
        return None

    root_map = root_output / "map.md"
    root_map.write_text("# Caption map\n\n" + "\n\n".join(sections) + "\n")
    print(f"Root map.md written ({len(sections)} document(s)) -> {root_map}")
    return root_map


def main():
    args = parse_args()

    if not args.input_dir.is_dir():
        raise SystemExit(f"Folder not found: {args.input_dir}")

    documents = find_documents(args.input_dir)
    if not documents:
        supported = ", ".join(sorted(SUPPORTED_SUFFIXES))
        raise SystemExit(f"No supported documents found in {args.input_dir} (looking for: {supported})")

    print(f"{len(documents)} document(s) found in {args.input_dir}")

    succeeded, failed = [], []
    processed_stems = set()
    for doc_path in documents:
        if doc_path.stem in processed_stems:
            # Two files mapping to the same output folder would mix their results.
            print(f"\n=== Skipping {doc_path.name}: '{doc_path.stem}' was already processed ===")
            failed.append((doc_path.name, "duplicate output name"))
            continue

        print(f"\n=== {doc_path.name} ===")
        try:
            run(doc_path, args.output_dir / doc_path.stem, args.model, make_map=args.map)
            succeeded.append(doc_path.name)
            # Only a successful run claims the name, so a same-named file gets
            # its chance if this one failed.
            processed_stems.add(doc_path.stem)
        except (SystemExit, Exception) as error:
            message = error if isinstance(error, SystemExit) else f"{type(error).__name__}: {error}"
            print(f"FAILED: {message}")
            failed.append((doc_path.name, message))

    print(f"\nFinished: {len(succeeded)} ok, {len(failed)} failed.")
    for name, reason in failed:
        print(f"  - {name}: {reason}")

    if args.map:
        build_root_map(args.output_dir, sorted(processed_stems))


if __name__ == "__main__":
    main()
