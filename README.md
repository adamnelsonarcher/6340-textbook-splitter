# Textbook Splitter

A small Python CLI to split a large textbook PDF into smaller PDFs by page ranges.

Works great for preparing exam study packs from selected chapters/sections.

## Requirements

- Python 3.9+ (Windows, macOS, Linux)
- `pip` to install dependencies

Install dependencies:

```bash
pip install -r requirements.txt
```

## Files in this repo

- `textbook/GarciaMolinaUllmanWidom.pdf` — source PDF (example)
- `textbook/stanford-tableOfContents.pdf` — separate TOC PDF (optional)
- `split_textbook.py` — the CLI tool
- `sections-example.csv` — example manifest

## Usage (Windows PowerShell)

Check help:

```bash
python .\split_textbook.py -h
```

### Option 1: Use a CSV manifest

`sections-example.csv` shows the expected headers:

- `output` (or `title`/`filename`): desired output file name (extension optional)
- `pages`: page spec like `12-25, 30, 33-34` (1-based)

Run:

```bash
python .\split_textbook.py `
  --input .\textbook\GarciaMolinaUllmanWidom.pdf `
  --manifest .\sections-example.csv `
  --outdir .\output
```

Do a dry run first to validate:

```bash
python .\split_textbook.py --manifest .\sections-example.csv --dry-run
```

### Option 2: One-off extraction with flags

```bash
python .\split_textbook.py `
  --input .\textbook\GarciaMolinaUllmanWidom.pdf `
  --title "Relational Algebra Basics" `
  --pages "12-25, 30" `
  --outdir .\output
```

### Handling page number offsets

If the printed page 1 is not the same as the PDF's page 1 (common when the PDF includes a preface with roman numerals), use `--offset`.

For example, if printed page 1 corresponds to PDF page 17, add 16 to everything:

```bash
python .\split_textbook.py --manifest .\sections-example.csv --offset 16
```

You can always do a dry run to verify bounds and the effective pages used.

## Notes

- Page numbers you provide are 1-based (i.e., first PDF page is `1`).
- The tool validates bounds before writing, and prints a summary of what will be extracted.
- Output filenames are sanitized to be filesystem-safe.


