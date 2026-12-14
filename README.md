# pdf_figure_parser

Cut the tables and figures out of a PDF.

You give it a PDF and an output folder. It renders every page to an image, runs a
YOLO model over the pages to find tables and figures, saves each detected block
as its own image, and also writes a copy of every page with the detected blocks
blanked out.

One bit of jargon: **tfgc** is the code's short name for the table and figure
crops. You'll see it in the folder names below.

## Usage

```
python main.py paper.pdf [output_folder]
```

- `paper.pdf` — the PDF to process
- `output_folder` — optional. Leave it out and results go to
  `output/<pdf name>/` (so `sample_paper.pdf` lands in
  `output/sample_paper/`). Use a fresh folder per PDF; existing files are not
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
out to it), and the model weights.

```
pip install -r requirements.txt
```

Poppler:

- Ubuntu/Debian: `sudo apt install poppler-utils`
- macOS: `brew install poppler`
- Windows: grab a poppler build and add its `bin/` folder to your PATH

Model weights go in `lib/models/`:

- `tfgc_yolov26l.pt` — required, the table/figure detector
- `mecr_y8e_v1.pt` — optional, enables the second pass (skipped when absent)

GPU is used automatically when torch sees one, otherwise it falls back to CPU.

`yolo_training_notebook.ipynb` contains the training workflow for the models.
