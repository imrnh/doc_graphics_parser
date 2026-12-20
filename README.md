# `doc_graphics_parser`

Pull the tables and figures out of a document.


<img src="logo_gparser.jpeg">

Give it a PDF (or a DOCX, PPTX and similar file) and it will:

1. Turn every page of the document into an image.
2. Find the tables and figures on each page with a small AI model.
3. Save every table and every figure as its own image file.
4. Save a copy of every page with the tables and figures removed.
5. With `--map`, also write a `map.md` file that lists every table and
   figure with its caption (see "The caption map").

## What you get

```
output/sample_report/
├── pages/            every page as an image
├── tables/           each table saved as its own image
├── figures/          each figure saved as its own image
└── pages_no_tfgc/    the same pages, with tables and figures removed
```

The image names tell you what you are looking at:

- `p7_tab1.jpg` — the first table on page 7
- `p2_fig3.jpg` — the third figure on page 2

One word of code jargon: **tfgc** is short for "table and figure crops".
It shows up in some folder names.

There is also a second model, **mecr**, for math equation extraction.
It is not part of this repo yet — its model still needs retraining.
It will be added in the future.

## Using one file

```
python main.py sample_report.pdf
```

- The first input is the file. PDFs are used as they are. DOCX, PPTX, ODT,
  RTF and similar files are converted to PDF first (this needs LibreOffice,
  see Setup).
- The second input is optional: the output folder. If you leave it out,
  results go to `output/<file name>/`.
- `--model path/to/weights.pt` (optional): run the tool with your own model.
  You do not need this. The repo comes with an already trained model, and
  it is used when you give nothing. Only use this flag if you want to run
  your own model.

## Using a whole folder

Give it a folder and it processes every document inside:

```
python main_bulk.py ./my_papers ./my_output
```

By default, only the files directly inside the folder are processed.
Add `--recursive` to also scan all subfolders:

```
python main_bulk.py ./my_papers --recursive
```

The output keeps the same folder structure as the input, so you always
know where a result came from. For example, `my_papers/Attention/cat.pdf`
lands in `my_output/Attention/cat/`.

- If you do not give an output folder, results go into a folder named
  `__tfgc_extracted_outputs` inside the scanned folder. That folder is
  never scanned itself, so running the tool twice is safe.
- `--ignore folder_name` skips a subfolder during the scan. This is useful
  when your output folder sits inside the scanned folder. It can be given
  multiple times.
- If one document fails, the rest still run. At the end, the tool prints
  which documents worked and which failed.
- Two files in the same folder that would share one output folder (like
  `sample_1.pdf` and `sample_1.docx`) — the second one is skipped.

## The caption map (`--map`)

Tables and figures in papers usually have a caption, like
"Table 2: Comparison of methods". Add `--map` and the tool collects these
captions into one file, `map.md`, inside the output folder:

```
python main.py sample_report.pdf --map
python main_bulk.py ./my_papers ./my_output --map
```

The file has two tables: one for the tables and one for the figures.
Each row shows the caption, the path to the image, and the table or figure
number:

```
| Caption                                       | Path               | Number |
|-----------------------------------------------|--------------------|--------|
| Table 1: Comparison of methods across datasets | tables/p7_tab1.jpg | 1      |
```

Good to know:

- The captions are read from the text inside the PDF. No OCR is used, so
  this is fast and runs on CPU.
- A scanned page has no text, so its caption stays empty.
- A few long captions may be cut short.

When you use `--map` with a whole folder, you also get one big `map.md`
in the output root. It holds the maps of all documents in one file, and
the image paths in it point from the output root.

## Setup

You need:

- Python 3
- Poppler (used to turn PDF pages into images)
- LibreOffice — only if you process DOCX, PPTX and similar files

Install the Python packages:

```
pip install -r requirements.txt
```

Install Poppler:

- Ubuntu/Debian: `sudo apt install poppler-utils`
- macOS: `brew install poppler`
- Windows: download a Poppler build and add its `bin` folder to your PATH

Install LibreOffice (only needed for non-PDF files):

- Ubuntu/Debian: `sudo apt install libreoffice`
- macOS: `brew install --cask libreoffice`

The trained model (`tfgc_yolov26l.pt`) is already in `lib/models/`, so you
do not need to download anything. If you want to use your own model, put
your weights file in `lib/models/` and point `--model` at it.

The tool uses your GPU if PyTorch can see one. Otherwise it runs on CPU.

`yolo_training_notebook.ipynb` shows how the models were trained.
