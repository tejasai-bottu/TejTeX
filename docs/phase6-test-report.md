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
