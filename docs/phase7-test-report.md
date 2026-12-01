# Phase 7 test report — Page and typography

Goal and requirements: [ADR 0004](decisions/0004-fidelity-goal.md). Rules for this phase (Kiran, 1 December 2026): every step uses the Phase 6 layout model and element map; keeps native, editable Word content; keeps the PDF's positions and typography; never turns whole pages into images; is validated by rendering the DOCX back to PDF and comparing it with the LaTeX PDF, recording the visual difference and the share of native content. A step is not done because the DOCX is produced; the comparison decides. The LaTeX source is never changed.

## Plan

| Step | Work | Measured by |
|---|---|---|
| 7.1 | Fidelity harness: DOCX → PDF with Word, page and element comparison, editability shares; baseline on the corpus | this report |
| 7.2 | Page geometry from the layout model: paper size, margins, columns and column gap per section; full-width title area over two columns | pages, visual difference, elements on the same page |
| 7.3 | Fonts and sizes: the PDF's fonts (or metric-compatible ones) in the DOCX, body and heading sizes, line spacing from `\baselineskip`, indents, justification | visual difference, elements in place |
| 7.4 | Class styles: title block, abstract, headings, captions and theorem styles for article, report, IEEEtran, acmart, elsarticle, REVTeX; the title-block gaps of [GAPS.md](../corpus/GAPS.md) (A01–A05, A14, A15, B01, B02) | the same, plus missing content |
| 7.5 | Running heads, footers and page numbers from the PDF's page furniture | the same |
| 7.6 | Line and page locking: line breaks and page breaks where the PDF has them, hyphenation as in the PDF; `--reflow` turns it off | elements in place |

## 7.1 Fidelity harness and baseline

Date: 1 December 2026.

### What was built

- `scripts/fidelity_check.py [papers] --renderer word|libreoffice --out DIR --json FILE` builds each corpus paper (temporary copy), renders its DOCX to PDF and compares it with the LaTeX PDF. It writes one overlay per page (red: only in the LaTeX PDF, blue: only in the Word PDF, black: both) and a table.
- `scripts/word_pdf.vbs OUTDIR FILE.docx …` renders with Microsoft Word in its own hidden instance: it checks that `CreateObject` started a new `WINWORD.EXE` (otherwise it stops without touching the running Word), opens each file read-only, exports a PDF and quits only its own instance. It is VBScript because saving from Word through PowerShell's COM bridge hangs on this laptop, even for a one-line document, while the same calls from VBScript take a second.
- LibreOffice (`soffice --headless --convert-to pdf`) is the second renderer, for Linux.

### Measures

| Measure | How it is computed |
|---|---|
| Pages PDF/DOCX | page counts of the LaTeX PDF and of the rendered DOCX |
| Visual difference | each page rasterised at 72 dpi; dark pixels of both pages compared with a tolerance of 2 px (≈ 2 pt); difference = 1 − F1 of the two ink sets; a page missing on either side counts 100%; mean over the pages |
| Same page, in place | every text element the element map places in the LaTeX PDF (title, author, heading, paragraph, list item, theorem, caption, cell, footnote, code, bibliography entry, equation) is located in the Word PDF with the same element map (without SyncTeX there); share on the same page, and share whose first box is within 4 pt horizontally and vertically; median vertical offset |
| Native, TeX source, not converted, missing | share of the LaTeX PDF's body text by what its element is in the DOCX: native Word content; mathematics written as LaTeX source text (until Phase 8 writes Office Math); a placeholder or TikZ picture; text no element accounts for (the content gaps of GAPS.md) |

### Bug found by the first Word render

Section numbers were wrong in Word: every top-level heading showed "1" ("1 Setting", "1 Main results", "Theorem 1.1" in section 2), although Word's object model reports 1 and 2. The heading list instance carried a `startOverride`; Word restarts style-linked numbering at every heading when it has one. LibreOffice does not, so the Phase 5 checks (object model and LibreOffice) did not see it. The heading list no longer has the override; the other lists keep theirs. After the fix Word shows "2 Main results" and "Theorem 2.1". Test: `tests/test_lists.py::test_heading_numbers_do_not_restart_in_word` (fails on the old code).

### Baseline (Word 16.0, before any Phase 7 change)

| Paper | Class | Pages PDF/DOCX | Visual difference | Same page | In place | Median offset | Native | TeX source | Not converted | Missing |
|---|---|---|---|---|---|---|---|---|---|---|
| math-article | article | 2/3 | 85.6% | 69.6% | 0.0% | 43 pt | 58.7% | 41.3% | 0.0% | 0.0% |
| twocol-tables | article | 2/3 | 85.6% | 75.6% | 0.0% | 249 pt | 91.2% | 0.1% | 5.2% | 3.5% |
| tikz-figures | article | 2/1 | 92.3% | 92.3% | 0.0% | 149 pt | 84.1% | 0.0% | 15.9% | 0.0% |
| report-structure | report | 8/2 | 98.2% | 3.2% | 0.0% | 223 pt | 82.2% | 0.0% | 17.4% | 0.4% |
| custom-packages | article | 2/2 | 63.6% | 69.6% | 0.0% | 84 pt | 85.6% | 8.6% | 1.9% | 3.9% |
| xelatex-unicode | article | 1/1 | 58.5% | 100.0% | 0.0% | 10 pt | 88.7% | 11.3% | 0.0% | 0.0% |
| lualatex-twocol | article | 1/1 | 73.2% | 100.0% | 0.0% | 17 pt | 88.9% | 11.1% | 0.0% | 0.0% |
| ieee-conference | IEEEtran | 1/2 | 91.3% | 78.9% | 0.0% | 206 pt | 100.0% | 0.0% | 0.0% | 0.0% |
| ieee-journal | IEEEtran | 1/2 | 90.3% | 62.1% | 0.0% | 55 pt | 83.2% | 0.0% | 13.7% | 3.1% |
| elsevier-article | elsarticle | 4/2 | 97.0% | 0.0% | 0.0% | — | 70.1% | 23.2% | 0.0% | 6.7% |
| aps-revtex | revtex4-2 | 7/14 | 81.1% | 7.0% | 0.0% | 77 pt | 87.8% | 3.2% | 0.1% | 8.8% |
| acm-sigconf | acmart | 6/14 | 81.6% | 7.2% | 0.0% | 57 pt | 87.7% | 0.2% | 1.3% | 10.8% |

Mean visual difference 83.2%; mean native share 84.0%. LibreOffice on Linux (the five papers that build there) gives the same picture: 57.6–98.2% visual difference, 0% in place.

Reading the baseline:

- **Nothing is in place yet** (0% within 4 pt on every paper): the DOCX still uses the template's page (US Letter, 1-inch top and bottom and 1.25-inch side margins) and fonts (Calibri, Cambria) in one column, so every line moves. Same-page shares are high only for one- and two-page papers. This is what 7.2–7.6 must change.
- **Page counts** differ in both directions: two-column papers grow (REVTeX and ACM 7→14 and 6→14), papers whose LaTeX layout starts new pages shrink (report 8→2, Elsevier's preprint pages 4→2).
- **Native share** 58.7–100%. The largest non-native part is mathematics written as TeX source (math-article 41%, Elsevier 23%): Phase 8. Then TikZ pictures and the table of contents as placeholders (tikz-figures 16%, report 17%): Phases 9–10. Then the content gaps (ACM 10.8%, REVTeX 8.8%): GAPS.md.
- The heading fix changes a few digits on the page, so the numbers after it are the same to one decimal.

### Tests

- `tests/test_fidelity.py` (7): identical pages have no difference; a 1 px shift is within the tolerance; moved text, a missing page and extra ink are differences; a larger Word page is cut to the PDF page; element placement compares the first boxes of text elements only.
- `tests/test_lists.py` (+1): the heading list has no restart.
- `pillow` added to the `dev` extras (the harness and its tests use it).

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 579 passed, 8 skipped (corpus papers and the IEEE author test, whose classes or packages are not installed there) |
| Windows 11 laptop (Python 3.14, TeX Live 2026, Word 16.0) | 586 passed, 1 skipped (symlinks), 22 min |
| GitHub Actions run 46704933049, commit `706cdb1` (Ubuntu and Windows, Python 3.10 and 3.12) | 4/4 jobs green (Word is not available there; the harness tests use synthetic pages) |

### Known limits of the measures

- The visual difference is strict and says nothing about structure: a line 3 pt off counts like a missing line, and a different font alone gives a large difference. It is meant to fall towards zero as the page is reproduced, and to catch regressions.
- Elements are located in the Word PDF by their text, without SyncTeX. Mathematics written as TeX source cannot be found there, so equations count as not on the same page until Phase 8.
- Word is the reference renderer. LibreOffice results are reported for Linux only and differ from Word in details (it did not show the heading-number bug).

## 7.2 Page geometry

Date: 1 December 2026.

### What was built

- `tejtex.geometry.make(layout, map)` turns the layout model into the DOCX page: paper size; top, bottom, left and right margins; header distance (`head_top`) and footer distance (from `foot_skip`); mirrored margins when odd and even pages differ; two columns with the measured `\columnwidth` and `\columnsep` when most pages have two.
- Two-column title area: the element map says which of title, authors, date and abstract cross the gutter on the first page. Those go into a one-column section that ends on the last of them (the section break sits in that paragraph, so no empty line is added); the body follows in a continuous two-column section. IEEEtran and article put the abstract in the first column, REVTeX and acmart across the page, and the map finds this without class-specific rules.
- `backend/page.py` writes the section properties; tables and images in the columns are sized to the column width instead of the page.
- `tejtex build` now reads the document model first, makes the element map when the layout has two columns or `--map` is given, and writes the DOCX with the geometry. A failing map only loses the title section (with `--map` it is reported, as before). `tejtex compile` and builds without a measured layout keep the template's page.
- `scripts/fidelity_check.py`: new columns *page size* and *left aligned* (share of text elements whose left edge is within 4 pt of the PDF's, on any page), and `--template` to measure the DOCX on the template page.

### Validation (Word 16.0, all twelve papers, before → after)

"Before" is measured with `--template`, which reproduces the 7.1 baseline exactly.

| Paper | Pages PDF/DOCX | Page size | Visual difference | Left aligned | Same page | In place |
|---|---|---|---|---|---|---|
| math-article | 2/3 → 2/2 | differs → same | 85.6 → 78.2% | 8.7 → 39.1% | 69.6 → 78.3% | 0.0 → 4.3% |
| twocol-tables | 2/3 → 2/2 | same → same | 85.6 → 66.8% | 2.4 → 39.0% | 75.6 → 69.5% | 0.0 → 1.2% |
| tikz-figures | 2/1 → 2/1 | differs → same | 92.3 → 93.3% | 0.0 → 61.5% | 92.3 → 92.3% | 0.0 → 0.0% |
| report-structure | 8/2 → 8/2 | differs → same | 98.2 → 98.2% | 3.2 → 23.8% | 3.2 → 3.2% | 0.0 → 0.0% |
| custom-packages | 2/2 → 2/1 | differs → same | 63.6 → 85.0% | 4.3 → 56.5% | 69.6 → 60.9% | 0.0 → 4.3% |
| xelatex-unicode | 1/1 → 1/1 | differs → same | 58.5 → 86.0% | 0.0 → 77.8% | 100.0 → 100.0% | 0.0 → 0.0% |
| lualatex-twocol | 1/1 → 1/1 | differs → same | 73.2 → 75.8% | 0.0 → 33.3% | 100.0 → 100.0% | 0.0 → 0.0% |
| ieee-conference | 1/2 → 1/1 | same → same | 91.3 → 79.2% | 0.0 → 10.5% | 78.9 → 100.0% | 0.0 → 0.0% |
| ieee-journal | 1/2 → 1/1 | same → same | 90.3 → 85.1% | 0.0 → 10.3% | 62.1 → 100.0% | 0.0 → 0.0% |
| elsevier-article | 4/2 → 4/2 | same → same | 97.0 → 97.2% | 12.0 → 32.0% | 0.0 → 0.0% | 0.0 → 0.0% |
| aps-revtex | 7/14 → 7/10 | same → same | 81.1 → 66.6% | 0.8 → 16.7% | 7.0 → 14.3% | 0.0 → 0.0% |
| acm-sigconf | 6/14 → 6/11 | same → same | 81.6 → 72.4% | 1.0 → 34.8% | 7.2 → 16.4% | 0.0 → 0.0% |

Means: visual difference 83.2 → 82.0%, left aligned 2.7 → 36.3%, same page 55.5 → 61.2%. The overlays (`review/7.2/before`, `review/7.2/after`) were checked by eye for the IEEE conference paper, the REVTeX sample and `xelatex-unicode`: the text block and the two columns sit where LaTeX put them, and the title area spans the page.

Reading the results:

- **What 7.2 controls is now right:** every DOCX has the PDF's paper size (6 papers had the template's US Letter page instead before) and its text block; two-column papers have two columns. Page counts moved towards the PDF's (IEEE 2 → 1 page, REVTeX 14 → 10, ACM 14 → 11, twocol-tables and math-article 3 → 2).
- **Left edges** of paragraphs, headings and other text now coincide with the PDF's for 10–78% of the elements (0–12% before). In two-column papers the share stays lower because text that LaTeX sets in one column often lands in the other in Word.
- **The visual difference** fell for six papers (twocol-tables 85.6 → 66.8%, REVTeX 81.1 → 66.6%, IEEE conference 91.3 → 79.2%, ACM 81.6 → 72.4%) and rose for five (xelatex-unicode 58.5 → 86.0%, custom-packages 63.6 → 85.0%). The rises are not a geometry error: with the right margins the lines are as long as in LaTeX, but Word still uses Calibri 11 pt with its own spacing, so the lines and their heights differ from the PDF's; with the wrong margins before, some lines happened to overlap the PDF's. Nothing is "in place" yet for the same reason. Fonts, sizes and spacing are 7.3.
- **Not yet:** the IEEE author block is stacked instead of side by side (7.4); full-width floats and equations inside two-column text (`table*`, `figure*`, REVTeX `widetext`) stay in the column (Phase 9); title pages and forced page breaks (report, Elsevier's preprint pages) are 7.6.
- During one run Word did not finish exporting the ACM sample within 10 minutes while the laptop was unattended; the same DOCX exported in 6 seconds on three later runs, and the full run then completed. The harness now records such a failure and continues with the next paper.

### Tests

- `tests/test_geometry.py` (10): no geometry without a measured layout; one-column margins, header and footer distances; two columns with the measured column width and gap; the title-area split from the map's boxes (and none without a map); mostly one-column documents stay one column; mirrored margins; section properties, the paragraph that carries the section break, the continuous two-column section and table widths in the DOCX (package check passes); the template page without geometry; and a real `tejtex build` of an A4 two-column article whose DOCX has the A4 page, 2 cm margins, 8 mm column gap and the title section ending at the author.
- `tests/test_fidelity.py`: left-aligned share.

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 589 passed, 8 skipped |
| Windows 11 laptop (Python 3.14, TeX Live 2026, Word 16.0) | 594 passed, 3 skipped (symlinks; two console-script tests because Smart App Control blocks the freshly installed `tejtex.exe`, as in 6.1), 28 min |
