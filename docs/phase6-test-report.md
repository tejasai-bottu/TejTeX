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
- A setup that cannot write SyncTeX data (a custom engine command) is rebuilt with `-g` on every `tejtex build`, because TejTeX cannot tell it from a build that simply lacks the file.
- The fallback build without the probe has no SyncTeX data.
- Not yet mapped and not claimed: which IR element each place belongs to. That is 6.3.3.

## Benchmark corpus

Started on 30 November 2026: [corpus/README.md](../corpus/README.md). Seven papers written for TejTeX are in the repository; five publisher-class samples (IEEEtran conference and journal, elsarticle, REVTeX, acmart) are read from the TeX distribution. `scripts/corpus_check.py --write` produced [corpus/STATUS.md](../corpus/STATUS.md) on the Windows laptop, where all twelve build.

What the first run showed:

- All twelve papers build with `tejtex build`; every PDF is pixel-identical to the plain `latexmk` PDF; no source file changes; the layout is measured; SyncTeX data is complete.
- The REVTeX sample crashed the DOCX step (the abstract bug above). Fixed.
- The REVTeX sample is reported with one column although it is set in two: the class builds the columns itself and LaTeX's two-column switch stays off. Its text lines are therefore not split into columns yet. This must be solved in 6.3.3. (acmart also reports one column at `\begin{document}`, but its pages are reported with two, which is what the line reader uses.)
- Placeholders still in the Word output: 27 in the ACM sample, 23 in the REVTeX sample, 0 to 4 in the others. These are the constructs later phases have to convert.
- On Linux five of the seven repository papers build (the other two need packages that are not installed there); the samples need the publisher classes.
