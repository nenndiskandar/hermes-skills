# PDF to DOCX — conversion guide

PDF has no reflowable structure; a DOCX made from it is an editable re-authoring of text,
tables, and images in reading order, not a pixel-perfect replica. Say so when the user needs
exact layout.

## Tools
- `pdftotext -layout` (poppler) — reading-order text; `\f` marks page breaks
- `pymupdf` — image xrefs, placement rects, smask composition
- `pdftoppm` / pymupdf render — page PNGs for `vision_analyze`
- `python-docx` — authoring
- `docx_validate.py`, `docx_read.py --text` — verification
- `soffice --headless --convert-to pdf` — final visual check

## Procedure

1. `pdftotext -layout in.pdf out.txt`; note `\f` page boundaries.
2. Per page: `page.get_images(full=True)` → xrefs; `page.get_image_rects(xref)` → rects.
   If the image entry has a smask xref, build `Pixmap(doc, xref)` and `Pixmap(doc, smask)`,
   combine, then save PNG.
3. Render pages (`pdftoppm -r 100`) and inspect with `vision_analyze` when a layout is
   ambiguous — images often sit inside table cells or side by side.
4. Author the DOCX in extracted order with python-docx: paragraphs, tables, then images
   inserted inline near their source page position. DOCX flows; no absolute positioning.
5. Verify: `docx_validate.py` exits 0, `docx_read.py --text` has expected strings,
   convert to PDF and inspect pagination.

## Pitfalls

- **Column merge.** `pdftotext -layout` merges side-by-side text into one line; check a
  rendered page image to decide table cell vs paragraph.
- **Smask colors.** Base image + smask must be composed or colors render wrong.
- **LibreOffice writer filter.** `soffice --convert-to pdf` errors "source file could not
  be loaded" when `libreoffice-writer` is missing — install it and retry; confirm the DOCX
  is healthy with `docx_validate.py` and a zip integrity test first.

## Layout mapping

| Source element | DOCX equivalent |
|---|---|
| Page break `\f` | Page break / new section |
| Two-column text | Table or sequential paragraphs |
| Embedded image | `add_picture(path, width=Cm(x))` inline |
| Bold header row | Bold runs / header table style |
| Blank line | Empty paragraph |
