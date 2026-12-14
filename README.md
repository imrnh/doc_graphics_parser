# doc_graphics_parser

Cut the tables and figures out of a document.

You give it a file and an output folder. PDFs are used as-is; DOCX, PPTX, ODT
and similar formats are converted to PDF first (via LibreOffice). Then every
page is rendered to an image, a YOLO model finds tables and figures, each
detected block is saved as its own image, and a copy of every page with the
detected blocks blanked out is written alongside.

One bit of jargon: **tfgc** is the code's short name for the table and figure
crops. You'll see it in the folder names below.

## Usage

```
python main.py report.docx [output_folder]
```

- `report.docx` — the file to process. A PDF goes straight in; DOCX, PPTX, ODT,
  RTF, XLS and friends are converted to PDF first.
- `output_folder` — optional. Leave it out and results go to
  `output/<file name>/` (so `sample_report.docx` lands in
  `output/sample_report/`). Use a fresh folder per file; existing files are not
  cleaned up.
- `--model path/to/weights.pt` — optional, to run different detector weights

What you get:

```
output/
├── pages/            every PDF page, rendered as a JPEG
├── tables/           crops the model labelled as tables
├── figures/          crops the model labelled as figures
└── pages_no_tfgc/    the pages with detected blocks removed
```

Crops are named `<n>_<class>__<page>.jpg` (for example `0_Table__7.jpg`), so you
can tell what each block is without opening it.

If a second model is present, one more pass runs over the cleaned pages and adds:

```
├── mecr_blocks/      blocks found by the second pass
└── pages_no_mecr/    pages after both passes
```

## Setup

You need Python 3, [poppler](https://poppler.freedesktop.org/) (pdf2image shells
out to it), and the model weights. LibreOffice is only needed if you feed it
non-PDF documents.

```
pip install -r requirements.txt
```

Poppler (always required):

- Ubuntu/Debian: `sudo apt install poppler-utils`
- macOS: `brew install poppler`
- Windows: grab a poppler build and add its `bin/` folder to your PATH

LibreOffice (only for DOCX/PPTX/... inputs):

- Ubuntu/Debian: `sudo apt install libreoffice`
- macOS: `brew install --cask libreoffice`

Model weights go in `lib/models/`:

- `tfgc_yolov26l.pt` — required, the table/figure detector
- `mecr_y8e_v1.pt` — optional, enables the second pass (skipped when absent)

GPU is used automatically when torch sees one, otherwise it falls back to CPU.

`yolo_training_notebook.ipynb` contains the training workflow for the models.
