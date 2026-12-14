import argparse
import tempfile
from pathlib import Path

from core.doc_to_pdf import ensure_pdf
from core.pdf_to_images import create_output_dirs, extract_pages
from core.tfgc_inf import tfgc_extraction, process_tfgc_output
from core.mecr_inf import mecr_extraction, process_mecr_output
from utils.config import TFGC_MODEL_PATH, MECR_MODEL_PATH


def parse_args():
    parser = argparse.ArgumentParser(
        description="Detect and extract tables and figures from a PDF or document."
    )
    parser.add_argument("input_path", type=Path,
                        help="Path to a PDF, or a document (DOCX, PPTX, ODT, ...) "
                             "that gets converted to PDF first.")
    parser.add_argument("output_dir", type=Path, nargs="?", default=None,
                        help="Folder for the results (created if missing; use a fresh folder per file). "
                             "Defaults to output/<file name>/.")
    parser.add_argument("--model", type=Path, default=Path(TFGC_MODEL_PATH),
                        help="YOLO weights for the table/figure detector "
                             f"(default: {TFGC_MODEL_PATH}).")
    return parser.parse_args()


def main():
    args = parse_args()

    if not args.input_path.is_file():
        raise SystemExit(f"File not found: {args.input_path}")

    output_dir = args.output_dir or Path("output") / args.input_path.stem
    directories = create_output_dirs(output_dir)

    with tempfile.TemporaryDirectory(prefix="doc_graphics_parser_") as work_dir:
        pdf_path = ensure_pdf(args.input_path, Path(work_dir))
        if pdf_path != args.input_path:
            print(f"Converted {args.input_path.name} to PDF (LibreOffice)")

        print(f"[1/3] Rendering pages from {pdf_path.name}")
        extract_pages(pdf_path, directories)

        print("[2/3] Detecting tables and figures (TFGC)")
        tfgc_results = tfgc_extraction(args.model, directories)
        process_tfgc_output(tfgc_results, directories)

        if Path(MECR_MODEL_PATH).is_file():
            print("[3/3] Running second-pass detection (MECR)")
            mecr_results = mecr_extraction(directories)
            process_mecr_output(mecr_results, directories)
        else:
            print("[3/3] MECR model not found (lib/models/mecr_y8e_v1.pt), skipping second pass")

    print(f"Done. Results in {output_dir.resolve()}")


if __name__ == "__main__":
    main()
