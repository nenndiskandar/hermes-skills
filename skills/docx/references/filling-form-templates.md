# Filling blank fields in a .docx form

Applies when the user sends a form-like `.docx` (identity table, guidance column
with "ruang jawaban", dotted signature lines) and asks to fill the empty parts,
usually with content taken from a second document they also sent.

## Recipe

```python
from docx import Document
d = Document(SRC)

def replace_cell(cell, answer):
    lines = cell.text.split("\n")
    cut = next((i for i, ln in enumerate(lines)
                if ln.strip() and set(ln.strip()) <= {'.', '\u2026', '\u2024'}), None)
    guidance = "\n".join(lines[:cut]).rstrip() if cut is not None else cell.text.rstrip()
    cell.text = (guidance + "\n\n" + answer) if guidance else answer
```

- Detect the blank by content, not by position: the first line made only of dots
  or `…` (U+2026) or `․` (U+2024) marks where the answer goes.
- Removing stray dotted paragraphs:
  `p._element.getparent().remove(p._element)`.
- Checkbox: `p.text = p.text.replace("\u2610", "\u2612", 1)`.
- Signature block: typed name, then a line stating where to sign. Do not draw or
  fake a signature.

## Why `cell.text = value` alone is wrong

It discards every run in the cell, so the printed instruction text disappears and
the reader loses the question the answer belongs to. Keep the guidance, replace
only the placeholder.

## Verification that catches real mistakes

1. `docx_validate.py out.docx` → `{"ok": true}`.
2. `docx_read.py out.docx --text` and diff against the source: every guidance line
   still present, every dotted line gone, every answer present.
3. `soffice --headless --convert-to pdf out.docx` then `pdftoppm` and
   `vision_analyze` on page 1, one middle page, and the last page — table cells
   overflow and orphaned dotted lines only show up visually.

## Scope rule

Fill from the documents the user provided. Fields with no source (a date nobody
stated, a signature, an unknown NPSN) stay blank or get an explicit placeholder
line; inventing a plausible value in an official form is worse than a blank.

## Full inline Python workflow (copy-paste into terminal)

Use when CLI helpers (`docx_edit.py set-cell`, `replace`) can't preserve cell
formatting/guidance, or when filling body-paragraph placeholders (date lines,
checkboxes, signature lines) alongside table cells.

```bash
python3 -c "
from docx import Document
SRC = '/path/to/source.docx'
OUT = '/path/to/filled.docx'

d = Document(SRC)

def fill_cell(cell, answer):
    lines = cell.text.split('\n')
    cut = next((i for i, ln in enumerate(lines)
                if ln.strip() and set(ln.strip()) <= {'.', '\u2026', '\u2024'}), None)
    guidance = '\n'.join(lines[:cut]).rstrip() if cut is not None else cell.text.rstrip()
    cell.text = (guidance + '\n\n' + answer) if guidance else answer

# --- Table 0: Identitas Peserta ---
fill_cell(d.tables[0].rows[1].cells[1], 'Tiya Firda Yuniar, S.Pd.')
fill_cell(d.tables[0].rows[2].cells[1], 'UPTD SDN 1 JANGGA')
fill_cell(d.tables[0].rows[3].cells[1], 'Indramayu / Jawa Barat')
fill_cell(d.tables[0].rows[4].cells[1], 'LPTK Universitas Wiralodra')
fill_cell(d.tables[0].rows[5].cells[1], 'Dr. Indra Nugraha, S.S., M.Hum.')
fill_cell(d.tables[0].rows[6].cells[1], '2 Desember 2026')

# --- Table 1: RTL ---
fill_cell(d.tables[1].rows[1].cells[1], 'Kegiatan prioritas...')
fill_cell(d.tables[1].rows[2].cells[1], 'Tujuan/hasil...')
fill_cell(d.tables[1].rows[3].cells[1], 'Tahapan pelaksanaan...')
fill_cell(d.tables[1].rows[4].cells[1], 'Waktu dan jadwal...')
fill_cell(d.tables[1].rows[5].cells[1], 'Sumber daya...')
fill_cell(d.tables[1].rows[6].cells[1], 'Indikator keberhasilan...')
fill_cell(d.tables[1].rows[7].cells[1], 'Dukungan/tindak lanjut...')

# --- Body paragraphs: date, checkbox, signature ---
for p in d.paragraphs:
    if set(p.text.strip()) <= {'.', '\u2026', '\u2024'}:
        p.text = 'Indramayu, 2 Desember 2026'  # or appropriate value
    if '☐' in p.text:
        p.text = p.text.replace('☐', '☒')
    if 'Tanda tangan' in p.text and '........' in p.text:
        p.text = 'Tiya Firda Yuniar, S.Pd.  (tanda tangan peserta di sini)'

d.save(OUT)
print('Saved:', OUT)
"
```

## Placeholder detection set

Indonesian forms commonly use:
- `.` (plain dot)
- `…` U+2026 HORIZONTAL ELLIPSIS
- `․` U+2024 ONE DOT LEADER

Always include all three in `set(ln.strip()) <= {...}` checks.
