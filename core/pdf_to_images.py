from pathlib import Path

from pdf2image import convert_from_path

# Render resolution. The caption map relies on this to convert pixel
# coordinates back to PDF points, so don't change it casually.
RENDER_DPI = 200


def create_output_dirs(output_dir):
    """Create the folder layout for one run and return the paths used by the pipeline."""
    output_dir = Path(output_dir)
    directories = {
        "root": output_dir,
        "pages": output_dir / "pages",
        "tables": output_dir / "tables",
        "figures": output_dir / "figures",
        "pages_no_tfgc": output_dir / "pages_no_tfgc",
    }
    for dir_path in directories.values():
        dir_path.mkdir(parents=True, exist_ok=True)

    return directories


def extract_pages(pdf_path, directories):
    """Render every PDF page to a JPEG inside directories['pages']."""
    images = convert_from_path(str(pdf_path), dpi=RENDER_DPI)

    for idx, image in enumerate(images, start=1):
        image.save(directories["pages"] / f"{idx}.jpg", "JPEG")

    print(f"  {len(images)} page(s) rendered to {directories['pages']}")
