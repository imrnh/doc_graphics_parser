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

Crops are named `p<page>_<fig|tab><n>.jpg` (for example `p7_tab1.jpg` = first
table on page 7), so you can tell what each block is without opening it.

If a second model is present, one more pass runs over the cleaned pages and adds:

```
├── mecr_blocks/      blocks found by the second pass
└── pages_no_mecr/    pages after both passes
```

## Bulk mode

Point it at a folder instead of a single file and every supported document
inside gets the same treatment:

```
python main_bulk.py ./papers ./parsed_output
```

- `./papers` — folder with the documents (PDF, DOCX, PPTX, ...)
- `./parsed_output` — root folder for the results. Each document lands in its
  own subfolder named after it, e.g. `sample_1.pdf` produces
  `parsed_output/sample_1/{pages, tables, figures, pages_no_tfgc}/`

One broken document doesn't stop the batch — failures are reported in a
summary at the end, and two files that would share an output name (like
`sample_1.pdf` and `sample_1.docx`) get skipped with a warning.

## Caption map

Add `--map` (works with both `main.py` and `main_bulk.py`) to write a
`map.md` into each document's output folder. It is a caption index: two
markdown tables, one for tables and one for figures, with the caption text,
the relative path to the crop, and the caption number where one could be
found:

```
python main.py paper.pdf ./out --map
python main_bulk.py ./papers ./parsed_output --map
```

Captions are read from the PDF's own text layer (no OCR), so it is fast and
CPU-only. Pages without a text layer (scans) get a blank caption, and a few
long captions may come out slightly cut — good enough to know what each
crop is and where it lives.

In bulk mode, `--map` additionally writes a combined `map.md` at the output
root: every document's tables and figures under a heading named after it,
with the crop paths pointing from the root folder.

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
