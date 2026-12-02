# Phase 7 test report — Page and typography

Goal and requirements: [ADR 0004](decisions/0004-fidelity-goal.md). Rules for this phase (Kiran, 1 December 2026): every step uses the Phase 6 layout model and element map; keeps native, editable Word content; keeps the PDF's positions and typography; never turns whole pages into images; is validated by rendering the DOCX back to PDF and comparing it with the LaTeX PDF, recording the visual difference and the share of native content. A step is not done because the DOCX is produced; the comparison decides. The LaTeX source is never changed.

## Plan

| Step | Work | Measured by |
|---|---|---|
| 7.1 | Fidelity harness: DOCX → PDF with Word, page and element comparison, editability shares; baseline on the corpus | this report |
| 7.2 | Page geometry from the layout model: paper size, margins, columns and column gap per section; full-width title area over two columns | pages, visual difference, elements on the same page |
| 7.3 | Fonts and sizes: the PDF's fonts (or metric-compatible ones) in the DOCX, body and heading sizes, line spacing from `\baselineskip`, indents, justification | visual difference, elements in place |
| 7.4 | Class styles: title block, abstract, headings, captions and theorem styles for article, report, IEEEtran, acmart, elsarticle, REVTeX; the title-block gaps of [GAPS.md](../corpus/GAPS.md) (A01–A05, A14, A15, B01, B02) | the same, plus missing content |
| 7.5 | Running heads, footers and page numbers from the PDF's page furniture; footnotes as native Word footnotes at the foot of the page ([GAPS.md](../corpus/GAPS.md) F02) | the same |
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
| GitHub Actions run 46731243881, commit `5b7dd7b` (Ubuntu and Windows, Python 3.10 and 3.12) | 4/4 jobs green |

## 7.3 Fonts, sizes and spacing

Date: 1 December 2026.

### What was built

- `tejtex.typeset.make(layout, map, geometry)` measures the Word styles from the PDF; `backend/styles.py` writes them into the DOCX's styles, so the document stays editable through its styles ([layout.md](layout.md#the-fonts-and-styles-of-the-docx)).
  - **Body** (`Normal`, `Body Text`): the font most body glyphs use, its size to half a point, line spacing "at least" `\baselineskip`, first-line indent `\parindent`, paragraph space `\parskip`, justified. The first paragraph after a heading has no indent.
  - **Every other style the map finds** (title, author, date, abstract, headings, caption, footnote text, code, bibliography, compact list paragraphs): font, size, bold and italic from the PDF font most of its elements use; alignment; line spacing scaled with the size; for headings and captions the space above and below (median distance to the nearest element; for a caption only inside its own float); for the abstract its indents. The template's theme fonts, colours and borders are removed from these styles.
  - The title block's spacing is not set: it depends on how the title block is built, which is 7.4.
- The element map records each element's Word style and the PDF font and size of its own text; `tejtex build` makes the map whenever the layout is measured (a map that fails costs only the measured styles and the title section).
- `scripts/fidelity_check.py`: new columns **same size** (text elements whose font size in the Word PDF is within 0.6 pt of the LaTeX PDF's) and **same lines** (paragraphs, headings, captions, bibliography entries and code blocks that have as many lines in Word as in LaTeX); `--plain` measures with the 7.2 styles; `--cm` and `--libertine` try other Word fonts.

### Choosing the Word fonts

The PDFs use Computer Modern (or Latin Modern, CM-Super), Times clones, Libertine and Inconsolata; Word has none of them, and the DOCX must look right on a machine with only Word's fonts. Candidates were compared by advance width on the corpus text (relative to Latin Modern, which has Computer Modern's widths) and then in Word on the six Computer Modern papers (math-article, twocol-tables, tikz-figures, report-structure, custom-packages, lualatex-twocol):

| Word font for Computer Modern | Width vs CM | Same lines (mean) | Visual difference (mean) |
|---|---|---|---|
| **Cambria** | 0.951 | **76.9%** | 82.7% |
| Cambria scaled to 97% | 0.922 | 74.6% | 82.6% |
| Cambria scaled to 105% | 0.999 | 70.9% | 82.3% |
| Times New Roman | 0.902 | 73.3% | 83.1% |
| Georgia scaled to 101% | 0.996 | 71.8% | 82.5% |
| Palatino Linotype scaled to 102% | 1.002 | 71.8% | 84.5% |

A font of exactly Computer Modern's width breaks fewer lines where LaTeX does than Cambria, which is 5% narrower: Word justifies a line only by widening its spaces, TeX also narrows them, so Word needs slightly narrower text to fit the same words on a line. Character scaling was tried through a temporary option and dropped. For Libertine (acmart) Times New Roman (width 0.988) gives 81.9% same lines, Book Antiqua (1.078) 65.4%. The visual difference hardly depends on the font: it is decided by where the lines are, not by the shapes of the letters.

### Validation (Word 16.0, all twelve papers, before → after)

"Before" is the 7.2 state (`--plain`; it reproduces the 7.2 numbers exactly).

| Paper | Pages PDF/DOCX | Visual difference | Same size | Same lines | Left aligned | Same page | In place |
|---|---|---|---|---|---|---|---|
| math-article | 2/2 → 2/2 | 78.2 → 81.7% | 81.2 → 100.0% | 30.0 → 30.0% | 39.1 → 39.1% | 78.3 → 78.3% | 4.3 → 0.0% |
| twocol-tables | 2/2 → 2/2 | 66.8 → 83.6% | 6.9 → 94.4% | 61.1 → 100.0% | 39.0 → 18.3% | 69.5 → 72.0% | 1.2 → 0.0% |
| tikz-figures | 2/1 → 2/1 | 93.3 → 90.1% | 53.8 → 84.6% | 72.7 → 72.7% | 61.5 → 53.8% | 92.3 → 92.3% | 0.0 → 0.0% |
| report-structure | 8/2 → 8/3 | 98.2 → 98.3% | 3.2 → 96.8% | 86.8 → 92.1% | 23.8 → 36.5% | 3.2 → 3.2% | 0.0 → 0.0% |
| custom-packages | 2/1 → 2/1 | 85.0 → 88.4% | 91.3 → 100.0% | 83.3 → 77.8% | 56.5 → 56.5% | 60.9 → 60.9% | 4.3 → 0.0% |
| xelatex-unicode | 1/1 → 1/1 | 86.0 → 89.0% | 75.0 → 100.0% | 100.0 → 100.0% | 77.8 → 77.8% | 100.0 → 100.0% | 0.0 → 0.0% |
| lualatex-twocol | 1/1 → 1/1 | 75.8 → 54.1% | 11.5 → 96.2% | 66.7 → 88.9% | 33.3 → 33.3% | 100.0 → 100.0% | 0.0 → 6.7% |
| ieee-conference | 1/1 → 1/1 | 79.2 → 54.6% | 0.0 → 100.0% | 86.7 → 100.0% | 10.5 → 31.6% | 100.0 → 100.0% | 0.0 → 5.3% |
| ieee-journal | 1/1 → 1/1 | 85.1 → 58.8% | 3.8 → 84.6% | 79.2 → 91.7% | 10.3 → 27.6% | 100.0 → 100.0% | 0.0 → 10.3% |
| elsevier-article | 4/2 → 4/2 | 97.2 → 98.1% | 0.0 → 100.0% | 100.0 → 100.0% | 32.0 → 52.0% | 0.0 → 0.0% | 0.0 → 0.0% |
| aps-revtex | 7/10 → 7/7 | 66.6 → 48.9% | 3.5 → 93.8% | 46.2 → 72.3% | 16.7 → 18.6% | 14.3 → 48.1% | 0.0 → 0.4% |
| acm-sigconf | 6/11 → 6/6 | 72.4 → 39.6% | 1.0 → 100.0% | 41.6 → 84.0% | 34.8 → 56.0% | 16.4 → 83.1% | 0.0 → 0.0% |

Means: visual difference 82.0 → 73.8%, same size 27.6 → 95.9%, same lines 71.2 → 84.1%, left aligned 36.3 → 41.8%, same page 61.2 → 69.8%, in place 0.8 → 1.9%. Native editability is unchanged, as it should be for a formatting step: native text 58.7–100% per paper, exactly as in 7.2.

### Visual comparison

The overlays (`review/7.3/before`, `review/7.3/after`; red LaTeX, blue Word) were viewed for twocol-tables, math-article, xelatex-unicode, the IEEE conference paper, the REVTeX sample (page 2) and the ACM sample (pages 1 and 4), and page 1 of twocol-tables side by side and at 200 dpi:

- The Word text is now set in a serif of the PDF's size, with the PDF's line pitch, indents and justification; paragraphs have the same lines as in LaTeX in 84% of the cases (all of them in twocol-tables, xelatex-unicode, the IEEE conference paper and elsevier-article). Where a paragraph and its LaTeX original start at the same height they now cover each other line for line (REVTeX page 2, IEEE).
- REVTeX and ACM now have as many pages as the PDF (10 → 7 and 11 → 6).
- The first full run showed one error, which the numbers alone had not made obvious: in acmart the abstract's last line reaches 1 pt into the gutter (microtype protrusion), so its indents were measured against the whole page and Word set it one letter per line. Columns now count as crossed only beyond a quarter of the gutter, as in 7.2's title-area test; a test covers it, and the run above is the one after the fix.

Reading the results:

- **What 7.3 controls is right now:** font sizes match for 96% of the text elements (28% before) and line counts for 84% of the paragraphs (71%). Bold and italic of headings, captions and title follow the PDF.
- **Visual difference fell for six papers** (ACM 72.4 → 39.6%, REVTeX 66.6 → 48.9%, IEEE conference 79.2 → 54.6%, IEEE journal 85.1 → 58.8%, lualatex-twocol 75.8 → 54.1%, tikz-figures 93.3 → 90.1%) **and rose for six** (twocol-tables 66.8 → 83.6%, custom-packages, math-article, xelatex-unicode by 3–4 points, report-structure and elsevier-article by under one). The rises have causes that the overlays show and that belong to later steps; they are not wrong sizes or spacing:
  - **The title block is shorter than LaTeX's.** In xelatex-unicode every Word line is in its LaTeX shape but 40 pt higher, because LaTeX's `\maketitle` space above and between title, authors and date is not there yet; the same shift is the main part of math-article, custom-packages and twocol-tables. In twocol-tables the authors, which LaTeX sets side by side, are stacked, and the second one falls into the first column. Before 7.3 the template's large Calibri title happened to take up about the same height. Title-block spacing and side-by-side authors are 7.4 (A02, A05 and the "Abstract" label now added to A05).
  - **Floats stay where they are in the source.** LaTeX puts the tables of twocol-tables at the top of the columns and the wide table at the top of page 2; in Word they follow the paragraph they are written after, so with text of the right size everything fits on page 1 and page 2 is left with the footnotes (Phase 9).
  - **Footnotes** are written at the end of the document, not at the foot of the page (new gap F02, planned for 7.5).
  - **Inline mathematics** in Word is wider than LaTeX's, so math-article keeps only 30% same lines (Phase 8).
- **In place** stays low (1.9%) for the same reasons: an element is in place only when everything above it on the page is.

### Tests

- `tests/test_typeset.py` (10): font table; no styles without a measured layout; body from the layout alone; styles measured from the map (sizes, bold, centred title and caption, heading spacing); numbered headings are left-aligned, the abstract justified with measured indents, the title block centred without spacing, line spacing scaled; columns frame the measures (a box reaching 1 pt into the gutter belongs to its column); caption spacing only inside its float; the DOCX styles (fonts without theme fonts, size, "at least" spacing, no colour or border, justification, no indent for the first paragraph after a heading; package check passes); the template without typeset; a real `tejtex build` in Times.
- `tests/test_fidelity.py`: same size and same lines.
- `tests/test_pdfmap.py`: the elements' style, font and size.

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 603 passed, 8 skipped |
| Windows 11 laptop (Python 3.14, TeX Live 2026, Word 16.0) | 610 passed, 1 skipped (symlinks), 25 min (607 + 1 in the full run, and the three new element-map tests, added during it, run afterwards: 3 passed) |
| GitHub Actions run 46762379952, commit `b4604d1` (Ubuntu and Windows, Python 3.10 and 3.12) | 4/4 jobs green |

## Before 7.4: the 7.3 baseline and where the regressions come from

**Baseline.** The 7.3 Word results of all twelve papers are kept in [corpus/fidelity/7.3-word.json](../corpus/fidelity/7.3-word.json) (overlays in `review/7.3/baseline`); a second run reproduced every number of the 7.3 table exactly. `scripts/fidelity_check.py --baseline corpus/fidelity/7.3-word.json` prints, paper by paper, the change against it. Every later step is compared with this file.

**Measuring the parts separately.** The harness now also reports, per paper:

- *title top*: where the first title line is in Word minus where it is in the PDF (negative: Word is higher);
- *title height*: from the top of the title to the bottom of the last author or date line, in the PDF and in Word;
- *body dy*: the median vertical shift of the first page's top-level headings and paragraphs that start at the same left edge in both;
- *floats in place*: figures and tables on the same page within 20 pt of the PDF's place;
- *footnotes at foot*: footnotes on the same page as in the PDF and in the lower part of the page.

7.3 values (Word − PDF, points):

| Paper | Title top | Title height PDF/Word | Body dy | Floats in place | Footnotes at foot |
|---|---|---|---|---|---|
| math-article | −36.5 | 71.0/110.1 | +42.9 | – | – |
| twocol-tables | −24.3 | 59.0/95.6 | −86.3 | 0 of 3 | 0 of 4 |
| tikz-figures | −36.5 | 46.5/46.9 | −184.9 | – | – |
| report-structure | −225.4 | 146.1/118.6 | – | 0 of 1 | 0 of 2 |
| custom-packages | −36.5 | 46.5/46.9 | −76.5 | – | – |
| xelatex-unicode | −37.0 | 60.3/61.9 | −43.8 | – | – |
| lualatex-twocol | −25.9 | 44.5/46.5 | −10.5 | 0 of 1 | 1 of 1 |
| ieee-conference | −0.9 | 142.5/271.0 | +109.5 | – | – |
| ieee-journal | −0.8 | 72.3/81.0 | −2.1 | – | 3 of 3 |
| elsevier-article | – (title not on page 1 of the PDF) | – | – | 0 of 2 | – |
| aps-revtex | +1.7 | 163.5/123.6 | −59.1 | 1 of 2 | 0 of 7 |
| acm-sigconf | +5.1 | 181.4/211.9 | −188.4 | – | – |

(The footnotes of lualatex-twocol and ieee-journal count as "at the foot" only because those papers have one page and the notes, written at the end of the document, land low on it.)

**twocol-tables, page 1, first column, element by element (7.3):**

| | PDF y | Word y | Cause |
|---|---|---|---|
| Title | 82.0 | 57.7 | `\maketitle` starts 2em + `\null` below the top margin; Word started at the margin (−24.3) |
| Authors | 112–141, side by side | 92–153, stacked | the second author no longer fits beside the first; it fell into the first column (+34) |
| Table 1 (float) | 176.6–258.0 | 361.1 (after the paragraph it is written after) | LaTeX places the float at the top of the column, before the abstract; Word keeps it in the text (≈ −100 for everything below) |
| "Abstract" label | 277.1 | missing | the class prints it; the DOCX did not have it (−25.7) |
| Abstract | 302.8 | 161.2 | sum of the four causes above |
| Footnotes 1–4 | foot of page 1 | end of the document, page 2 | footnotes are not native Word footnotes yet |

The other regressed papers have the same title causes: the title starts 36.5 pt too high in every one-column article (math-article, tikz-figures, custom-packages, xelatex-unicode), and math-article's two authors are stacked. report-structure and elsevier-article are dominated by page breaks (the report's title page and chapters, Elsevier's graphical-abstract and highlights pages), not by the title block.

**Plan, one cause at a time:** title position, title height, authors side by side and abstract labels are 7.4. Floats are left where Word puts them (Phase 9, float placement). Footnotes become native Word footnotes in 7.5 (F02). 7.4 does not move anything to make up for a float or a footnote: a gap that comes from a float in the PDF stays a float error, reported as such.

## 7.4.1 Title block: position, authors side by side, abstract labels, date

Date: 1 December 2026. 7.4 is done in two steps: 7.4.1 places the title block the PDF has; 7.4.2 adds the publisher front matter the DOCX is still missing (affiliations, keywords, CCS concepts, Elsevier and REVTeX front matter: A01–A04, B02, A05, A15).

### What was built

- **Baselines in the element map.** Every element records the baselines of its first and last line (`first`, `last`) and the box of the first line of its own text (`own`), e.g. the "Abstract" label of an abstract element.
- **Title block from baselines** (`typeset.plan`). With the line height and descent Word uses for the substituted fonts (`winAscent + winDescent`, measured from the font files: Cambria 0.950/0.222 em, Times New Roman 0.934/0.216 em including its line gap, …), every title-block paragraph gets the space before it that puts its first baseline where the PDF has it: the title from the top margin, the authors, date, abstract label and abstract from the paragraph above, the first heading or paragraph of the body from the end of the title block. If the element above in the PDF is not part of the title block (a float at the top of the column), the space is measured from it, so the float's absence in Word stays visible as a float error and is not absorbed into the title block.
- **Authors side by side** become a borderless table (fixed layout, no cell margins), one cell per author block, cells centred where the PDF centres the blocks; several rows (IEEE, ACM) and stacked names in one block (acmart) are kept. In two-column documents the one-column title section ends after the table.
- **Abstract labels** from the PDF: the label's text, font and alignment from the element map; a paragraph in the new style *Abstract Title* (article "Abstract", acmart "ABSTRACT"), or a bold/italic run at the start of the abstract when the label is run in (IEEE "Abstract—").
- **`\today`** is the build date (`SOURCE_DATE_EPOCH` if set), as in LaTeX; Pandoc's sandbox gave 1970-01-01.
- The abstract's indents are measured only from abstracts of several lines; a one-line abstract gets none (the template's half-inch indents are removed). A title that is almost as wide as the line is centred.
- `fidelity_check.py`: *title top*, *title height*, *body dy*, *floats in place*, *footnotes at foot*, and `--baseline`.

### Validation (Word 16.0, all twelve papers, 7.3 baseline → 7.4.1)

| Paper | Pages PDF/DOCX | Visual difference | Same size | Same lines | Left aligned | Same page | In place |
|---|---|---|---|---|---|---|---|
| math-article | 2/2 → 2/2 | 81.7 → 77.5% | 100.0 → 100.0% | 30.0 → 30.0% | 39.1 → 47.8% | 78.3 → 73.9% | 0.0 → 0.0% |
| twocol-tables | 2/2 → 2/2 | 83.6 → 79.3% | 94.4 → 94.4% | 100.0 → 100.0% | 18.3 → 19.5% | 72.0 → 69.5% | 0.0 → 4.9% |
| tikz-figures | 2/1 → 2/1 | 90.1 → 81.0% | 84.6 → 84.6% | 72.7 → 72.7% | 53.8 → 53.8% | 92.3 → 92.3% | 0.0 → 23.1% |
| report-structure | 8/3 → 8/3 | 98.3 → 93.1% | 96.8 → 96.8% | 92.1 → 92.1% | 36.5 → 46.0% | 3.2 → 3.2% | 0.0 → 1.6% |
| custom-packages | 2/1 → 2/1 | 88.4 → 73.4% | 100.0 → 100.0% | 77.8 → 77.8% | 56.5 → 56.5% | 60.9 → 60.9% | 0.0 → 13.0% |
| xelatex-unicode | 1/1 → 1/1 | 89.0 → 40.6% | 100.0 → 100.0% | 100.0 → 100.0% | 77.8 → 77.8% | 100.0 → 100.0% | 0.0 → 55.6% |
| lualatex-twocol | 1/1 → 1/1 | 54.1 → 39.7% | 96.2 → 96.2% | 88.9 → 88.9% | 33.3 → 36.7% | 100.0 → 100.0% | 6.7 → 16.7% |
| ieee-conference | 1/1 → 1/1 | 54.6 → 34.4% | 100.0 → 100.0% | 100.0 → 100.0% | 31.6 → 31.6% | 100.0 → 100.0% | 5.3 → 5.3% |
| ieee-journal | 1/1 → 1/1 | 58.8 → 52.4% | 84.6 → 84.6% | 91.7 → 91.7% | 27.6 → 27.6% | 100.0 → 100.0% | 10.3 → 3.4% |
| elsevier-article | 4/2 → 4/2 | 98.1 → 98.0% | 100.0 → 100.0% | 100.0 → 100.0% | 52.0 → 56.0% | 0.0 → 0.0% | 0.0 → 0.0% |
| aps-revtex | 7/7 → 7/7 | 48.9 → 48.9% | 93.8 → 93.8% | 72.3 → 71.5% | 18.6 → 19.4% | 48.1 → 46.5% | 0.4 → 1.2% |
| acm-sigconf | 6/6 → 6/6 | 39.6 → 45.5% | 100.0 → 100.0% | 84.0 → 84.0% | 56.0 → 43.5% | 83.1 → 82.6% | 0.0 → 0.0% |
| mean | | 73.8 → 63.7% | 95.9 → 95.9% | 84.1 → 84.1% | 41.8 → 43.0% | 69.8 → 69.1% | 1.9 → 10.4% |

The title block, part by part (points, Word − PDF):

| Paper | Title top 7.3 → 7.4.1 | Title height PDF: Word 7.3 → 7.4.1 | Body dy 7.3 → 7.4.1 |
|---|---|---|---|
| math-article | −36.5 → +0.6 | 71.0: 110.1 → 92.1 | +42.9 → +23.7 |
| twocol-tables | −24.3 → +0.7 | 59.0: 95.6 → 59.2 | −86.3 → −111.4 |
| tikz-figures | −36.5 → +0.6 | 46.5: 46.9 → 46.3 | −184.9 → −141.0 |
| report-structure | −225.4 → +0.7 | 146.1: 118.6 → 148.3 | – |
| custom-packages | −36.5 → +0.6 | 46.5: 46.9 → 46.3 | −76.5 → −38.5 |
| xelatex-unicode | −37.0 → 0.0 | 60.3: 61.9 → 61.2 | −43.8 → +1.0 |
| lualatex-twocol | −25.9 → −1.0 | 44.5: 46.5 → 45.0 | −10.5 → +1.4 |
| ieee-conference | −0.9 → 0.0 | 142.5: 271.0 → 152.8 | +109.5 → +23.8 |
| ieee-journal | −0.8 → 0.0 | 72.3: 81.0 → 73.2 | −2.1 → +33.7 |
| elsevier-article | – | – | – |
| aps-revtex | +1.7 → +1.7 | 208.6: 123.6 → 208.7 (the PDF height now includes the date line, which the DOCX did not have before) | −59.1 → +73.5 |
| acm-sigconf | +5.1 → +5.1 | 181.4: 211.9 → 181.9 | −188.4 → +35.7 |

### Reading the results

- **The title block is where the PDF has it** in every paper whose title is on the first page: title within 1 pt (5 pt in ACM, whose title box starts with a taller sans-serif capital), title-block height within 2 pt except math-article and the IEEE conference paper.
- **Ten papers improved, one is unchanged, one is worse.** Of the six papers that 7.3 made worse, four are now better than in both 7.2 and 7.3 (math-article, custom-packages, xelatex-unicode, report-structure); twocol-tables (79.3%, 7.2: 66.8%) and elsevier-article (98.0%, 7.2: 97.2%) are better than in 7.3 but not yet than in 7.2, for the reasons below. xelatex-unicode has 56% of its elements in place (0% before); the mean of *in place* went from 1.9% to 10.4%.
- **What is left, cause by cause (none of it compensated):**
  - *twocol-tables:* body dy −111 pt is the float error alone now: Table 1 sits at the top of the first column in LaTeX and after its paragraph in Word (Phase 9); the four footnotes are at the end of the document (F02, 7.5).
  - *math-article:* the title is one line in LaTeX and two in Word: Computer Modern 17 pt is an optical size about 8% narrower than Computer Modern 10 pt scaled up, and Cambria has no optical sizes. Everything below moves down one title line (+21.4 pt). Inline mathematics still breaks lines differently (30% same lines; Phase 8).
  - *ieee-journal* (+33.7 pt): the "Index Terms—" keywords are written as body text (10 pt) instead of the abstract's bold 9 pt and take two lines instead of one; IEEE keywords are front matter (7.4.2).
  - *aps-revtex* (+73.5 pt): the ten `\affiliation`, `\email` and `\collaboration` placeholders take several lines in the title block (A01, 7.4.2).
  - *acm-sigconf* (worse, 39.6 → 45.5%): the title, the 3/3/2 author grid and the abstract are now in place, but the affiliations (A02) are missing under the names, and the raw `CCSXML` text and the CCS/keywords placeholders (B02, A03) push the second column down; in 7.3 the too-tall title block happened to offset part of that. 7.4.2 starts with these.
  - *elsevier-article, report-structure:* page breaks (Elsevier's graphical abstract and highlights pages, the report's title page and chapters) dominate; Elsevier's title and authors are not in the document model at all (A04, 7.4.2).
  - acmart prints "ABSTRACT" in small capitals; the DOCX label is "Abstract" without small capitals.

### Checked in the Word output

The Word PDFs were read back as text and the overlays viewed (twocol-tables, ieee-conference, xelatex-unicode and acm-sigconf page 1):

- article: "Abstract" label present (twocol-tables, math-article); IEEE conference: "Abstract—The abstract goes here." run in, as in the PDF; acmart: the label is present (without small capitals).
- REVTeX: the date line reads "December 1, 2026" (1970-01-01 before); REVTeX's own "(Dated: …)" wording is not there yet.
- Authors side by side in twocol-tables, math-article, the IEEE conference paper (three blocks) and acm-sigconf (3/3/2 grid, two names stacked in the first block), at the PDF's places.
- Native editability is unchanged: every author is a paragraph in the *Author* style inside an ordinary table cell; the labels are text; no image was added.

### Tests

- `tests/test_typeset.py` (+4): the title block from the PDF's baselines (title space from the top margin with Word's line metrics, author rows and cell edges, label, abstract and first heading spaces, no style spacing in the title-block styles, run-in label); no title-block plan when a title element is off page 1 or there is no title, and no abstract spacing when the abstract is off page 1; the DOCX (title spacing, a borderless fixed table with one *Author* paragraph per cell and a single, ordered `tblPr`, the section break in an exact 1 pt paragraph after the table, the *Abstract Title* paragraph, the first heading's space; package check passes); the run-in label as a bold run. A title almost as wide as the line is centred.
- `tests/test_fidelity.py` (+2): the regions (title top and height, body dy, floats, footnotes) and the paper-by-paper comparison with a baseline.
- `tests/test_source.py` (+1): `\today` is the build date, in `\date` and in the text, and a document's own `\renewcommand{\today}` still wins.

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 610 passed, 8 skipped |
| Windows 11 laptop (Python 3.14, TeX Live 2026, Word 16.0) | 617 passed, 1 skipped (symlinks), 26 min |
| GitHub Actions run 46782206055, commit `5f2ca03` (Ubuntu and Windows, Python 3.10 and 3.12) | 4/4 jobs green |

## 7.4.2 Publisher front matter

Date: 1 December 2026.

### What was built

- `tejtex.front`: before Pandoc reads the source, the front-matter commands of acmart, REVTeX, IEEEtran and elsarticle are rewritten on TejTeX's copy of the text into commands Pandoc understands (table in [layout.md](layout.md#publisher-front-matter)). The user's files are not touched; commands inside `verbatim`-like environments are left alone; the placeholders and "not supported" warnings for these commands are gone.
  - **acmart:** one author entry per affiliation block (names, e-mails, institution, "city, state, country" in acmart's order), `\authornote` as a footnote, *CCS Concepts* (grouped by top concept; weights as bold/italic/plain) and *Keywords* as unnumbered headings, the teaser as a figure, *Acknowledgments*; `CCSXML` and `\orcid` dropped because they print nothing.
  - **REVTeX:** authors grouped by affiliation ("A and B", "A, B, and C"), several affiliations joined with "and", "(X Collaboration)", `\altaffiliation`, `\email`, `\homepage` and the title's `\thanks` as footnotes, "(Dated: …)", *Acknowledgments*; `\preprint` dropped (not printed in reprint mode).
  - **IEEEtran:** "Index Terms—…" as a second abstract paragraph, `\IEEEmembership` in italics, `\IEEEPARstart{T}{his}` as the word "This", `\markboth` removed from the body (running heads are 7.5).
  - **elsarticle:** *Graphical Abstract* and *Highlights* headings with their content, "Abstract" and "Keywords:" labels, `\sep` as commas, authors with their non-empty affiliation fields.
- **Author Detail.** When the first line of the author blocks (the names) has another size or shape than the rest, *Author* gets the name look and the rest of each block the new character style *Author Detail* (acmart: names 12 pt, affiliations 10 pt).
- Every author block is one table cell; blocks form rows where the PDF has them (ACM: 3/3/2).
- Abstract labels are written even when the title is not on page 1; abstracts get their measured first-line indent; the measured space for the first body paragraph is applied only when the first paragraph has the measured style (a leftover placeholder paragraph no longer takes it).

### Validation (Word 16.0, all twelve papers)

| Paper | Visual difference 7.3 / 7.4.1 → 7.4.2 | Same size 7.4.1 → 7.4.2 | Same lines 7.4.1 → 7.4.2 | Same page 7.4.1 → 7.4.2 | In place 7.4.1 → 7.4.2 | Native 7.4.1 → 7.4.2 | Missing 7.4.1 → 7.4.2 |
|---|---|---|---|---|---|---|---|
| math-article | 81.7 / 77.5 → 77.6% | 100.0 → 100.0% | 30.0 → 30.0% | 73.9 → 73.9% | 0.0 → 0.0% | 58.7 → 58.7% | 0.0 → 0.0% |
| twocol-tables | 83.6 / 79.3 → 79.3% | 94.4 → 94.4% | 100.0 → 100.0% | 69.5 → 69.5% | 4.9 → 4.9% | 91.2 → 91.2% | 3.5 → 3.5% |
| tikz-figures | 90.1 / 81.0 → 81.0% | 84.6 → 84.6% | 72.7 → 72.7% | 92.3 → 92.3% | 23.1 → 23.1% | 84.1 → 84.1% | 0.0 → 0.0% |
| report-structure | 98.3 / 93.1 → 93.1% | 96.8 → 96.8% | 92.1 → 92.1% | 3.2 → 3.2% | 1.6 → 1.6% | 82.2 → 82.2% | 0.4 → 0.4% |
| custom-packages | 88.4 / 73.4 → 73.4% | 100.0 → 100.0% | 77.8 → 77.8% | 60.9 → 60.9% | 13.0 → 13.0% | 85.6 → 85.6% | 3.9 → 3.9% |
| xelatex-unicode | 89.0 / 40.6 → 40.6% | 100.0 → 100.0% | 100.0 → 100.0% | 100.0 → 100.0% | 55.6 → 55.6% | 88.7 → 88.7% | 0.0 → 0.0% |
| lualatex-twocol | 54.1 / 39.7 → 39.7% | 96.2 → 96.2% | 88.9 → 88.9% | 100.0 → 100.0% | 16.7 → 16.7% | 88.9 → 88.9% | 0.0 → 0.0% |
| ieee-conference | 54.6 / 34.4 → 34.2% | 100.0 → 100.0% | 100.0 → 100.0% | 100.0 → 100.0% | 5.3 → 5.3% | 100.0 → 100.0% | 0.0 → 0.0% |
| ieee-journal | 58.8 / 52.4 → 54.3% | 84.6 → 88.5% | 91.7 → 95.8% | 100.0 → 100.0% | 3.4 → 13.8% | 83.2 → 84.2% | 3.1 → 15.8% |
| elsevier-article | 98.1 / 98.0 → 97.4% | 100.0 → 93.5% | 100.0 → 100.0% | 0.0 → 3.2% | 0.0 → 0.0% | 70.1 → 75.8% | 6.7 → 1.0% |
| aps-revtex | 48.9 / 48.9 → 48.6% | 93.8 → 92.7% | 71.5 → 73.1% | 46.5 → 46.6% | 1.2 → 0.8% | 87.9 → 89.6% | 8.7 → 7.0% |
| acm-sigconf | 39.6 / 45.5 → 44.0% | 100.0 → 99.5% | 84.0 → 85.3% | 82.6 → 71.5% | 0.0 → 0.0% | 87.7 → 90.0% | 10.8 → 8.5% |
| mean | 73.8 / 63.7 → 63.6% | 95.9 → 95.5% | 84.1 → 84.6% | 69.1 → 68.4% | 10.4 → 11.2% | 84.0 → 84.9% | 3.1 → 3.3% |


Only the four publisher papers change (the others are identical to 7.4.1, as they should be):

- **acm-sigconf** (45.5 → 44.0%): the title and the 3/3/2 grid of author blocks, now with institutions, places and e-mails, are where the PDF has them (each block within 1–5 pt; title-block height 216.8 pt in the PDF, 218.1 pt in Word); CCS Concepts and Keywords follow the abstract; 2.3% more of the PDF's text is accounted for. Still 4.4 points worse than 7.3 (39.6%): the teaser figure, which LaTeX puts across the page between the authors and the abstract, is a float that Word places after the keywords, so the abstract and the first column are 145 pt higher (body dy −144.5 pt; Phase 9); the ACM Reference Format, copyright and permission blocks are not generated (A03, open).
- **aps-revtex** (48.9 → 48.6%): the title block reproduces the PDF line for line (four author groups, affiliations joined with "and", collaborations, "(Dated: December 1, 2026)"); the four author notes and the title note are footnotes (at the end of the document until 7.5). The first-column headings and paragraphs below the abstract are 6–20 pt from their PDF places (body dy was +73.5 pt in 7.4.1, from the placeholder lines); the page-1 median of −86 pt also includes second-column elements.
- **ieee-journal** (52.4 → 54.3%, 7.3: 58.8%; in place 3.4 → 13.8%): memberships, the "Index Terms—" keywords in the abstract's bold 9 pt, and the first word are now there; the `\markboth` placeholder line is gone. The element map does not locate the first paragraph, which LaTeX sets around a two-line drop cap, so its 166 glyphs count as missing (missing 3.1 → 15.8%) although the DOCX has the text (new gap E06).
- **elsevier-article** (98.0 → 97.4%): "Graphical Abstract", "Highlights", "Abstract" and "Keywords:" are in the DOCX; missing text 6.7 → 1.0%. The class puts the graphical abstract and the highlights on their own pages before the title page; the DOCX has them after the abstract and without page breaks (7.6).

### Checked in the Word output

Read back from the Word PDFs and seen in the overlays (acm-sigconf and aps-revtex page 1):

- acm-sigconf: every author block with institution, place and e-mail in acmart's order (`pdftotext -layout` of the Word PDF matches the LaTeX PDF's lines); "CCS Concepts" and "Keywords" with their text; no `<ccs2012>` text; "Acknowledgments".
- aps-revtex: "Ann Author[†] and Second Author[‡] / Authors' institution and/or address / This line break forced with \\ / (MUSO Collaboration)", the Charlie Author group with "… forced and / Third institution …", "(Dated: December 1, 2026)", the footnotes "Also at Physics Department, XYZ University.", the e-mail and the homepage; "Acknowledgments".
- ieee-journal: "Michael Shell, Member, IEEE, John Doe, Fellow, OSA, and Jane Doe, Life Fellow, IEEE"; "Index Terms—IEEE, IEEEtran, journal, LaTeX, paper, template."; "This demo file …"; no running-head line in the body.
- elsevier-article: "Abstract", "Graphical Abstract", "Highlights" with its two items, "Keywords:".
- No placeholder for any of the rewritten commands; every author is still an ordinary paragraph in an ordinary table cell, and the new headings are Word headings.

The 7.4 results are kept in [corpus/fidelity/7.4-word.json](../corpus/fidelity/7.4-word.json) as the baseline for 7.5.

### What remains open in the front matter

- acmart: the ACM Reference Format paragraph, the copyright/permission block with conference, ISBN and DOI, `\received` dates, the second author's note mark (`\authornotemark`); small capitals of the "ABSTRACT" label (A03).
- elsarticle: the order and the page breaks of the graphical-abstract and highlights pages (7.6); an affiliation whose fields are all empty prints ",,,,," in the PDF and nothing in the DOCX.
- IEEE: the drop cap itself (a two-line initial would need a frame) and its paragraph in the element map (E06).
- Class titles still missing: appendix labels ("Appendix A", "APPENDIX A") (A05, with F01 numbering).

### Tests

- `tests/test_front.py` (6, new): ACM author blocks, affiliations, e-mails, notes, CCS concepts with weights, keywords, `CCSXML`, teaser and acknowledgments (and nothing rewritten inside `verbatim`); REVTeX groups, name lists, affiliations with "and", collaborations, notes, title note, date and preprint; IEEE keywords in the abstract, memberships, `\IEEEPARstart`, `\markboth`; Elsevier titles, keywords, abstract label and affiliations; other classes untouched; a real Pandoc run of an acmart document has the author blocks in the document model, the CCS and keyword headings, and no placeholder.
- `tests/test_typeset.py` (+3): author blocks form rows and get *Author Detail*; the first-body space only on the measured paragraph; the abstract's first-line indent.


| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 619 passed, 8 skipped |
| Windows 11 laptop (Python 3.14, TeX Live 2026, Word 16.0) | 626 passed, 1 skipped (symlinks), 21 min (a first run stopped at 45% without an error while the laptop was unattended; the second run completed) |
| GitHub Actions run 46899701868, commit `96ec99c` (Ubuntu and Windows, Python 3.10 and 3.12) | 4/4 jobs green |

## 7.5 Footnotes, running heads and page numbers

Date: 2 December 2026. Compared with the 7.4 baseline in [corpus/fidelity/7.4-word.json](../corpus/fidelity/7.4-word.json), which is unchanged.

### What was built

- **Native Word footnotes** (`backend/writer.py`): every `\footnote`, `\thanks` and author note is a `w:footnote` in `word/footnotes.xml` (with Word's separator and continuation separator), referenced from the text by `w:footnoteReference`. Body notes use Word's automatic numbering (`w:footnoteRef`), so Word renumbers them when notes are added, deleted or moved; notes the class marks with symbols (∗ † ‡ §) or letters use Word custom marks, with the mark in the same run as the reference (Word cannot export a document where the mark is in a separate run). Notes inside table cells, several notes in one paragraph, and links or bookmarks inside notes work; the note's links get relationships of the footnotes part. The package check (`backend/check.py`) checks the footnotes part: relationships, styles, unique ids, every reference defined and every note referenced, and links/bookmarks across the document and the notes.
- **Marks as the class prints them** (`ir/build.py`): IEEEtran prints its `\thanks` notes without a mark, so they get an invisible custom mark (a zero-width space; an empty custom mark makes Word's PDF export fail, which was checked); REVTeX letters the notes inside a table a, b, … and restarts for each table, so the DOCX does too.
- **Footnote layout from the PDF** (`typeset.py`): the *Footnote Text* style starts the first line where the PDF's mark starts and has a tab stop where the PDF's note text starts; the mark is followed by a tab, so the text starts at the PDF's place whatever the mark's width (twocol-tables: 69.2 pt in the PDF, 69.3 pt in Word; aps-revtex: 62.5 pt in both). Unmarked notes get the PDF's first-line indent (IEEE: 7.9 pt).
- **Running heads and footers** (`tejtex.furniture`, `backend/page.py`): the PDF's head and foot lines (outside the text block) are split into pieces where the glyphs leave a gap of more than 1.5 em; each piece is left, centred or right on the text block and becomes text on tab stops in the Word header or footer; a piece equal to the page's label is a `PAGE` field. The most frequent pattern decides the odd pages, the even pages (two-sided documents) and the first page, and Word's "different first page" and "different odd and even pages" follow the PDF. The *Header* and *Footer* styles' own tab stops are cleared in these paragraphs.
- **Page numbers**: `PAGE` fields in the font and size of the PDF's number; header and footer distances that put Word's baselines on the PDF's (Word line metrics of the font); lower-roman numbering when the PDF's labels are roman.
- **Harness** (`scripts/fidelity_check.py`): Word lines above and below the text block are page furniture, as they are in the PDF; before, they were read as body text and matched to elements (in the first 7.5 run math-article's display equations were matched to the Word page numbers, left aligned 43.5 → 34.8%). New column *running heads and page numbers in place*: head and foot pieces of the PDF with a Word piece of the same text on the same page whose left edge, right edge or centre is within 4 pt and whose baseline is within 4 pt. A PDF left over from an earlier render is deleted before rendering.

### Validation (Word 16.0, all twelve papers, 7.4 → 7.5)

| Paper | Pages PDF/DOCX | Visual difference | Same size | Same lines | Left aligned | Same page | In place |
|---|---|---|---|---|---|---|---|
| math-article | 2/2 | 77.6 → 77.6% | 100.0 → 100.0% | 30.0 → 30.0% | 43.5 → 43.5% | 73.9 → 73.9% | 0.0 → 0.0% |
| twocol-tables | 2/2 | 79.3 → 78.8% | 94.4 → 94.4% | 100.0 → 88.9% | 19.5 → 26.8% | 69.5 → 79.3% | 4.9 → 2.4% |
| tikz-figures | 2/1 | 81.0 → 81.0% | 84.6 → 84.6% | 72.7 → 72.7% | 53.8 → 53.8% | 92.3 → 92.3% | 23.1 → 23.1% |
| report-structure | 8/3 | 93.1 → 93.1% | 96.8 → 100.0% | 92.1 → 92.1% | 46.0 → 47.6% | 3.2 → 3.2% | 1.6 → 1.6% |
| custom-packages | 2/1 | 73.4 → 73.4% | 100.0 → 100.0% | 77.8 → 77.8% | 56.5 → 56.5% | 60.9 → 60.9% | 13.0 → 13.0% |
| xelatex-unicode | 1/1 | 40.6 → 40.5% | 100.0 → 100.0% | 100.0 → 100.0% | 77.8 → 77.8% | 100.0 → 100.0% | 55.6 → 55.6% |
| lualatex-twocol | 1/1 | 39.7 → 40.3% | 96.2 → 96.2% | 88.9 → 88.9% | 36.7 → 40.0% | 100.0 → 100.0% | 16.7 → 23.3% |
| ieee-conference | 1/1 | 34.2 → 34.2% | 100.0 → 100.0% | 100.0 → 100.0% | 31.6 → 31.6% | 100.0 → 100.0% | 5.3 → 5.3% |
| ieee-journal | 1/1 | 54.3 → 42.3% | 88.5 → 88.5% | 95.8 → 91.7% | 34.5 → 48.3% | 100.0 → 100.0% | 13.8 → 31.0% |
| elsevier-article | 4/2 | 97.4 → 97.4% | 93.5 → 93.5% | 100.0 → 100.0% | 45.2 → 45.2% | 3.2 → 3.2% | 0.0 → 0.0% |
| aps-revtex | 7/7 | 48.6 → 45.0% | 92.7 → 94.7% | 73.1 → 72.6% | 18.6 → 26.0% | 46.6 → 57.4% | 0.8 → 3.0% |
| acm-sigconf | 6/6 | 44.0 → 41.4% | 99.5 → 99.5% | 85.3 → 85.3% | 46.7 → 52.3% | 71.5 → 75.2% | 0.0 → 4.7% |
| mean | | 63.6 → 62.1% | 95.5 → 96.0% | 84.6 → 83.3% | 42.5 → 45.8% | 68.4 → 70.4% | 11.2 → 13.6% |

| Paper | Footnotes at foot 7.4 → 7.5 | Body dy 7.4 → 7.5 | Running heads and page numbers in place | Native | Missing |
|---|---|---|---|---|---|
| math-article | – | +23.7 → +23.7 pt | 2 of 2 | 58.7 → 58.7% | 0.0 → 0.0% |
| twocol-tables | 0 → 100% of 4 | −111.4 → −111.4 pt | 2 of 2 | 91.2 → 91.2% | 3.5 → 3.5% |
| tikz-figures | – | −141.0 → −141.0 pt | 1 of 2 (DOCX has 1 page) | 84.1 → 84.1% | 0.0 → 0.0% |
| report-structure | 0 → 0% of 2 | – | 0 of 6 (DOCX has 3 pages, PDF 8) | 82.2 → 82.2% | 0.4 → 0.4% |
| custom-packages | – | −38.5 → −38.5 pt | 1 of 2 (DOCX has 1 page) | 85.6 → 85.6% | 3.9 → 3.9% |
| xelatex-unicode | – | +1.0 → +1.0 pt | 1 of 1 | 88.7 → 88.7% | 0.0 → 0.0% |
| lualatex-twocol | 100 → 100% of 1 | +1.4 → +1.4 pt | 1 of 1 | 88.9 → 88.9% | 0.0 → 0.0% |
| ieee-conference | – | +23.8 → +23.8 pt | – (none in the PDF) | 100.0 → 100.0% | 0.0 → 0.0% |
| ieee-journal | 100 → 100% of 3 | +8.6 → +8.6 pt | 2 of 2 | 84.2 → 84.2% | 15.8 → 15.8% |
| elsevier-article | – | +55.8 → +55.8 pt | 0 of 1 (front-matter pages, F05) | 75.8 → 75.8% | 1.0 → 1.0% |
| aps-revtex | 0 → 90% of 10 | −86.0 → −3.3 pt | 6 of 7 (the seventh is not page furniture, see below) | 89.6 → 89.6% | 7.0 → 7.1% |
| acm-sigconf | 0 → 100% of 1 | −144.5 → −144.5 pt | 10 of 10 | 90.0 → 90.0% | 8.5 → 8.5% |

The 7.4 values of 100% for lualatex-twocol and ieee-journal are one-page papers whose notes, at the end of the document, happened to be in the lower part of the page.

### Reading the results, paper by paper

- **twocol-tables** (79.3 → 78.8%): the four notes (∗, 1, 2, 3) are at the foot of the first column of page 1, in the PDF's order, with the PDF's numbers and the text at the PDF's left edge; the page numbers are centred in the footer of both pages. *Same lines* (100 → 88.9%) and *in place* (4.9 → 2.4%) went down because two blocks now break differently: the paragraph that carries note 2 is 5 lines in Word and 6 in the PDF, because the native superscript mark is narrower than the "[2]" text that 7.4 put there, so "2 Method" and its paragraph are 14 pt higher than in the PDF (in 7.4 they were in place only because the wider "[2]" made up for Cambria's narrower lines); and the last note fits on one line in Word and takes two in the PDF. Both are line-breaking differences of the fonts, the subject of 7.6; nothing else on the page moved.
- **aps-revtex** (48.6 → 45.0%): the title note and the three author notes (∗ † ‡ §) are at the foot of page 1 with the note text at 62.5 pt as in the PDF; the first-column text below the abstract is where the PDF has it (body dy −86.0 → −3.3 pt, because the notes no longer push it); page numbers at the top right of pages 2–7 and none on page 1. Table notes are lettered a, b per table as in the PDF, but at the foot of the page (REVTeX sets them under the table, A07). Footnotes at foot 9 of 10: the tenth is the body note that REVTeX's reprint style moves into the bibliography as entry [7] (F03). Pages 3 and 5 differ a little more than in 7.4 (49.7 → 51.3%, 43.6 → 47.8%) because the notes now take room at the foot of pages 1, 3, 4 and 5 and text moves on; the other five pages improve. The seventh head/foot piece of the PDF is not page furniture: it is the lowered "E" of a "BibTeX" logo on the last line of page 2, which falls just below the text block.
- **ieee-journal** (54.3 → 42.3%, in place 13.8 → 31.0%): the running head "JOURNAL OF LATEX CLASS FILES, VOL. 14, NO. 8, AUGUST 2015" with the page number at the right margin is where the PDF has it; the three `\thanks` notes are at the foot without marks, as IEEEtran prints them, and the author line has no marks. *Same lines* 95.8 → 91.7%: the first note spans the page width in Word (2 lines) but the first column in the PDF (3 lines), because its reference is in the one-column title section (F04).
- **acm-sigconf** (44.0 → 41.4%): "Conference acronym 'XX, June 03–05, 2018, Woodstock, NY" and "Trovato et al." on even pages, "The Name of the Title Is Hope" and the conference on odd pages, nothing on page 1, as in the PDF; the author note "Both authors contributed equally to this research." is a footnote on page 1. The odd-page conference text ends at the right margin in both; it starts 4.6 pt further left in Word because Times New Roman is wider than Linux Biolinum (a right-aligned piece is compared by its right edge). The body is still 144 pt high on page 1 because of the teaser float (Phase 9).
- **lualatex-twocol** (39.7 → 40.3%): the note is at the foot of the first column (777.2 pt in Word, 778.1 pt in the PDF) with its text at 70.9 pt (PDF 71.0 pt) and the page number centred; in place 16.7 → 23.3%, left aligned 36.7 → 40.0%. The visual difference rose by 0.6 points: in 7.4 the note's text sat at the end of the body, over other lines of the PDF page, which the ink measure counts as overlap; Word's footnote separator is also longer than LaTeX's rule (2 in against 0.4 of the column, F04). No element moved away from its PDF place.
- **math-article, tikz-figures, custom-packages, xelatex-unicode**: centred page numbers; the visual difference is unchanged (±0.1). tikz-figures and custom-packages have one DOCX page for two PDF pages, so the PDF's second page number has no counterpart (page structure, 7.6).
- **report-structure**: page numbers centred in the footer, none on the first page, mirrored for the two-sided layout; the DOCX has 3 pages for the PDF's 8 (title page, chapters on new pages), so neither the numbers nor the two notes are on the PDF's pages (7.6, F05).
- **elsevier-article**: elsarticle numbers the title page 1 after two unnumbered front-matter pages; the DOCX has neither the separate pages nor the restart (F05).
- **ieee-conference**: no notes and no running heads; unchanged.

### Footnote acceptance check

A check document ([review/7.5/notes/main.tex](../../review/7.5/notes/main.tex), article: a title note, two author notes, two notes in one paragraph, a note in a table cell and a note with a link) was built with `tejtex build` and rendered by Word. The Word PDF has all seven notes at the foot of page 1, in this order and with these marks: "∗ Title note. † Author note. ‡ Second author note. 1 First body note. 2 Second body note, same paragraph. 3 Note in a table cell. 4 Third body note with a link: https://example.org.", and the marks in the text: "Footnote Check∗", "Ann Author†", "Bo Writer‡", "One sentence¹ and another²", "Value³", "note.⁴" (Word shows the first symbol as "*", F04). LaTeX prints the table note's mark but drops its text, a known `tabular` limitation; the DOCX keeps the text (B05). In `word/footnotes.xml` the four body notes use Word's automatic number (`w:footnoteRef`) and the three title-block notes custom marks; each note is an ordinary *Footnote Text* paragraph with a tab after the mark.

Editing was checked in Word itself ([review/7.5/edit.vbs](../../review/7.5/edit.vbs), Word's own hidden instance, on a copy): Word lists the seven notes as footnotes (three with the custom marks ∗ † ‡, four automatic); a note inserted with Word's *Insert Footnote* before "and another" became number 2, and after the old note 2 was deleted the rest renumbered to 1, 2, 3, 4 ("1 First body note. 2 Inserted note. 3 Note in a table cell. 4 Third body note with a link" in the exported PDF), all still at the foot of page 1.

The corpus covers the other cases: several notes on one page (twocol-tables page 1: four; aps-revtex page 1: four; aps-revtex pages 4 and 5: two each), notes in the title block (twocol-tables ∗, aps-revtex ∗ † ‡ §, ieee-journal unmarked, acm-sigconf author note) and notes in tables (aps-revtex a, b per table). In every paper with one page of notes, the notes are at the foot of the page that refers to them.

### Checked in the Word output

Read back from the Word PDFs with `pdftotext -layout` and seen in the overlays:

- ieee-journal: "JOURNAL OF LATEX CLASS FILES, VOL. 14, NO. 8, AUGUST 2015" at the top left and "1" at the right margin (557–562 pt in both); the author line "Michael Shell, Member, IEEE, John Doe, Fellow, OSA, and Jane Doe, Life Fellow, IEEE" without marks; the notes "M. Shell was with …", "J. Doe and J. Doe are with Anonymous University.", "Manuscript received April 19, 2005; revised August 26, 2015." at the foot, unmarked.
- aps-revtex: "2" … "7" at the top right of pages 2–7, nothing on page 1; "∗ A footnote to the article title", "† Also at Physics Department, XYZ University.", "‡ Second.Author@institution.edu", "§ http://www.Second.institution.edu/~Charlie.Author" at the foot of page 1; "a Note a.", "b Note b." on page 4; "a Some tables require footnotes.", "b Some tables need more than one footnote." on page 5.
- acm-sigconf: the even and odd running heads above on pages 2–6.
- twocol-tables: "∗ Corresponding author.", "1 All numbers are medians of five runs on the same machine.", "2 We only consider disjunctive queries.", "3 The metadata adds between four and seven percent to the index size." at the foot of page 1; "1" and "2" centred at the foot of the pages.
- report-structure: "2" and "3" centred at the foot of pages 2 and 3, nothing on page 1.
- The running heads are in Word's headers and the page numbers are `PAGE` fields: they follow when Word repaginates.

The first Word run showed two placement errors that were fixed before the run above: the *Header* and *Footer* styles of the Word template have their own tab stops (centre 234 pt, right 468 pt), which caught the tab before the IEEE page number (it stood right after the head text) and put the centred page numbers 18 pt left of the centre; and the harness's reading of the Word head/foot lines as body text described above.

The 7.5 results are kept in [corpus/fidelity/7.5-word.json](../corpus/fidelity/7.5-word.json) as the baseline for 7.6.

### What remains open

- F03: REVTeX's reprint style puts body footnotes into the bibliography; the DOCX has a page footnote.
- F04: Word's footnote separator is about 2 in long (LaTeX: 0.4 of the column in article); the first symbol is "*" instead of "∗" (Times New Roman, Palatino Linotype and Arial have no U+2217); notes referenced from the one-column title section of a two-column document span the page in Word.
- F05: page-number restarts and unnumbered front-matter pages need Word sections (report title page, Elsevier front matter), with 7.6's page locking.
- A07: REVTeX's table notes are under the table in the PDF and at the page foot in Word; `\footnotemark[n]` and `\footnotetext[n]` are still placeholders.
- A19 (new): an article without `\date` prints the build date; the DOCX has no date line.
- Running heads whose text changes from page to page (the current section) keep the most frequent text; none of the twelve papers has one.

### Tests

- `tests/test_furniture.py` (8, new): head lines split at wide gaps between glyphs; page numbers in heads and roman labels; nothing without furniture; DOCX headers and footers for first, odd and even pages with `PAGE` fields, the used tab stops only and the style's tab stops cleared; native footnotes numbered in the title block, the body, a table cell and with a link; an unmarked title note.
- `tests/test_typeset.py` (+2): footnote mark and text starts from the map; the tab after the mark when the style has one and a space when it has not.
- `tests/test_front.py` (+2, real Pandoc): IEEEtran title notes without a mark (article: "∗"); REVTeX table notes lettered per table, also in a `ruledtabular` with a `d` column.
- `tests/test_fidelity.py` (+1): Word head and foot lines leave the body; head pieces compared by text, page, edge and baseline.
- Ten tests that expected `[n]` notes at the end of the document now check native footnotes (`test_backend`, `test_integration`, `test_output`, `test_paragraphs`, `test_bookmarks`).

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 632 passed, 8 skipped |
| Windows 11 laptop (Python 3.14, TeX Live 2026, Word 16.0) | 637 passed, 3 skipped, 21 min (symlinks; Smart App Control now blocks `tejtex.exe`, so the two tests that run the `.exe` are skipped and `python -m tejtex` is used) |
| GitHub Actions run 46931184942, commit `b7ca64e` (Ubuntu and Windows, Python 3.10 and 3.12) | 4/4 jobs green |

## 7.6 Line and page locking

Date: 2 December 2026. Compared with the 7.5 baseline in [corpus/fidelity/7.5-word.json](../corpus/fidelity/7.5-word.json), which is unchanged, and with the same code built with `--reflow`.

### What was built

- **Lines locked to the PDF** (`pdfmap.Mapper.breaks`, `backend/writer.py`). The element map knows which PDF line every matched word of the document model is on. Where two words of one paragraph are on different lines, the DOCX gets a manual line break (`w:br`) instead of the space; Word justifies lines that end with a manual break, so a locked line fills the measure as in the PDF. Locked are body paragraphs, headings, list items, captions, theorem text, the abstract and footnotes.
- **Hyphenated words** are written as the PDF shows them: the first part with a hyphen, then the line break (Kiran's choice on 2 December: Word does not show an optional hyphen before a manual line break, which was checked in Word).
- **Lines too wide for Word** are condensed. Each locked line is measured in its Word font (advance widths read from the installed Cambria, Times New Roman, Palatino Linotype, Arial and Consolas files, `backend/fonts.py`; they agree with Pillow's measurement to 0.05%); a line wider than the PDF's line gets the smallest negative character spacing that fits, in steps of 1/20 pt, at most 1/20 em per character, which covers the widest font differences (Consolas against Computer Modern's typewriter, about 5%). A line that needs more is two PDF lines whose break the map missed; a first version without this limit squeezed such ACM lines by up to 2.4 pt per character. Before this, Word wrapped about one ACM paragraph in two into an extra line (ACM same lines 85.3 → 70.6% in the second run, 85.9% with condensing). Without the fonts on the build machine nothing is condensed.
- **Page breaks.** In one-column layouts a paragraph the PDF continues on the next page gets a page break at that line, a block that starts a new page gets *Page break before*; the report's title page and abstract page are pages of their own. In two-column layouts only lines are locked (see below).
- **Pages before the title.** Content the PDF prints on pages before the title block (elsarticle's graphical abstract and highlights) is written first, and the title block starts a new page.
- **Not locked** (Word breaks them, GAPS F06): paragraphs with inline mathematics or placeholders, whose TeX source text is much wider than the typeset formula; paragraphs the map matches below 95% (for example bibliography entries TejTeX formats differently from the `.bbl`, B04); table cells, the title block and code.
- **Alignment fix found by locking.** An indented block whose lines end flush right (article's abstract) was classed as centred in 7.3; Word's natural wrapping hid this, locked lines showed it. Such blocks are now justified.
- `--reflow` turns all locking off; with it the twelve papers reproduce the 7.5 results exactly (math-article's abstract alignment apart).
- **Harness**: new column *same line text* (PDF body lines with at least three words that Word has word for word) and `--reflow`.

### Why two-column layouts lock lines only

The first run also forced Word's column breaks where the PDF's columns end. REVTeX went from 7 to 13 pages and ACM from 6 to 11: in Word, figures and tables stay where they are anchored, while LaTeX floats them to the tops of columns, so a Word column often holds more than the PDF's; a forced break after an overfull column leaves the next column nearly empty, and the error repeats on every page. A column break is only safe once floats are placed as in the PDF (Phase 9, GAPS F07). A second error of the first run was also fixed: the step from the full-width title area into the first column counted as a column break and moved the body of REVTeX's first page to page 2.

### Validation (Word 16.0, all twelve papers, 7.5 → 7.6)

*Same line text* has no 7.5 value; its left value is the same code with `--reflow`, which reproduces 7.5.

| Paper | Pages PDF/DOCX 7.5 → 7.6 | Visual difference | Same lines | Same line text (reflow → locked) | Same page | In place | Footnotes at foot |
|---|---|---|---|---|---|---|---|
| math-article | 2/2 → 2 | 77.6 → 77.5% | 30.0 → 30.0% | 10.2 → 10.2% | 73.9 → 73.9% | 0.0 → 0.0% | – |
| twocol-tables | 2/2 → 2 | 78.8 → 77.0% | 88.9 → 94.4% | 44.6 → 71.4% | 79.3 → 76.8% | 2.4 → 4.9% | 100 → 75% |
| tikz-figures | 2/1 → 1 | 81.0 → 80.6% | 72.7 → 72.7% | 33.3 → 53.3% | 92.3 → 92.3% | 23.1 → 23.1% | – |
| report-structure | 8/3 → 7 | 93.1 → 80.9% | 92.1 → 97.4% | 67.3 → 73.1% | 3.2 → 4.8% | 1.6 → 1.6% | 0 → 0% |
| custom-packages | 2/1 → 2 | 73.4 → 54.7% | 77.8 → 88.9% | 13.5 → 13.5% | 60.9 → 100.0% | 13.0 → 21.7% | – |
| xelatex-unicode | 1/1 → 1 | 40.5 → 40.6% | 100.0 → 100.0% | 41.7 → 41.7% | 100.0 → 100.0% | 55.6 → 55.6% | – |
| lualatex-twocol | 1/1 → 1 | 40.3 → 40.3% | 88.9 → 88.9% | 48.0 → 48.0% | 100.0 → 100.0% | 23.3 → 23.3% | 100 → 100% |
| ieee-conference | 1/1 → 1 | 34.2 → 34.5% | 100.0 → 100.0% | 50.0 → 59.1% | 100.0 → 100.0% | 5.3 → 5.3% | – |
| ieee-journal | 1/1 → 1 | 42.3 → 42.3% | 91.7 → 95.8% | 68.2 → 63.6% | 100.0 → 100.0% | 31.0 → 31.0% | 100 → 100% |
| elsevier-article | 4/2 → 4 | 97.4 → 85.9% | 100.0 → 100.0% | 46.2 → 46.2% | 3.2 → 100.0% | 0.0 → 0.0% | – |
| aps-revtex | 7/7 → 8 | 45.0 → 53.2% | 72.6 → 74.8% | 14.4 → 34.8% | 57.4 → 51.7% | 3.0 → 3.4% | 90 → 70% |
| acm-sigconf | 6/6 → 6 | 41.4 → 43.7% | 85.3 → 85.9% | 27.8 → 55.4% | 75.2 → 75.7% | 4.7 → 0.5% | 100 → 100% |
| mean | | 62.1 → 59.3% | 83.3 → 85.7% | 38.8 → 47.5% | 70.4 → 81.3% | 13.6 → 14.2% | |

Native text is unchanged (84.9% mean); left aligned 45.8 → 46.8%.

### Reading the results, paper by paper

- **custom-packages** (73.4 → 54.7%, same page 60.9 → 100%): the PDF's page break is now in the DOCX, so the second page holds the PDF's second page (2 pages instead of 1). Its lines are not locked: most paragraphs contain `siunitx` or mathematics written as TeX source (same line text stays 13.5%).
- **report-structure** (93.1 → 80.9%): title page, abstract page and every chapter, the appendix and the bibliography start a new page as in the PDF (7 pages; the PDF's 8th is the table of contents, which is still a placeholder, A13); the title page is within 13% of the PDF. Page numbers: Word prints 2 on the abstract page, LaTeX none (F05).
- **elsevier-article** (97.4 → 85.9%, same page 3.2 → 100%): the graphical abstract and the highlights come first, each on its own page, then the abstract page and the body, so every element is on the PDF's page; the remaining difference is the heading sizes of the two front pages and display mathematics as TeX source on pages 3 and 4. A04 closed.
- **twocol-tables** (78.8 → 77.0%, same line text 44.6 → 71.4%): 30 of the 34 body lines of the PDF are in Word word for word (`pdftotext` of both); the last note now takes two lines as in the PDF. Footnotes at foot 4/4 → 3/4: the paragraph with note 3 now ends at the top of page 2 in Word, and the note follows its reference there, because Word's first column also holds Table 1, which LaTeX floats away (F07, Phase 9).
- **aps-revtex** (45.0 → 53.2%) and **acm-sigconf** (41.4 → 43.7%): the lines are right much more often (same line text 14.4 → 34.8%, 27.8 → 55.4%; same lines 72.6 → 74.8%, 85.3 → 85.9%), but the pages are fuller. With Word's own breaking, Cambria's narrower text took fewer lines than LaTeX and so made room for content that is too tall in Word: display mathematics as TeX source (REVTeX equations up to 100 pt taller), run-in headings on a line of their own (D05), REVTeX tables read as paragraphs (D02) and floats at their anchors (ACM's teaser keeps the first page 144 pt high). Locked lines no longer hide these errors. REVTeX's text now runs onto an eighth page, which the measure counts as 100% different: its seven pages average 46.5% (7.5: 45.0%). A run without the limit on condensing kept 7 pages (47.3%) only by squeezing two-line segments by up to 2.4 pt per character, so the limit stays. Two more of REVTeX's footnotes are no longer on the PDF's page (footnotes at foot 9 → 7 of 10). ACM keeps its 6 pages and more of its elements are on the PDF's page (75.2 → 75.7%).
- **ieee-journal** (42.3%, unchanged): same lines 91.7 → 95.8%; same line text 68.2 → 63.6% because the `\LaTeX` logos and the drop-cap paragraph (E06) are not matched word for word and the hyphenated "tem-plate" of the keywords was located before the word; the page is otherwise unchanged.
- **math-article, xelatex-unicode, lualatex-twocol**: their paragraphs carry inline mathematics and are not locked (F06); the abstract of math-article is now justified with the PDF's lines.
- **tikz-figures, ieee-conference**: lines locked (same line text 33.3 → 53.3%, 50.0 → 59.1%); visual difference within ±0.4.

### Checked in the Word output

- twocol-tables: the paragraphs read line for line as in the PDF ("We compare three indexing strategies for sparse retrieval / on four public collections. Block-max pruning gives the / …", "Impact ordering is attractive when mem- / ory is the binding constraint."), with Word's justification; the note "3 The metadata adds between four and seven percent to the / index size." in two lines.
- elsevier-article: page 1 "Graphical Abstract", page 2 "Highlights" with its two items, page 3 "Abstract", "Abstract text.", "Keywords:", "1 Example Section", page 4 the rest.
- report-structure: page 1 the title page, page 2 "Abstract" and its text, then each chapter on a new page.
- A Word test document (`review/7.6/t1.docx`) showed that Word stretches a justified line ending with a manual break and hides an optional hyphen before one; the second fact decided the hyphen question.
- Every locked paragraph is still one Word paragraph of ordinary runs; only line breaks, hyphens at locked line ends and a character spacing on lines Word would otherwise wrap are added. Condensed are 76 of ACM's 290 locked lines (Times New Roman for Libertine), 24 of REVTeX's 353, 1 of twocol-tables' 21 and none of ieee-conference's 17, all by 0.05–0.25 pt per character.

The 7.6 results are kept in [corpus/fidelity/7.6-word.json](../corpus/fidelity/7.6-word.json).

### Where Phase 7 stands

Against the Phase 7.1 baseline (Word, before any Phase 7 change): mean visual difference 83% → 59.3%, elements in place 0% → 14.2%, elements on the PDF's page 70.4% (7.5) → 81.3%, native text about 84% → 84.9%, and no page is an image. What still separates the Word pages from the PDF's is no longer page or typography but content Phase 7 does not cover: display and inline mathematics as TeX source (Phase 8), float placement and column locking (Phase 9), tables the model reads wrongly (D01–D03) and the publisher blocks still missing (A03).

### What remains open

- F06: lines of paragraphs with mathematics or placeholders, partly matched paragraphs, table cells and the title block are not locked.
- F07: column and page breaks of two-column layouts (needs floats in place, Phase 9).
- F05: page-number restarts and unnumbered pages other than the first.
- D05 (new): run-in headings are paragraphs of their own.
- Hyphenated words that the map matched across a TeX logo or another unmatched word are broken before the word, not inside it (ieee-journal keywords).

### Tests

- `tests/test_lock.py` (7, new, real LaTeX): lines and hyphens follow the PDF and `--reflow` removes them; page breaks inside a paragraph in one column and lines only in two columns; paragraphs with mathematics and partly matched paragraphs are not locked; condensing of lines too wide (with a stand-in width function); the report's title and abstract pages; pages before the title come first.
- `tests/test_typeset.py` (+1): an indented block with flush lines is justified, a ragged one centred.
- `tests/test_fidelity.py` (+1): *same line text* and baseline columns that the baseline does not have.

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 641 passed, 8 skipped |
| Windows 11 laptop (Python 3.14, TeX Live 2026, Word 16.0) | 648 passed, 1 skipped (symlinks), 32 min |
| GitHub Actions run 46966049487, commit `23cc939` (Ubuntu and Windows, Python 3.10 and 3.12) | 4/4 jobs green |

## Phase 7 closed

Kiran, 2 December 2026: Phase 7 is complete enough to move forward. Not forcing column breaks in two-column papers was right: doubling REVTeX's pages would have been a false improvement in line locking at the cost of document fidelity. The REVTeX and ACM regressions of 7.6 show excess height that locking exposes (mathematics as TeX source, run-in headings, float positions), not wrong line breaks. Scope boundaries kept:

- Phase 8: native Word equations. Its main test is whether native equations reduce paragraph-height mismatches and improve line and page fidelity (same lines, same line text, same page, the paragraphs F06 leaves unlocked), not only whether equations become editable. Baseline: [corpus/fidelity/7.6-word.json](../corpus/fidelity/7.6-word.json).
- Phase 9: float placement and complex structures (D01–D05, A06).
- Later: two-column column and page locking (F07), once floats are positioned as in the PDF.
