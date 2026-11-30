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
