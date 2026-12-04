# Phase 9 test report — floats and complex structures

Phase 9 works through Kiran's priorities of 3 December 2026: floats at the PDF's place (9.1), REVTeX tables read as paragraphs, run-in headings, subfigures, `table*`, and two-column page locking once float placement is stable. Every step is compared with the Phase 8 result in [corpus/fidelity/8-word.json](../corpus/fidelity/8-word.json), which stays unchanged, as does [7.6-word.json](../corpus/fidelity/7.6-word.json).

## 9.1 Floats at the PDF's place

Date: 3 December 2026. Word 16.0, all twelve corpus papers. Results in [corpus/fidelity/9.1-word.json](../corpus/fidelity/9.1-word.json).

Scope (Kiran's decision after the first runs, "split it"): floats are placed in one-column layouts and, in two-column layouts, only at the top of a column, where Word keeps them in place. Other two-column floats stay in the text at their anchors and move to a later step together with column locking (F07), because the two depend on each other (see *Word behaviour*).

### What was built

- **Which floats move** (`typeset.floats`). A captioned figure or table whose own element the map found completely (mapped, on one page) and that LaTeX moved away from its place in the text. A float that comes right after the text before it on the same page and column stays in the text; this is decided against the last block of text before it, so floats stacked under one another move or stay together. In two-column layouts only floats with no text line above them in their column (the title block excepted on page 1) move.
- **Where they go.** The PDF's page, column (left, right or both), top, height and the gap to the next thing below (text line or another float), and the top of the free band (the bottom of the nearest text line above). The float is written before the first paragraph, heading or display equation that starts on its PDF page (its *anchor*); a page break before that anchor moves to the first float paragraph.
- **Figures** are Word frames (`w:framePr`, anchored to the page) at the PDF's position, at least as tall as the PDF's float, with the PDF's gap below them; image and caption stay editable paragraphs in the frame.
- **Tables** stay native Word tables: the caption is a frame and the table a floating table (`w:tblpPr`, `w:tblOverlap never`) below it, at the PDF's table body. A float that follows in the same column starts below the table's Word height, estimated from its rows (fonts, cell widths, style spacing), so floats do not overlap each other.
- **Wide floats** (`figure*`) span both columns at the PDF's position (REVTeX Figure 2).
- **Equations on float pages.** Word draws a display equation lower than the space it reserves for it, by about its *space before*, when a frame or floating table is on the page; the next paragraph then overlaps the equation (found in Elsevier, confirmed with test documents). On pages with placed floats an equation's space above becomes the previous paragraph's space below (the larger of the two after another equation), and an equation that follows the floats directly gets the floats' gap.
- **Headings on float pages.** A heading right after a text paragraph on a float page takes its space above from the PDF when that differs from its style's by more than 3 pt (elsarticle's *References* heading is 5 pt closer to the text than its section headings). The content under the floats then follows the PDF's lines, and the page does not overflow.
- **Harness.** New table per paper: floats on the PDF's page, in the PDF's column, in place, and floats whose Word box contains other elements' glyphs; and the page, column and top of every float in the PDF and in Word.

### Word behaviour found on the way

Each one was isolated with small test documents rendered in Word (`review/9/t`–`t9`).

- A frame pushes back text that comes before it in the document; a floating table does not, and overlaps that text unless a frame comes first. Hence the caption frame before every floating table.
- A frame written before a paragraph with *Page break before* lands on the previous page; the page break must be on the first frame paragraph.
- Where the exclusion zones of a frame and a floating table touch, Word moves one of them (a table jumped to the other column; a figure was pushed down). Caption frames have no vertical exclusion, and stacked floats start below the table's estimated Word height.
- In two-column sections a float placed in column 2 but anchored in column 1's text makes Word wrap column 1 around it and lets column 2's text run through it, whatever the wrap mode or anchor. Floats at the top of a column behave. This is why the other two-column floats wait for column locking.
- A display equation with *space before* is drawn lower than its line by about that space on pages with frames or floating tables (above).

### Results against Phase 8 (Word, twelve papers)

| paper | pages PDF/DOCX | visual difference | same lines | same line text | left aligned | same page | in place |
|---|---|---|---|---|---|---|---|
| math-article | 2/2 → 2/2 | 48.4 → 48.4% | 60.0 → 60.0% | 44.9 → 44.9% | 60.9 → 60.9% | 100.0 → 100.0% | 39.1 → 39.1% |
| twocol-tables | 2/2 → 2/2 | 76.4 → 73.6% | 94.4 → 94.4% | 75.0 → 75.0% | 28.0 → 37.8% | 79.3 → 74.4% | 15.9 → 4.9% |
| tikz-figures | 2/1 → 2/1 | 80.2 → 80.2% | 72.7 → 72.7% | 53.3 → 53.3% | 61.5 → 61.5% | 92.3 → 92.3% | 30.8 → 30.8% |
| report-structure | 8/7 → 8/7 | 80.9 → 80.9% | 97.4 → 97.4% | 73.1 → 73.1% | 57.1 → 57.1% | 4.8 → 4.8% | 1.6 → 1.6% |
| custom-packages | 2/2 → 2/2 | 55.4 → 55.4% | 94.4 → 94.4% | 21.6 → 21.6% | 60.9 → 60.9% | 100.0 → 100.0% | 26.1 → 26.1% |
| xelatex-unicode | 1/1 → 1/1 | 33.0 → 33.0% | 83.3 → 83.3% | 83.3 → 83.3% | 100.0 → 100.0% | 100.0 → 100.0% | 77.8 → 77.8% |
| lualatex-twocol | 1/1 → 1/1 | 33.7 → 33.7% | 100.0 → 100.0% | 92.0 → 92.0% | 43.3 → 43.3% | 100.0 → 100.0% | 26.7 → 26.7% |
| ieee-conference | 1/1 → 1/1 | 34.5 → 34.5% | 100.0 → 100.0% | 59.1 → 59.1% | 31.6 → 31.6% | 100.0 → 100.0% | 5.3 → 5.3% |
| ieee-journal | 1/1 → 1/1 | 42.3 → 42.3% | 95.8 → 95.8% | 63.6 → 63.6% | 48.3 → 48.3% | 100.0 → 100.0% | 31.0 → 31.0% |
| elsevier-article | 4/4 → 4/4 | 83.4 → 78.8% | 100.0 → 100.0% | 80.8 → 80.8% | 45.2 → 45.2% | 100.0 → 100.0% | 0.0 → 9.7% |
| aps-revtex | 7/7 → 7/7 | 48.9 → 47.4% | 76.3 → 75.6% | 37.7 → 37.7% | 18.9 → 24.2% | 48.7 → 52.5% | 4.2 → 4.2% |
| acm-sigconf | 6/6 → 6/6 | 42.6 → 42.6% | 88.3 → 88.3% | 57.5 → 57.5% | 52.3 → 52.3% | 76.2 → 76.2% | 0.0 → 0.0% |
| mean | | 55.0 → 54.2% | 88.6 → 88.5% | 61.8 → 61.8% | 50.7 → 51.9% | 83.4 → 83.3% | 21.5 → 21.4% |

Floats (the harness lists every captioned figure and table the map found completely; *in place* means within 20 pt across and down, so a table that is full-width in Word but narrow in the PDF counts as not in place even at the right height):

| paper | float | PDF page, column, top | Word page, column, top | 9.1 |
|---|---|---|---|---|
| twocol-tables | Table 1 | 1, left, 177 pt | 1, left, 178 pt | placed (top of column) |
| twocol-tables | Table 2 | 1, right, 177 pt | 1, right, 179 pt | placed (top of column) |
| twocol-tables | Figure 1 | 1, right, 310 pt | 2, left, 140 pt | in the text: only partly mapped (its picture is a drawn box) |
| report-structure | Table | 7, –, 253 pt | 6, –, 138 pt | in the text: placed *here* by LaTeX; pages differ since 7.6 |
| lualatex-twocol | Table 1 | 1, left, 483 pt | 1, left, 460 pt | in the text: placed *here* by LaTeX |
| elsevier-article | Table 1 | 4, –, 126 pt | 4, –, 128 pt | placed (Word's table is full width) |
| elsevier-article | Figure 1 | 4, –, 198 pt | 4, –, 256 pt | placed; the frame is at the PDF's place, the measured top is the placeholder text (image file missing) |
| aps-revtex | Figure 1 | 4, right, 587 pt | 4, right, 291 pt | in the text: not at the top of its column |
| aps-revtex | Figure 2 | 5, both, 52 pt | 5, both, 65 pt | placed (wide) |

No float overlaps other text in any paper (overlap count 0 everywhere), and every float is on the PDF's page and column except twocol-tables' Figure 1 and report-structure's table, both still in the text.

### Reading the results, paper by paper

- **elsevier-article** (83.4 → 78.8%, page 4 83.8 → 65.6%, in place 0 → 9.7%): the table and the figure are now above the last equation as in the PDF, and everything from the equation down is on the PDF's lines (equation 503 pt in Word, 505 pt in the PDF; *References* 622 / 626 pt). Three things had to be fixed on the way, each found in the Word render: the figure stayed in the text because the *here* test compared it with the table above it (now with the text before both); the equation was drawn into the figure's space and the appendix heading overlapped it (Word's equation spacing on float pages); and the bibliography spilled onto a fifth page because the *References* heading's style spacing is 5 pt larger than the PDF's (heading spacing on float pages). Still different: Word's table is taller than LaTeX's (full-width columns, 19 pt rows) and has its caption above while elsarticle sets it below (9.2), so the figure frame starts 23 pt lower; the figure itself is a placeholder because `example-image-a` is not found.
- **twocol-tables** (76.4 → 73.6%, left aligned 28.0 → 37.8%): Tables 1 and 2 are at the top of their columns within 2 pt. Same page (79.3 → 74.4%) and in place (15.9 → 4.9%) are lower; this was investigated: Word's Table 2 is taller than LaTeX's (cells wrap in the narrow column), and the `table*` that LaTeX puts across the top of page 2 is still an ordinary table in column 2 (D01), so column 2 overflows and *Results*, Figure 1 and *Conclusion* go to page 2. Figure 1 is not placed because its picture is a drawn box the map does not locate. Both causes belong to later steps (D01 `table*`, column locking F07), not to the placed tables, which do not overlap anything.
- **aps-revtex** (48.9 → 47.4%, same page 48.7 → 52.5%, left aligned 18.9 → 24.2%): the wide Figure 2 is at the top of page 5 across both columns (65 / 52 pt). Figure 1 sits at the bottom of its column in the PDF, so it stays in the text (on the PDF's page and column). Page 6 is 61.4 → 56.7%, page 7 47.9 → 41.0%.
- **acm-sigconf** (unchanged): investigated, not placed. The teaser and the figures are only partly mapped: the map does not locate the teaser image among the placeholders around it (E04), and the layout reads acmart sigconf as one column. The teaser is in the text after the keywords and does not collide with the abstract, but it is not in the title area. Placing it needs E04 and the title block (front matter) to carry a figure.
- **lualatex-twocol, report-structure, tikz-figures**: their floats are where LaTeX set them in the text (*here*), so nothing moves; unchanged.
- **math-article, custom-packages, xelatex-unicode, IEEE**: no moved floats, unchanged.

### Checked in Word

- Fields updated in Word (`review/8/upd.vbs`) on twocol-tables, aps-revtex and elsevier-article: `SEQ Table` 1, 2, `SEQ Figure` 1 (2 in REVTeX), equation numbers 1–4 (Elsevier) and 1–10 (REVTeX) and every `REF` to them (Table 1, 2, Figure 1, 2) come out as before; the page counts do not change after the update.
- Tables are native Word tables (floating, editable rows and cells); figure frames and captions are ordinary paragraphs.
- Rejected on the way, kept as evidence in `review/9`: a lower bottom margin (by 0.3 of the font size, for the descent below LaTeX's last baseline) kept Elsevier on 4 pages but moved lines between columns in the two-column papers (lualatex-twocol and ieee-journal same page 100 → 93%); and taking every heading's space from the PDF (not only on float pages) made custom-packages worse (55.4 → 66.1%), because the *References* heading then followed the lines above it, which are 11 pt higher in Word than in the PDF: the style spacing had been hiding that error. Both are noted for line and page locking, not used in 9.1.

### What remains open after 9.1

- Two-column floats that are not at the top of a column (aps-revtex Figure 1) stay in the text: with column locking (F07).
- `table*` (D01), REVTeX tables as paragraphs (D02) and table caption position (elsarticle: below) in the following steps.
- ACM teaser and figures: E04, title block.
- Floats the map finds only in part (drawn pictures, TikZ placeholders) are not placed.
- Word's table heights are estimated, not measured; a float stacked under a table is placed below the estimate.

### Tests

- `tests/test_floats.py` (6, new): moved floats are frames and floating tables before their anchor and take its page break; *here* floats and documents without a map stay in the text; floats on a page that starts with an equation come before it; stacked floats follow the text before them and measure their gap to the next float; equations on float pages move their space to the paragraph above; float pages and heading spaces from the PDF.
- `tests/test_fidelity.py` (+2): floats on the PDF's page and column; overlap counts glyphs of other elements inside a float.

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 663 passed, 8 skipped |
| Windows 11 laptop (Python 3.14, TeX Live 2026, Word 16.0) | 670 passed, 1 skipped (symlinks), 35 min |
| GitHub Actions run 47217280047, commit `bda30b5` (Ubuntu and Windows, Python 3.10 and 3.12) | 4/4 jobs green |
