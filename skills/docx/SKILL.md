---
name: docx
description: Create, read, edit, template, and review Word .docx files.
version: 1.1.0
author: Nous Research
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [word, docx, documents, office, templates, revisions, comments]
    category: productivity
    related_skills: [pdf, xlsx, powerpoint]
---

# Docx Skill

Create, read, edit, and template Microsoft Word `.docx` files with
python-docx via small CLIs. It handles text, styles, lists, tables,
images, headers/footers, `{{token}}` templating, tracked changes
(list/accept/reject), comments (list/add/delete), TOC and page-number
fields, and package health checks. It does not render documents itself
(PDF needs LibreOffice — see Converting to PDF) or edit legacy `.doc`.

## When to Use

- The user asks to generate a Word document (report, letter, contract).
- You need the text, outline, styles, or embedded images of a `.docx`.
- You must change an existing `.docx`: replace text, edit table cells,
  insert/delete paragraphs, apply styles, merge fragmented runs.
- You have a `.docx` template with `{{placeholders}}` to fill from data.
- The document has tracked changes to review, accept, or reject.
- You need to read reviewers' comments, or add/delete comments.
- A `.docx` won't open or behaves oddly and you need corruption triage.
- The document needs a table of contents or "Page X of Y" footers.
- Not for: `.doc` (legacy), `.odt`, or WYSIWYG layout work.

## Prerequisites

- Python 3.10+ with `python-docx` installed:
  `pip install python-docx` (import name is `docx`; lxml comes with it).
- Comments `add` uses the native API on python-docx >= 1.2 and an XML
  fallback on older versions — both are automatic.
- For image blocks: the image files must exist locally (PNG/JPEG).

## How to Run

All helpers live in `scripts/` next to this file. Run them with the
`terminal` tool; each supports `--help` and prints JSON to stdout.

```bash
python scripts/docx_create.py spec.json out.docx
python scripts/docx_read.py out.docx --text
python scripts/docx_edit.py replace out.docx --find old --replace new
python scripts/docx_template.py tpl.docx values.json filled.docx
python scripts/docx_revisions.py list out.docx
python scripts/docx_comments.py list out.docx
python scripts/docx_validate.py out.docx
```

## Quick Reference

| Task | Command |
| --- | --- |
| Create from JSON spec | `docx_create.py spec.json out.docx` |
| Full text (body+tables+headers/footers) | `docx_read.py f.docx --text` |
| Heading outline + table shapes | `docx_read.py f.docx --structure` |
| Styles actually used | `docx_read.py f.docx --styles` |
| Extract embedded images | `docx_read.py f.docx --images outdir/` |
| Detect tracked changes/comments | `docx_read.py f.docx --revisions` |
| Find/replace (formatting kept) | `docx_edit.py replace f.docx --find A --replace B -o out.docx` |
| Set a table cell | `docx_edit.py set-cell f.docx --table 0 --row 1 --col 2 --text X` |
| Insert paragraph before index N | `docx_edit.py insert f.docx --index N --text X --style Normal` |
| Delete paragraph N | `docx_edit.py delete f.docx --index N` |
| Apply style to paragraph N | `docx_edit.py style f.docx --index N --style "Heading 1"` |
| Merge equal-format adjacent runs | `docx_edit.py normalize f.docx -o out.docx` |
| Insert TOC field before para N | `docx_edit.py toc f.docx --index N -o out.docx` |
| "Page X of Y" footer fields | `docx_edit.py page-numbers f.docx` |
| Fill `{{tokens}}` | `docx_template.py tpl.docx values.json out.docx --strict` |
| List revisions (id/author/date/text) | `docx_revisions.py list f.docx` |
| Accept / reject all revisions | `docx_revisions.py accept-all f.docx -o out.docx` (or `reject-all`) |
| Accept / reject one revision | `docx_revisions.py accept f.docx --id 3 -o out.docx` |
| List comments (+anchored text) | `docx_comments.py list f.docx` |
| Add comment anchored to text | `docx_comments.py add f.docx --target "phrase" --text "note" --author You` |
| Delete comment by id | `docx_comments.py delete f.docx --id 0` |
| Health-check the package | `docx_validate.py f.docx` (exit 1 on errors) |

## Procedure

1. **Create.** Write a JSON spec with `write_file`, then run
   `scripts/docx_create.py`. The spec supports: `page` (size + margins in
   mm), `header`/`footer` strings, `footer_page_numbers` (adds a
   "Page X of Y" field footer), `styles` (custom paragraph styles with
   font, size, bold/italic, hex `color`), and `blocks` — `heading`
   (level 1-9), `paragraph` (either `text` or a `runs` list where each run
   may set `bold`/`italic`/`underline`), `bullet_list`, `numbered_list`,
   `table` (`header` row rendered bold, `rows`, optional built-in table
   `style` such as `Table Grid`), `image` (`path`, optional `width_mm`),
   `toc` (Table of Contents field), and `page_break`. The full spec
   format is documented at the top of `scripts/docx_create.py`.
2. **Read.** Use `scripts/docx_read.py` with exactly one mode flag.
   `--text` returns body paragraphs, all table cell text, and
   header/footer text as JSON. `--structure` returns the heading outline
   plus paragraph/table/section counts. `--images DIR` copies every file
   under `word/media/` out of the package.
3. **Edit.** Use `scripts/docx_edit.py`. `replace` walks body, tables
   (nested included), headers and footers, and preserves run formatting;
   add `--body-only` to skip headers/footers. Pass `-o out.docx` to keep
   the original; omit it to edit in place. Paragraph indices for
   `insert`/`delete`/`style`/`toc` refer to `--structure`/`--text` body
   order. Run `normalize` first on documents that came out of heavy Word
   editing — it merges adjacent runs with identical formatting so later
   find-replace matches reliably.
4. **Review revisions.** `docx_revisions.py list` reports every `w:ins`
   and `w:del` (id, author, date, affected text) anywhere in body,
   tables, headers, or footers. `accept-all` / `reject-all` resolve them
   in bulk; `accept`/`reject --id N` handles a single revision. Accept
   keeps insertions and drops deleted text; reject does the reverse.
5. **Comments.** `docx_comments.py list` returns each comment's id,
   author, date, body text, and the document text it is anchored to.
   `add --target "some phrase"` anchors a new comment to the first
   occurrence of that phrase (runs are split as needed; formatting is
   preserved). `delete --id N` removes the comment and its markers
   without touching document text.
6. **Template.** Put `{{name}}`-style tokens in the document. Run
   `scripts/docx_template.py` with a JSON object of values. Use
   `--strict` to fail when tokens remain unfilled; the JSON output lists
   `filled` counts and `unfilled_tokens` either way.
7. **Verify** (always): re-read the output with `--text` or
   `--structure`, and run `docx_validate.py` on anything you produced
   via revision/comment surgery.

## Converting to PDF

No script needed. When LibreOffice is installed, convert headlessly:

```bash
soffice --headless --convert-to pdf --outdir outdir/ file.docx
```

Check availability first (`command -v soffice || command -v
libreoffice`). If neither exists, tell the user PDF conversion is
unavailable in this environment rather than improvising — python-docx
cannot render PDFs, and layout fidelity requires a real renderer.

## Converting PDF to DOCX

A PDF has no reflowable structure, so the DOCX is a re-authoring of
text, tables and images in reading order, not a pixel-perfect replica.
Procedure (depth in `references/pdf-to-docx.md`):

1. Extract text in reading order: `pdftotext -layout in.pdf out.txt`
   (form feeds `\f` mark page breaks).
2. Locate embedded images with pymupdf: `page.get_images(full=True)`
   yields xrefs, `page.get_image_rects(xref)` yields placement rects.
   Compose images that carry a soft mask (base `Pixmap(doc, xref)` plus
   `Pixmap(doc, smask)`) or their colors come out wrong.
3. Render pages (`pdftoppm` / pymupdf) and inspect ambiguous layouts
   with `vision_analyze` before authoring — embedded images often sit
   inside table cells or side by side.
4. Author with python-docx: sequential paragraphs and tables in the
   extracted order, each image inserted near its source page position.
   Do not attempt absolute positioning — DOCX flows.
5. Verify: `docx_validate.py`, `docx_read.py --text`, then convert to
   PDF with LibreOffice and inspect the pages to confirm pagination and
   that tables/images landed where intended.

Pitfalls:
- **Visual fidelity.** python-docx cannot reproduce PDF absolute
  positioning. Treat the DOCX as an editable re-authoring and say so
  when the user needs exact layout.
- **Tables vs free text.** `pdftotext -layout` merges columns; check a
  rendered page image to decide whether content belongs in a table or a
  paragraph.
- **Round trips read as slowness.** The user is on Telegram and feels every extra
  call. Extract text once, extract images once, author once, verify once — do not
  walk the document page by page with `vision_analyze`, and do not re-render a page
  you already inspected.
- **Missing writer filter.** `soffice --convert-to pdf` on a DOCX fails
  with "source file could not be loaded" when the LibreOffice install
  lacks the writer module; install `libreoffice-writer` and retry —
  don't conclude the file is corrupt (verify with `docx_validate.py`
  and a zip integrity check first).

See also: `references/pdf-to-docx.md`.

## Filling a Word form / template

When the user hands over a `.docx` with blank fields and asks to fill them
("isi field yang kosong"), the values usually live in a second document the user
supplied — read that one before writing anything.

**CLI limitation:** The `docx_edit.py` helpers (`set-cell`, `replace`) work for simple
replacements but do NOT preserve guidance text inside a cell that mixes
instructions with a placeholder. For form filling, use python-docx directly
via `terminal` + inline Python (see recipe below).

1. Map the blanks: `docx_read.py f.docx --text` returns every table row and cell
   in order; note which cells hold only placeholder dots (`………`, `......`, `…`).
2. Keep the printed guidance and replace only the dots. A cell's guidance text and
   its dot placeholder are often in the SAME run (`'\n...........'`), so split on
   the first line that is entirely dots/ellipsis: keep the lines above it, append
   the answer after a blank line.
3. Delete leftover dot-only body paragraphs (date/signature lines) with
   `p._element.getparent().remove(p._element)`.
4. Tick checkboxes by replacing `☐` with `☒` inside the run; fill a signature
   block with the typed name plus an explicit "(tanda tangan peserta di sini)"
   line — never a fabricated signature.
5. Verify: `docx_validate.py`, then `soffice --headless --convert-to pdf`,
   `pdftoppm`, and `vision_analyze` on the first, a middle and the last page.

**Recipe — form filling with python-docx (inline Python):**
```python
from docx import Document
d = Document(SRC)

def fill_cell(cell, answer):
    lines = cell.text.split("\n")
    cut = next((i for i, ln in enumerate(lines)
                if ln.strip() and set(ln.strip()) <= {'.', '\u2026', '\u2024'}), None)
    guidance = "\n".join(lines[:cut]).rstrip() if cut is not None else cell.text.rstrip()
    cell.text = (guidance + "\n\n" + answer) if guidance else answer

# Table cells
for row in d.tables[0].rows:
    fill_cell(row.cells[1], value_from_source)

# Body paragraphs: dotted lines for date/signature
for p in d.paragraphs:
    if set(p.text.strip()) <= {'.'}:
        p.text = filled_value
    if '☐' in p.text:
        p.text = p.text.replace('☐', '☒')

d.save(OUT)
```

Pitfalls:
- **`cell.text = value` wipes formatting and the guidance.** It collapses the
  cell to one plain run; use the split-and-append recipe when a cell mixes
  printed instructions with the blank.
- **Fill only from the user's own documents.** Leave genuinely unknown fields
  blank rather than inventing plausible values.
- **Indonesian forms often use `…` (U+2026) or `․` (U+2024) for placeholders,** not plain `.` — include them in the detection set.

See also: `references/filling-form-templates.md`.

## Pitfalls

- **Tokens split across runs.** Word often fragments text into several
  runs. The replace helpers collapse matched runs (replacement inherits
  the first run's formatting); running `docx_edit.py normalize` first
  reduces fragmentation for all later edits.
- **Revision coverage.** `docx_revisions.py` resolves run-level
  insertions and deletions (the overwhelming majority). Paragraph-mark
  and table-row revisions, format-change records, and moves are detected
  by `--revisions` but not auto-resolved — hand those to Word.
- **Comment threading.** Replies and "resolved" status live in
  `commentsExtended.xml`, which this skill ignores; comments it adds are
  plain top-level comments.
- **Field results are computed by Word.** `toc`, `page-numbers`, and the
  `toc`/`footer_page_numbers` spec options write *field codes*.
  Word/LibreOffice populates the actual entries and numbers when the
  file is opened (Word may prompt to update fields); python-docx never
  computes them, so placeholder text shows until then.
- **Validation is a health check, not schema validation.**
  `docx_validate.py` verifies the zip, required parts, relationship
  targets, image magic bytes, and referenced styles. It is NOT XSD
  validation — a file can pass and still contain XML Word dislikes.
- **Style names must exist.** Applying a style that isn't defined in the
  document raises `KeyError`. Built-ins like `Heading 1`, `List Bullet`,
  `List Number`, `Table Grid` exist in the default template; custom
  styles must be declared in the create spec first.
- **Numbered lists restart.** `List Number` relies on Word's default
  numbering; separate lists in one document may continue numbering
  instead of restarting. Warn users needing precise multi-list numbering.
- **Cell writes replace formatting.** `set-cell` uses `cell.text = ...`,
  which resets runs in that cell to plain formatting.
- **Encoding.** All JSON specs/values files are read as UTF-8 explicitly;
  never rely on locale defaults when writing your own glue code.
- **Don't unzip-and-sed the XML.** Edit through the scripts (or
  python-docx); raw text substitution in `document.xml` corrupts files
  easily. Use `patch`/`write_file` only for the JSON inputs, never on the
  `.docx` itself.

## Verification

- After create/edit/template, run `docx_read.py out.docx --text` and
  check the expected strings appear (and old strings are gone).
- After accept/reject, `docx_revisions.py list` should return `[]` (or
  only the ids you intentionally left); after comment surgery,
  `docx_comments.py list` should reflect the change and `--text` output
  must be unchanged.
- `docx_validate.py out.docx` exits 0 with `"ok": true` on a healthy
  package — run it after any revision/comment/field manipulation.
- For templates run with `--strict`, or check `unfilled_tokens == []`.
- Structure checks: `--structure` should show the expected heading
  outline and table shapes; `--styles` confirms custom styles applied.
