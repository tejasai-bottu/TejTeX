# Phase 6 test report — Dual build and measurement

Goal and requirements: [ADR 0004](decisions/0004-fidelity-goal.md). Each subphase is validated on real output before the next one starts.

## 6.1 Unified build (`tejtex build`)

Date: 30 November 2026.

### What was built

- `src/tejtex/build.py`: runs `latexmk` in the folder of the main file, finds the PDF, then calls the unchanged `compile_file` for the DOCX.
- Engine choice, without touching the source: `--engine`, then `% !TEX program =` / `% !TEX TS-program =` in the first 20 lines, then any `latexmkrc` (project folder, home folder, `$XDG_CONFIG_HOME/latexmk`), else `-pdf`. Only `-interaction=nonstopmode` and `-file-line-error` are added; they change messages, not output.
- Output paths are checked before LaTeX runs. Errors: latexmk missing → 4, LaTeX error → 5 with the first distinct `file:line:` / `!` lines from the log, no PDF → 5, timeout → 6 (the whole process tree is stopped: process group on Linux, `taskkill /T` on Windows). On a LaTeX failure no DOCX is written; if the DOCX step fails, the PDF from the build stays.
- `tejtex compile` and all its options are unchanged (`compiler.paths` was split out of `compile_file` with the same checks).

### Tests

31 new tests in `tests/test_build.py` (fake latexmk for every branch, plus two real LaTeX builds: a paper with `\cite`, BibTeX and `\ref`, and a LaTeX error). The real tests need latexmk, pdflatex and bibtex; with `TEJTEX_NO_SKIP=1` they fail instead of skipping, so CI now installs TinyTeX.

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 267 passed (236 existing + 31 new) |
| Windows 11 laptop (Python 3.14, TeX Live 2026) | 264 passed, 3 skipped: symlinks (as before) and 2 console-script tests blocked by Smart App Control (`python -m tejtex` is used instead) |
| GitHub Actions run 46481120283, commit `fdd31d4` (Ubuntu and Windows, Python 3.10 and 3.12, TinyTeX, `TEJTEX_NO_SKIP=1`) | 4/4 jobs green, no skips |

### Output validation

`scripts/build_check.py` copies a project twice, builds one copy with plain `latexmk` and the other with `tejtex build`, and compares the two PDFs: page count and page size (`pdfinfo`), text (`pdftotext -layout`), and fonts (`pdffonts`). It also hashes every `.tex`, `.bib`, `.cls` and `.sty` file before and after.

| Document | Engine chosen by | Pages | Linux | Windows |
|---|---|---|---|---|
| `review/paper.tex` — two-column article, booktabs, TikZ, BibTeX, footnote, `geometry`, `fancyhdr` | default (`-pdf`) | 1, letter | all OK | all OK |
| `tests/data/fields/main.tex` — report, chapters, theorems, BibTeX | default | 5, letter | all OK | all OK |
| XeLaTeX + fontspec, Unicode text | `% !TEX program = xelatex` | 1, A4 | all OK (Latin Modern Identity-H fonts, so XeLaTeX ran) | — |
| LuaLaTeX `\directlua` | `latexmkrc` with `$pdf_mode = 4` | 1, A4 | all OK (LuaTeX font names) | — |
| Deedy résumé — custom class, fontspec, system fonts | `--engine xelatex` | 2, letter | plain latexmk fails too (no Times New Roman on Linux); tejtex reports the class's fontspec error with exit code 5 | all OK |

In every passing case the two PDFs have the same pages, page size, text and fonts, and the source files are unchanged. The first page of `paper.pdf` from `tejtex build` was rendered and checked by eye against the earlier plain build: identical.

The DOCX from `tejtex build` is byte-for-byte identical to the DOCX from `tejtex compile` for the same source (checked with `cmp`), so 6.1 does not change the Word output.

### Known limits

- The PDF is found next to the main file, or else as the newest `<name>.pdf` below its folder (latexmk `out_dir`). A `jobname` set in a latexmkrc is not followed.
- A user's home `latexmkrc` disables the default `-pdf`; its own `pdf_mode` then decides. If it produces no PDF, TejTeX stops with exit code 5 and says so.
- LaTeX wraps log lines at 79 characters, so long error messages are cut in the summary; the full log is next to the source and shown with `-v`.

## 6.2 Build probe and layout model

Date: 30 November 2026.

### What was built

- `src/tejtex/tex/tejtex-probe.tex`: loaded by latexmk's `-usepretex` in the `class/before` hook (so `\jobname` stays the user's). It writes page geometry, columns, body font and one record per shipped page to the `.log`, from the `begindocument/end` and `shipout/before` hooks. It only writes to the log.
- `src/tejtex/layout.py`: reads the records (also when TeX wraps log lines at 79 characters), reads every page size from the PDF with pdfminer.six, and builds the layout model in points of 1/72 inch. Fields: [layout.md](layout.md).
- `tejtex build --layout FILE` writes the model as JSON. `build()` returns it for the later phases. The DOCX does not use it yet.
- Safety: a LaTeX failure before `\begin{document}` is tried once more without the probe, so the probe can never be the reason a build fails (the layout is then reported as not measured). A build that latexmk considers up to date but whose log has no probe records (the user built with plain latexmk before) is run once more with `-g`.

### Tests

51 new tests: `tests/test_layout.py` (42: record parsing with every wrap position, units, page sizes and rotation from hand-made PDFs, the model, and 7 real LaTeX builds with known geometry) and `tests/test_build.py` (9 more: probe on `TEXINPUTS`, `--layout`, stale log, old kernel, probe failure, preamble failure).

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022, LaTeX 2021-11) | 318 passed (236 from Phases 1–5, 31 from 6.1, 51 new) |
| Windows 11 laptop (Python 3.14, TeX Live 2026) | 315 passed, 3 skipped (symlinks; 2 console-script tests blocked by Smart App Control) |
| GitHub Actions run 46487466983, commit `77cb630` (Ubuntu and Windows, Python 3.10 and 3.12, TinyTeX, `TEJTEX_NO_SKIP=1`; the wheel step also builds with the probe from a clean install) | 4/4 jobs green, no skips |

### Output validation

**1. The probe does not change the PDF.** `scripts/build_check.py` now also renders both PDFs (plain `latexmk` and `tejtex build`) with `pdftoppm` at 100 dpi and compares every page byte for byte.

| Document | Linux | Windows |
|---|---|---|
| `review/paper.tex` (two columns, TikZ, BibTeX, fancyhdr) | same pages, text, fonts and pixels; sources unchanged | same |
| `tests/data/fields/main.tex` (5-page report) | same | same |
| XeLaTeX + fontspec (`% !TEX program`) | same | — |
| LuaLaTeX (`latexmkrc`) | same | — |
| Deedy résumé, custom class, XeLaTeX (`--engine`) | plain build fails too (font missing) | same |

The project folder after `tejtex build` holds the same files as after plain `latexmk`, plus the `.docx`. The DOCX is byte-for-byte the same as from `tejtex compile`. After a `tejtex build`, plain `latexmk` reports "up-to-date"; after an edit and a plain `latexmk` run (log without records), the next `tejtex build` measures the same layout again.

**2. The layout model matches the PDF.** `scripts/layout_check.py` builds eight documents and compares the model with the positions of the characters in the PDF (read with pdfminer: glyph origins and advance widths). Tolerance 0.3 pt; baselines are grouped to 0.1 pt, which explains the ±0.05 differences.

| Case | Engine | Checks (layout vs PDF) |
|---|---|---|
| A4, 11pt, `margin=1in` | pdfTeX | left edge 72.00 / 72.00, right edge 523.28 / 523.28, first baseline, line pitch 13.55 / 13.50, paragraph indent, page-number baseline: all OK |
| letter, four different margins | pdfTeX | all OK (left 56.69, right edge 526.96) |
| two columns, `columnsep=20pt` | pdfTeX | all OK, plus column 1 right edge 287.68 / 287.68 and column 2 left edge 307.60 / 307.60 |
| 12pt article, no geometry | pdfTeX | all OK; the PDF page is A4 while `\paperwidth` is letter, and the model follows the PDF |
| `\linespread{1.5}` | pdfTeX | all OK (line pitch 17.93 / 17.90) |
| report, two-sided, `inner=3cm, outer=2cm` | pdfTeX | all OK (page 2 uses the even-page margins) |
| A4, `margin=1in` | XeTeX | all OK |
| A4, `margin=1in` | LuaTeX | all OK |

50 of 50 checks pass on Linux and on Windows. In each case 99.9–100% of the characters lie inside the measured text block; the rest are the page numbers in the footer.

Real documents (text block only, since they have floats and headings): `review/paper.tex` 550 of 551 characters inside the block (the other one is the page number); `tests/data/fields/main.tex` 684 of 688; Deedy résumé (Windows, XeLaTeX, custom class) 3408 of 3408.

### Known limits

- LaTeX kernels older than 2020-10 have no hooks; the build works and the layout is reported as not measured. Not tested on a real old installation (the fake-latexmk test covers the code path).
- MiKTeX is not tested (both machines and CI use TeX Live / TinyTeX).
- A latexmkrc with its own `$pre_tex_code`, or with a custom `$pdflatex` that drops `%P`, cannot be combined with the probe; in the second case the layout is not measured.
- The first `tejtex build` after a plain `latexmk` build runs LaTeX completely once more (`-g`).
- Values are those at `\begin{document}`. Mid-document layout changes and the fonts of headings, captions and footnotes come from the PDF in stage 6.3.

## 6.3 Element positions

Stage 6.3 is done in three steps: 6.3.1 the text of the PDF as positioned lines, 6.3.2 SyncTeX boxes for source lines, 6.3.3 the map from every IR element to its page, box and lines.

### 6.3.1 PDF text lines

Date: 30 November 2026.

**What was built.** `src/tejtex/pdftext.py` reads every glyph of the PDF with pdfminer.six (position of its origin, advance width, font, real font size) and builds lines:

- glyphs with the same baseline form a row; a row in a smaller font within half a font size of its neighbour (superscripts, subscripts, footnote marks) joins that line;
- on a page that LaTeX set in two columns, rows are split at the gutter measured in 6.2; a row with a glyph inside the gutter is a full-width line (title, wide caption);
- each line gets a region (`head`, `body`, `foot`, `margin`) from the measured text block, a column (0 full width, 1 left, 2 right), its baseline as a distance from the page top, its main font and size, its text (spaces come from gaps wider than 0.12 of the font size, ligatures are split, glyphs without a Unicode value become U+FFFD) and its spans (runs in one font and size);
- lines are returned in reading order: header, then the body from top to bottom with full-width lines dividing the page into bands and, inside a band, the left column before the right one, then the footer.

Nothing uses the lines yet; `tejtex build` and its outputs are unchanged.

**Tests.** 22 new tests in `tests/test_pdftext.py`: 21 on hand-made PDFs (gaps and kerns, line order, scripts, fonts and spans, sizes from the text and page matrices, rotated text, ligatures, unknown glyphs, regions, columns, bands, a one-column page in a two-column document, even-page margins, no layout) and one real two-column LaTeX paper whose text must come back in source order across columns and pages.

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 340 passed |
| Windows 11 laptop (Python 3.14, TeX Live 2026) | 339 passed, 1 skipped (symlinks) |
| GitHub Actions run 46490683300, commit `607aba8` (Ubuntu and Windows, Python 3.10 and 3.12) | 4/4 jobs green |

**Output validation.** `scripts/text_check.py` builds a copy of a document and compares the lines with `pdftotext -raw`, an independent reader that returns the text in the order TeX wrote it. With `--overlay` it draws every line on the rendered page with its number in reading order (blue left column, green right column, red full width, purple header and footer).

| Document | Lines | Characters also in pdftotext | Same order | Notes |
|---|---|---|---|---|
| Two-column article, 3 pages: title, abstract, sections, wide figure with caption, footnote, equation, running header (lipsum text) | 212 | 8812 of 8812 | 100.0% | Linux; overlay checked by eye: title lines full width, left column before right, the wide caption splits the page, header and page number in their regions |
| `review/paper.tex` | 30 | 551 of 551 | 98.7% | Linux and Windows; 2 glyphs without Unicode (the big brackets of the equation); order differs only inside the display equation |
| `tests/data/fields/main.tex` | 37 | 693 of 695 | 99.5% | Linux and Windows |
| XeLaTeX and LuaLaTeX documents | 3 each | all | 100.0% | Linux; fonts read as `LMRoman10-Regular`, `LMRoman12-Bold` |
| Deedy résumé (XeLaTeX, custom class) | 66 | 3408 of 3408 | 100.0% | Windows; overlay checked by eye: every line found, Times New Roman fonts and sizes read |

The overlays are in `review/6.3.1/` next to the repository (not committed).

**Known limits, to be handled in 6.3.2 and 6.3.3.**

- A display equation is several lines: fraction parts, limits and big delimiters have their own baselines. The equation's box will come from SyncTeX.
- Columns are only split where LaTeX's own two-column mode is on. Side-by-side minipages and `multicol` give one line across both; SyncTeX boxes will separate them.
- A wide gap inside a line (a right-aligned date, table cells) becomes one space in the text; the positions are still in the spans when the font changes, not otherwise.
- Rotated text is left out of the lines.

### 6.3.2 SyncTeX

Date: 30 November 2026.

**What was built.**

- `tejtex build` adds `-synctex=1` to the probed LaTeX run. The fallback run without the probe does not have it. If the build is up to date but has no SyncTeX file, LaTeX is run once more (`-g`), as for missing probe records.
- `src/tejtex/synctex.py` reads `main.synctex.gz` (or `.synctex`) next to the PDF: the input files, and for every page the boxes, positions, kerns, glue, rules and math marks with their source file and line. Coordinates are converted to points from the top-left of the page (XeLaTeX's one-inch offsets included). The interface (`spots`, `boxes`, `maths`) and what a source line means are described in [layout.md](layout.md).
- Two corrections for what the engines write: the first word of every line of a paragraph is tagged by pdfTeX with the paragraph's last source line, so it takes the line of the text that follows it; LuaTeX gives a vertical box's position at its top instead of its bottom, so a vertical box's frame is taken from the boxes inside it.
- Graceful handling: no file, a file older than the PDF, a file that is not gzip, a gzip cut off in the middle, a page cut off in the middle, garbage records. None of these raises; pages that were read completely are kept; `ok`, `complete` and `why` say what happened. Nothing in the build depends on the result yet.
- Found while validating: in a display equation a superscript could be attached to the numerator above it instead of the line it belongs to. `pdftext` now attaches a script to the line it touches horizontally.
- Found by the corpus: a list, footnote, image or link inside `abstract` stopped the DOCX step with an internal error (Phase 3 bug). Fixed in `ir/build.py`, with a test that fails on the old code.

**Tests.** 102 new tests.

- `tests/test_synctex.py` (85): 17 on hand-made SyncTeX data (records, nesting, units, XDV offsets, magnification, plain and gzip files, relative input paths, forms and unknown records, missing, stale, cut-off and damaged files) and 68 on a real document built with **pdfLaTeX, XeLaTeX and LuaLaTeX** (`tests/data/sync/main.tex`: two columns, section, paragraph over several lines, inline math, footnote, numbered equation with a fraction, `align`, float with image and caption, booktabs table, TikZ picture, second column, second page). Every check compares SyncTeX with the positions of the glyphs read from the PDF.
- `tests/test_papers.py` (13): the corpus, see below.
- `tests/test_build.py` (+2), `tests/test_pdftext.py` (+1), `tests/test_integration.py` (+1).

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 435 passed, 7 skipped: corpus papers whose packages or class are not installed there (siunitx, algorithm, luaotfload, and the five publisher-class samples) |
| Windows 11 laptop (Python 3.14, TeX Live 2026) | 441 passed, 1 skipped (symlinks). All twelve corpus papers and all three engines run here |
| GitHub Actions run 46499251702, commit with 6.3.2 (Ubuntu and Windows, Python 3.10 and 3.12) | Ubuntu jobs failed: XeLaTeX could not find TeX Gyre Termes by name, because TinyTeX's fonts are not registered with fontconfig on Linux. Windows jobs green |
| GitHub Actions run 46500253424, commit `89d967f` (CI registers TinyTeX's fonts with fontconfig; failing tests are written to the run's annotations) | 4/4 jobs green |

**What the real-document tests establish, for all three engines.**

| Element | Checked against the PDF | Result |
|---|---|---|
| Section heading, paragraph text, text after inline math, caption text, last line, text in the second column, text on the second page | The source line's place has the baseline of the PDF line that contains the marker word, on the same page, and overlaps it horizontally | pass |
| Text is not mapped to other lines | The place of one marker is not reported for four other source lines | pass |
| Columns and pages | Column-two text lies right of the measured gutter; page-two text is on page 2; paragraph text stays inside column one | pass |
| Footnote | Its source line has two places: at the mark and, more than 100 pt lower, at the footnote text | pass |
| Numbered equation | The largest box of the `\end{equation}` line contains the main line, the superscript, both fraction parts and the number; its baseline is the main line's | pass |
| `align` | Two full-width row boxes whose baselines are the two rows in the PDF | pass |
| Image | A line box 2 cm high (the image's height) on the `\includegraphics` line; the float box of `\end{figure}` contains it and the caption and is one column wide | pass |
| Table | Rows have different baselines and the same left and right edge; the first cell's box ends before the second cell's text; the second cell has its own place | pass |
| TikZ | The picture's box has the picture's height (1 cm plus line width) and contains the node text | pass |
| Inline math | Exactly one math range on the line, inside the line; its source line is right under pdfLaTeX and XeLaTeX | pass (LuaLaTeX: position only) |

**Validation on real documents.** `scripts/sync_check.py` builds a copy of a document and reports (a) how many of the PDF's text lines sit on a line box that SyncTeX knows and (b) for every word that occurs exactly once in the source and exactly once in the PDF, whether the PDF line with that word is at the place SyncTeX gives for the word's source line. With `--overlay` it draws the places with their source line numbers.

| Document | Engine | Text lines on a SyncTeX box | Unique words at their source line | Machine |
|---|---|---|---|---|
| `tests/data/sync/main.tex` | pdfLaTeX | 22 of 22 | 24 of 24 | Linux, Windows |
| same | XeLaTeX | 21 of 22 | 23 of 24 (the TikZ node) | Linux, Windows |
| same | LuaLaTeX | 22 of 22 | 24 of 24 | Linux, Windows |
| `review/paper.tex` | pdfLaTeX | 29 of 29 | 12 of 15, 1 on a neighbouring line, 2 not found (`\title` and `\author` text) | Linux, Windows |
| `tests/data/fields/main.tex` | pdfLaTeX | 33 of 33 | 4 of 4 | Linux |
| Deedy résumé, custom class | XeLaTeX | 66 of 66 | 153 of 154 | Windows |

The overlay of the test document was checked by eye (`review/6.3.2/`): the three source lines of the first paragraph are separate pieces of the visual lines, each table cell, each equation row, the TikZ picture and the footnote have their own boxes.

`scripts/build_check.py` was run again with SyncTeX on: the PDFs of `review/paper.tex`, `tests/data/fields/main.tex`, the test document (all three engines) and the Deedy résumé render to the same pixels as with plain `latexmk`, and the sources are unchanged. The only new file in the project folder is `main.synctex.gz`.

**Known limits.**

- The horizontal range of running text is accurate to about one word, not to the character. Exact extents come from the glyphs (6.3.3).
- Text typed in the preamble or in a macro and typeset elsewhere (`\title`, `\author`, `\newcommand` bodies) is tagged with the line where it is typeset.
- Positions inside a TikZ picture are not reliable (XeLaTeX reports node text at the picture's origin). Only the picture's box is used.
- LuaLaTeX gives no usable source line for mathematics.
- An image has no record of its own.
- A setup that cannot write SyncTeX data (a custom engine command) is rebuilt with `-g` on every `tejtex build`, because TejTeX cannot tell it from a build that simply lacks the file. (Solved in 6.3.3.)
- The fallback build without the probe has no SyncTeX data.
- Not yet mapped and not claimed: which IR element each place belongs to. That is 6.3.3.

### 6.3.3 Element map

Date: 30 November 2026.

**What was built.** `src/tejtex/pdfmap.py` locates every element of the document model in the PDF ([elements.md](elements.md)): title block, headings, paragraphs, list items, theorems, inline mathematics, display equations and each equation number, citations, references, footnote marks and footnote texts, tables with each cell and the caption, figures with each image and the caption, TikZ pictures, unsupported constructs, code, bibliography entries. For each element it records page, boxes (one per page and column), reading order, source lines, status (`mapped`, `partial`, `missing`, `empty`), confidence (`high`, `medium`, `low`) and whether the PDF text matches the document model. `tejtex build --map map.json|map.md` writes it; the Markdown file is the element-level report.

It combines the three sources: words of the document model are matched with the PDF's glyphs; elements without text take the glyphs between their matched neighbours; SyncTeX gives the source lines, confirms text matches and gives the boxes of display equations, TikZ pictures and `\includegraphics` line boxes; the PDF's image objects and vector graphics give image frames and table rules.

Changes made on the way, each with tests:

- `layout`/`pdftext`: the probe records `\columnwidth` and `\columnsep` at every shipout; a page is two-column when LaTeX says so or when these values describe two columns. REVTeX's pages are now read in two columns (its class leaves LaTeX's two-column switch off).
- `pdftext`: superscripts, subscripts and accents join their line before a page is split into columns (a `\thanks` mark past the gutter used to land in the right column); a row in a different column on the same baseline keeps its own font size.
- Words are cut at baseline changes, not size changes, so small caps (IEEE, ACM) stay one word; letter-spaced text (ACM headings) is matched letter by letter next to matched neighbours.
- **The repeated rebuild (investigated).** The `.log` does not say whether SyncTeX was written (TeX prints "SyncTeX written on …" to the terminal after the log is closed), the `.fls` recorder file does not list the SyncTeX file, and latexmk 4.76 passes `-synctex=1` even to a custom `$pdflatex` without `%O`. The reliable signal is TeX itself: the probe now writes `\the\synctex` to the log. A build is run again only when SyncTeX was on and its file is missing or older than the PDF; when SyncTeX is off (`\synctex=0`, an engine command that drops the option), TejTeX does not rebuild and reports that there is no SyncTeX data.
- **Bug found by the corpus (Phase 3):** a `\thanks` note in `\author` or `\title` was written into the Word file as "[None]". Title-block notes are now numbered with LaTeX's symbols (*, †, ‡, …) without shifting the body's footnote numbers.
- **Bug found by the corpus:** IEEE author blocks (`\IEEEauthorblockN`, `\IEEEauthorblockA`) were dropped from the Word file, because Pandoc ignores unknown commands. They are now defined for Pandoc with `\providecommand` just before `\begin{document}` (in the text given to Pandoc, not in the user's file), so names and affiliations are kept and a document's own definitions win. This exposed a crash: Word's document properties hold at most 255 characters, and a longer author list stopped the DOCX step. The properties now hold only the names, cut at 255.
- **Columns (ACM, REVTeX).** acmart lets punctuation hang into the gutter (`microtype` protrusion); such a line counted as crossing the gutter, which interleaved the two columns' lines on the page. A line now crosses only if it reaches the middle half of the gutter. REVTeX's balanced last page is reported by LaTeX with one column; a page reported with one column in a two-column document is read in two when no line crosses the gutter and the right-hand lines start at the second column.
- **Boxes never cover another element's text.** Line boxes of an element are joined only if the joined box covers no glyph of an element outside its own subtree. A paragraph after a run-in heading (REVTeX's `\paragraph`) gets one box for the rest of its first line and one for its other lines.
- **Authors side by side.** In IEEE's title block the three names share one line, above the three affiliations; the middle name was left unattributed. A part of an element that was not matched is now also searched for near the element's other parts.
- **Stray matches.** Two-word matches far from the rest of their element (a bibliography entry's "and M." found in another entry) are dropped, and a last-resort search for an unmatched part must find at least three of its words (ACM: "Addison-Wesley, 1986" of one entry had taken "Addison-Wesley" of the next). The words stay unattributed rather than misattributed.
- **Source lines.** A SyncTeX line that does not contain the element's words is not reported. For `\title` and `\author` (typeset at `\maketitle`) the source files are searched for the line, or the few adjacent lines, that contain them ("typed at main.tex:5, typeset at main.tex:9"); table cells of `tabularx`, which SyncTeX places at `\end{tabularx}`, get the row they are typed on when exactly one line of the table holds their text; a heading the class generates ("References") gets no source line and medium confidence.

**Tests.** 137 new tests.

- `tests/test_pdfmap.py` (124). A marker document (`tests/data/map/main.tex`: two columns, title with `\thanks`, abstract, heading, a paragraph over several lines, inline mathematics, citation, reference, footnote, numbered equation with a fraction, `align` with two numbers, booktabs table, figure with image, figure with TikZ, list, theorem, verbatim, a paragraph that continues in the second column, `thebibliography`) built with **pdfLaTeX, XeLaTeX and LuaLaTeX**. For every one of 26 marker words the glyphs are located independently in the PDF and must lie inside exactly one element of the right kind, whose source lines (from SyncTeX) contain the marker's line. Further checks: all 24 element kinds found; every element mapped with high confidence except the TikZ picture (partial, "outer box only") and its figure, and the "References" heading that the class generates (mapped, medium, no source line); each equation number's box contains "(1)", "(2)", "(3)" and its equation's box; equation 1 contains its fraction and not the `align` rows; the image box equals the PDF image frame; the TikZ box is the picture (1 cm + line width) and contains its drawn rectangle; the table box contains caption, cells and at least three rules; the four cells do not overlap; the long paragraph has two boxes, one each side of the measured gutter; the footnote mark sits after its word and the footnote text over 100 pt lower; reading order heading < paragraphs < equations (1) < (2) < (3) < the long paragraph. Also: without SyncTeX (confidence never high, text elements still mapped), damaged SyncTeX (no error, more than 80% mapped), a failing mapper (warning, build succeeds, no map file), an unwritable map path (exit 3), `\synctex=0` (second build does not run LaTeX: log unchanged), a deleted SyncTeX file (rebuilt once, then not again), letter-spaced small-caps headings (mapped), five display equations of different kinds in a row across a page break (all mapped with their five numbers), a run-in heading and its paragraph (no overlapping boxes), stray two-word matches dropped; title and author report the line where they are typed (an author over three lines reports the range); `tabularx` cells report their row's line; three IEEE authors set side by side are each mapped whole (needs IEEEtran, so it runs on Windows only; it fails on the code before the fix).
- `tests/test_papers.py` (13, now with the map): for every corpus paper that can be built: valid statuses, boxes exactly for mapped and partial elements, TikZ never `mapped`, at least 75% of the body text attributed, no overlapping boxes between unrelated mapped text elements; for the papers in the repository at least 90% of the elements mapped (TikZ pictures and their figures excluded).
- `tests/test_pdftext.py` (+7: accents, scripts and marks past the gutter, punctuation hanging into the gutter, a last page reported with one column, a one-column page that stays one column), `tests/test_build.py` (+2), `tests/test_integration.py` (+3: the `\thanks` bug, IEEE author blocks, a document's own author-block macros; the first two fail on the old code), `tests/test_backend.py` (+1, the 255-character properties; fails on the old code).

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 571 passed, 8 skipped (corpus papers and the IEEE author test, whose packages or classes are not installed there) |
| Windows 11 laptop (Python 3.14, TeX Live 2026) | 578 passed, 1 skipped (symlinks), 23 min. All twelve corpus papers, all three engines and the IEEE author test run here |
| GitHub Actions run 46680591428, commit `0e95221` (Ubuntu and Windows, Python 3.10 and 3.12, TinyTeX, `TEJTEX_NO_SKIP=1`) | 4/4 jobs green. TinyTeX has no publisher samples, so the five distribution papers and the IEEE author test are skipped there by design; the seven own papers run |

**Validation on the corpus.** `scripts/corpus_check.py --write` (Windows, all twelve papers) and `scripts/map_check.py --overlay` (every element drawn on the rendered pages, checked by eye for the marker document, `math-article`, `twocol-tables`, `tikz-figures`, pages 1 and 4 of the REVTeX sample, and after the last changes the IEEE conference page, page 3 of the ACM sample and the balanced last page of the REVTeX sample; the reports and overlays of all twelve papers are in `review/6.3.3/` next to the repository, not committed). Figures from [corpus/STATUS.md](../corpus/STATUS.md):

| Paper | Class, engine | Elements | Mapped | Partial | Missing | High confidence | Text differs | Body text attributed |
|---|---|---|---|---|---|---|---|---|
| math-article | article, pdfLaTeX | 56 | 100.0% | 0 | 0 | 100.0% | 0 | 100.0% |
| twocol-tables | article, pdfLaTeX | 105 | 92.4% | 4 | 4 | 89.5% | 1 | 96.5% |
| tikz-figures | article, pdfLaTeX | 25 | 68.0% | 8 | 0 | 100.0% | 2 | 100.0% |
| report-structure | report, pdfLaTeX | 79 | 98.7% | 1 | 0 | 97.5% | 2 | 99.6% |
| custom-packages | article, pdfLaTeX | 48 | 89.6% | 3 | 2 | 79.2% | 8 | 96.1% |
| xelatex-unicode | article, XeLaTeX | 14 | 100.0% | 0 | 0 | 100.0% | 0 | 100.0% |
| lualatex-twocol | article, LuaLaTeX | 51 | 100.0% | 0 | 0 | 100.0% | 0 | 100.0% |
| ieee-conference | IEEEtran, pdfLaTeX | 21 | 100.0% | 0 | 0 | 95.2% | 4 | 100.0% |
| ieee-journal | IEEEtran, pdfLaTeX | 39 | 82.1% | 4 | 3 | 74.4% | 6 | 96.9% |
| elsevier-article | elsarticle, pdfLaTeX | 43 | 83.7% | 6 | 1 | 81.4% | 1 | 93.3% |
| aps-revtex | revtex4-2, pdfLaTeX | 397 | 82.1% | 30 | 41 | 72.5% | 72 | 91.2% |
| acm-sigconf | acmart, pdfLaTeX | 312 | 82.7% | 24 | 30 | 74.7% | 45 | 89.2% |

Reading the table:

- **All twelve:** build with `tejtex build --map`; every PDF is pixel-identical to the plain `latexmk` PDF; no source file changes; SyncTeX complete; 89–100% of the body text belongs to an element.
- **Own papers:** 89.6–100% mapped. The partial ones are the TikZ pictures and the figures that contain them (outer box only, by design), and in `twocol-tables` a `table*` with `tabularx` that Pandoc does not parse (the document model itself is wrong; the map reports what it finds of it as partial). `custom-packages`: `algorithm`, `listings` and `siunitx` content is partly missing from the document model.
- **Publisher samples:** IEEE conference 100% (its author blocks were missing from the DOCX before this stage; now converted and mapped), IEEE journal 82%, Elsevier 84%, REVTeX 82%, ACM 83%. What is not mapped is mostly content that is not in the document model at all (REVTeX affiliations and `\email`, ACM affiliations, CCS concepts and `\Description`, Elsevier graphical abstract and highlights: listed as "PDF text not attributed"), unsupported constructs that print nothing at their place (`\markboth`, `\IEEEPARstart`), and cells of tables Pandoc reads wrongly.
- **High confidence** is lower than mapped where the source line is not known for certain: a heading the class generates ("References", "Bibliography"), bibliography entries that BibTeX writes into the `.bbl` file, a table-cell value that occurs on two rows, a `\multirow` cell. These are mapped with medium confidence and no source line rather than a wrong one.
- **Text differs** counts conversion differences, not position errors: REVTeX/IEEE section numbers (I., II.), subfigure references (2b), author-year citations, bibliography entries formatted differently from BibTeX's style, equation numbers that differ (REVTeX `subequations`). Phase 7 has to resolve these.
- The `text` column of STATUS.md is measured with the `pdftotext` of TeX Live: the one that comes with Git for Windows cannot decode the XeLaTeX and LuaLaTeX fonts (it returns U+FFFD), which had shown those two papers at 95%.

**Known limits.** Listed in [elements.md](elements.md): TikZ pictures are mapped as outer boxes only; elements missing from the document model cannot be mapped; several inline elements with neither text nor punctuation between them share one place; equations in a row across a page break need SyncTeX; the map is only made when `--map` is given (Phase 7 will make it part of every build).

**Phase 6.3 validation criteria.** Met for what the document model contains: every element kind of the requirement (headings, paragraphs, equations, equation numbers, tables, cells, figures, captions, footnotes, citations, references) is located individually and checked against the rendered PDF on three engines; two-column layouts including REVTeX and ACM are read in the right order; elements in several places (paragraphs across columns and pages, footnotes, tables with rules, equations with numbers) have one box per place; every element has page, boxes, reading order, kind and source lines; uncertain positions are `partial` or `missing`, never `mapped`; TikZ has its outer box only; missing or damaged SyncTeX never breaks a build. Not met, and not claimed: elements that the document model does not contain.

## Benchmark corpus

Started on 30 November 2026: [corpus/README.md](../corpus/README.md). Seven papers written for TejTeX are in the repository; five publisher-class samples (IEEEtran conference and journal, elsarticle, REVTeX, acmart) are read from the TeX distribution. `scripts/corpus_check.py --write` produced [corpus/STATUS.md](../corpus/STATUS.md) on the Windows laptop, where all twelve build.

What the first run showed:

- All twelve papers build with `tejtex build`; every PDF is pixel-identical to the plain `latexmk` PDF; no source file changes; the layout is measured; SyncTeX data is complete.
- The REVTeX sample crashed the DOCX step (the abstract bug above). Fixed.
- The REVTeX sample is reported with one column although it is set in two: the class builds the columns itself and LaTeX's two-column switch stays off. Its text lines are therefore not split into columns yet. This must be solved in 6.3.3. (acmart also reports one column at `\begin{document}`, but its pages are reported with two, which is what the line reader uses.) Solved in 6.3.3: columns are measured on every page.
- Placeholders still in the Word output: 27 in the ACM sample, 23 in the REVTeX sample, 0 to 4 in the others. These are the constructs later phases have to convert.
- On Linux five of the seven repository papers build (the other two need packages that are not installed there); the samples need the publisher classes.
