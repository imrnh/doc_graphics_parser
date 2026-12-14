"""Bulk mode: process every document in a folder.

    python main_bulk.py <docs_folder> [root_output_folder]
"""
import argparse
import os
import re
from pathlib import Path

from core.doc_to_pdf import CONVERTIBLE_SUFFIXES
from utils.config import TFGC_MODEL_PATH

from main import run

SUPPORTED_SUFFIXES = CONVERTIBLE_SUFFIXES | {".pdf"}

# When no output folder is given, results go into a folder with this name
# inside the scanned folder. It is always excluded from the scan, so running
# the tool twice never re-processes its own results.
DEFAULT_OUTPUT_DIRNAME = "__tfgc_extracted_outputs"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Extract tables and figures from every document in a folder. "
                    "Each document gets its own subfolder under the output root, "
                    "mirroring the input folder structure."
    )
    parser.add_argument("input_dir", type=Path,
                        help="Folder containing the documents to process (PDF, DOCX, PPTX, ...). "
                             "With --recursive, subfolders are scanned too.")
    parser.add_argument("output_dir", type=Path, nargs="?", default=None,
                        help=f"Root folder for the results (default: <input_dir>/{DEFAULT_OUTPUT_DIRNAME}/). "
                             "The input folder structure is mirrored inside: "
                             "papers/Attention/cat.pdf lands in <root>/Attention/cat/.")
    parser.add_argument("--model", type=Path, default=Path(TFGC_MODEL_PATH),
                        help="YOLO weights for the table/figure detector "
                             f"(default: {TFGC_MODEL_PATH}).")
    parser.add_argument("--map", action="store_true",
                        help="Write map.md in every document's output folder: each crop "
                             "with its caption, relative path and figure/table number.")
    parser.add_argument("--recursive", action="store_true",
                        help="Also scan all subfolders for documents, not just the "
                             "folder itself. Documents and subfolders are both "
                             "processed at every level.")
    parser.add_argument("--ignore", action="append", default=[],
                        help="Subfolder name to skip during the scan. Can be given "
                             f"multiple times. ('{DEFAULT_OUTPUT_DIRNAME}' is always skipped.)")
    return parser.parse_args()


def find_documents(input_dir, recursive=False, ignore_names=frozenset()):
    """Supported files under input_dir, in name order.

    Without recursive: only the files directly inside input_dir. With
    recursive: files at every level, descending into every subfolder except
    those named in ignore_names.
    """
    if not recursive:
        return sorted(
            path for path in input_dir.iterdir()
            if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES
        )

    documents = []
    for dirpath, dirnames, filenames in os.walk(input_dir):
        # Prune ignored folders so the walk never descends into them.
        dirnames[:] = sorted(name for name in dirnames if name not in ignore_names)
        for name in sorted(filenames):
            path = Path(dirpath) / name
            if path.suffix.lower() in SUPPORTED_SUFFIXES:
                documents.append(path)
    return sorted(documents)


def build_root_map(root_output, doc_rel_dirs):
    """Combine every document's map.md into one map.md at the output root.

    Each document's tables and figures sit under a heading named after its
    output folder (relative to the root), and its crop paths are prefixed
    with that folder so they resolve from the root.
    """
    sections = []
    for rel in doc_rel_dirs:
        doc_map = root_output / rel / "map.md"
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
                    cells[2] = f" {rel}/{path_cell} "
                    line = "|".join(cells)
            body.append(line)
        if any(line.startswith("### ") for line in body):
            sections.append(f"## {rel}\n" + "\n".join(body).strip())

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

    root_output = args.output_dir or args.input_dir / DEFAULT_OUTPUT_DIRNAME
    ignore_names = set(args.ignore) | {DEFAULT_OUTPUT_DIRNAME}

    documents = find_documents(args.input_dir, args.recursive, ignore_names)
    if not documents:
        supported = ", ".join(sorted(SUPPORTED_SUFFIXES))
        raise SystemExit(f"No supported documents found in {args.input_dir} (looking for: {supported})")

    scan_mode = "recursively" if args.recursive else "top-level only"
    print(f"{len(documents)} document(s) found in {args.input_dir} ({scan_mode})")

    succeeded, failed = [], []
    processed_dirs = set()
    for doc_path in documents:
        rel_name = doc_path.relative_to(args.input_dir)
        out_dir = root_output / rel_name.parent / doc_path.stem

        if out_dir in processed_dirs:
            # Two files mapping to the same output folder would mix their results.
            print(f"\n=== Skipping {rel_name}: its output folder was already claimed ===")
            failed.append((str(rel_name), "duplicate output name"))
            continue

        print(f"\n=== {rel_name} ===")
        try:
            run(doc_path, out_dir, args.model, make_map=args.map)
            succeeded.append(str(rel_name))
            # Only a successful run claims the folder, so a same-named file
            # gets its chance if this one failed.
            processed_dirs.add(out_dir)
        except (SystemExit, Exception) as error:
            message = error if isinstance(error, SystemExit) else f"{type(error).__name__}: {error}"
            print(f"FAILED: {message}")
            failed.append((str(rel_name), message))

    print(f"\nFinished: {len(succeeded)} ok, {len(failed)} failed.")
    for name, reason in failed:
        print(f"  - {name}: {reason}")

    if args.map:
        build_root_map(root_output,
                       sorted(path.relative_to(root_output).as_posix() for path in processed_dirs))


if __name__ == "__main__":
    main()
