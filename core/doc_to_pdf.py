import shutil
import subprocess
from pathlib import Path

# Office formats LibreOffice can convert to PDF.
CONVERTIBLE_SUFFIXES = {".doc", ".docx", ".ppt", ".pptx", ".odt", ".ods", ".odp", ".rtf", ".xls", ".xlsx"}


def ensure_pdf(input_path, work_dir):
    """Return a PDF version of the input document.

    PDFs pass straight through. Anything else that LibreOffice can read
    (DOCX, PPTX, ODT, ...) is converted into work_dir first, so the rest of
    the pipeline only ever deals with PDFs.
    """
    input_path = Path(input_path)
    suffix = input_path.suffix.lower()

    if suffix == ".pdf":
        return input_path

    if suffix not in CONVERTIBLE_SUFFIXES:
        supported = ", ".join(sorted(CONVERTIBLE_SUFFIXES))
        raise SystemExit(f"Unsupported input '{input_path.name}'. Pass a PDF or one of: {supported}")

    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice is None:
        raise SystemExit(
            "Converting documents to PDF needs LibreOffice. Install it "
            "(e.g. 'sudo apt install libreoffice') or convert the file to PDF yourself."
        )

    # A dedicated profile avoids LibreOffice's single-instance lock when
    # several conversions run at the same time.
    result = subprocess.run(
        [soffice, "--headless", f"-env:UserInstallation=file://{work_dir}/lo_profile",
         "--convert-to", "pdf", "--outdir", str(work_dir), str(input_path)],
        capture_output=True, text=True, timeout=300,
    )

    converted_path = Path(work_dir) / f"{input_path.stem}.pdf"
    if not converted_path.is_file():
        detail = result.stderr.strip() or result.stdout.strip()
        raise SystemExit(f"LibreOffice could not convert {input_path.name}:\n{detail}")

    return converted_path
