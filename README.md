# TejTeX

TejTeX compiles LaTeX source into two outputs: the PDF your LaTeX build already produces, and a Word (DOCX) document that looks as close as possible to that PDF while keeping as much content as possible native and editable. Elements that cannot be reproduced natively are placed as high-quality images at their original positions; whole pages are never turned into images. Your LaTeX source and workflow stay unchanged. See [ADR 0004](docs/decisions/0004-fidelity-goal.md) and the [roadmap](docs/roadmap.md).

**Status: Phase 6.1 (unified PDF + DOCX build) and 6.2 (measured page layout) and 6.3 (element positions) are complete ([docs/phase6-test-report.md](docs/phase6-test-report.md)).** Phase 5 (Advanced document semantics): Numbers and references are Word fields that update when content is inserted or moved; see [docs/phase5-test-report.md](docs/phase5-test-report.md). Phase 4 (Core DOCX backend, Milestone 1): [docs/phase4-test-report.md](docs/phase4-test-report.md).

What a compiled document contains:

- **Headings.** Word's built-in heading styles, so the Navigation Pane works, numbered by Word's own outline numbering (`1`, `1.1`, `1.1.1`), so inserting or moving a heading renumbers the document.
- **Paragraphs and formatting.** Native paragraphs and character formatting (bold, italic with LaTeX's nested `\emph`, underline, strike-through, small caps, superscript, subscript, code).
- **Lists.** Native Word numbering: nesting, restarts, LaTeX's label formats and custom `\item[…]` labels. Enter continues a list, and Tab and Shift+Tab change the level.
- **Tables.** Editable Word tables with merged cells, repeating header rows, alignment, widths and captions.
- **Images.** Embedded images, each file stored once, sized as in the source.
- **Floats.** With `tejtex build`, figures and tables that LaTeX moved to the top of a page or column are placed there in Word (page-anchored frames and floating tables, still editable); wide figures span both columns.
- **Mathematics.** Native Word equations (Office Math) for inline and display mathematics, editable in Word's equation editor; display equations carry their numbers inside the equation.
- **Numbers.** Figure, table, equation, theorem and bibliography numbers are Word `SEQ` fields with the numbers LaTeX prints, restarted per chapter or section where LaTeX does.
- **References.** Bookmarks for every `\label`. `\ref`, `\eqref`, `\autoref` and `\cref` to numbered targets and the numbers in `\cite` are Word `REF` fields: Ctrl+click follows them, and Update Field (F9) renumbers them after edits. Other references and `\hyperref` are internal links, and `\href`/`\url` are external links (http, https, ftp and mailto only).
- **Bibliography.** `thebibliography`, or `.bib` files with `\bibliography` or biblatex's `\addbibresource`, in the order and format of the BibTeX style; every cited key is checked.
- **Unsupported content.** TikZ, vector images and unknown commands become visible placeholders, and each one is reported with its file, line and column.

Footnotes are native Word footnotes; a formula Pandoc cannot read stays TeX source, with a warning. [docs/limitations.md](docs/limitations.md) lists what is supported, partial and unsupported.

The [benchmark corpus](corpus/README.md) is the set of papers every stage is measured on; [corpus/STATUS.md](corpus/STATUS.md) has the current numbers.

How it works:

- **Frontend.** It resolves included files, runs Pandoc safely and classifies every LaTeX construct.
- **Document model.** It numbers and resolves everything ([docs/ir.md](docs/ir.md)).
- **Backend.** It writes a clean, validated, byte-for-byte reproducible DOCX package ([docs/backend.md](docs/backend.md)).

## Requirements

- Python 3.10 or newer
- A TeX distribution with latexmk for `tejtex build` (LaTeX 2020-10 or newer for the layout measurement)
- [Pandoc 3.9](https://github.com/jgm/pandoc/releases/tag/3.9), exactly. TejTeX checks the version before every run because Pandoc's AST format is versioned.

## Install

```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Usage

`tejtex build` gives both outputs in one step: it runs your usual LaTeX build with `latexmk` (the PDF, exactly as you build it today), then writes the Word document. `tejtex compile` writes only the Word document.

```
tejtex build main.tex                        # writes main.pdf and main.docx
tejtex build main.tex --engine xelatex       # when your editor, not the source, chooses the engine
tejtex build main.tex --layout layout.json   # also save the measured page layout
tejtex build main.tex --map map.md           # report where every element of the document is in the PDF
tejtex build main.tex --reflow               # let Word break lines and pages, for heavy editing
```

The build runs in the folder of the main file and never changes your source files. The engine comes from `--engine`, then a `% !TEX program = xelatex` (or `lualatex`, `pdflatex`) comment in the first 20 lines, then your `latexmkrc` (in the project folder, your home folder or `~/.config/latexmk`); without any of these it is pdflatex. A failed LaTeX build stops with exit code 5 and shows the first errors from the log; no `.docx` is written. If the `.docx` step fails, the PDF from your build stays. `--latexmk` sets the latexmk executable and `--latex-timeout` the time limit (default 600 s, exit code 6). It needs a TeX distribution with latexmk (TeX Live or MiKTeX).

During the build TejTeX measures the page layout of your PDF: page size, margins, columns, header and footer positions, the body font, its size and line spacing, and the printed number of every page ([docs/layout.md](docs/layout.md)). It does this with a small probe that latexmk loads before your document class; the probe only writes to the `.log` file and the PDF stays identical. The Word document is set on this layout: page, columns, fonts and sizes, title block, running heads and page numbers, and the PDF's line and page breaks (`--reflow` turns the breaks off; [docs/layout.md](docs/layout.md#line-and-page-locking)). With `--map`, TejTeX also locates every element of the document in the PDF (headings, paragraphs, equations and their numbers, tables and their cells, figures, captions, footnotes, citations, references, TikZ pictures) and says how certain each position is ([docs/elements.md](docs/elements.md)); `--map map.json` writes the same as data.

```
tejtex --version
tejtex compile main.tex                      # writes main.docx next to main.tex
tejtex compile main.tex -o out/paper.docx
tejtex compile main.tex --pandoc C:\tools\pandoc-3.9\pandoc.exe --timeout 120 -v
```

| Option | Meaning |
|---|---|
| `-o, --output` | Output `.docx` file (default: next to the input) |
| `--pandoc` | Pandoc executable (default: `pandoc` on PATH) |
| `--timeout` | Pandoc time limit in seconds (default: 60; must be positive) |
| `--max-memory` | Pandoc memory limit in MB (default: 2048; must be positive) |
| `--root` | Project root (default: folder of the input) |
| `-v, --verbose` | Show debug messages, including Pandoc's log |
| `-q, --quiet` | Show errors only |

On Windows with Smart App Control turned on, the `tejtex.exe` launcher that pip creates can be blocked ("An Application Control policy has blocked this file"). Use `python -m tejtex` instead; it takes the same options and returns the same exit codes.

## Project root and included files

The project root is the folder that contains the main `.tex` file, or the folder given with `--root`. TejTeX resolves `\input`, `\include` and `\includegraphics` itself, and every path is relative to the project root — also inside included files, at any depth. A path that leaves the root (with `..`, an absolute path, a drive letter, a URL or a symbolic link), a missing file and a circular include are reported and replaced by a visible placeholder. Pandoc runs with `--sandbox`, so it cannot read files or fetch URLs on its own.

For example, with `main.tex` in `paper/`, a file `paper/chapters/a.tex` that wants `paper/chapters/b.tex` writes `\input{chapters/b}`, not `\input{b}`.

Limits: 16 levels of nested includes, 256 files and 20 million characters of source. Going over a limit stops compilation with exit code 6.

## Diagnostics

Every construct Pandoc skips is reported with its file, line and column and one of four support categories:

| Category | Meaning | Example |
|---|---|---|
| supported | converted | `\section`, lists, `tabular`, `\includegraphics`, `\ref`, `\href`, `\cite` |
| partial | converted with some information lost | enumitem `resume` or a label TejTeX cannot map, unknown environments, `thebibliography` |
| unsupported | not converted; layout commands are ignored, content is replaced by a visible placeholder | `\vspace`, `\centering`, unknown commands, `geometry` |
| render | needs rendering as an image (later phase); a visible placeholder for now | TikZ, PDF/EPS/SVG images |

The choice of Pandoc reader mode behind this is recorded in [docs/decisions/0001-pandoc-reader-mode.md](docs/decisions/0001-pandoc-reader-mode.md), the path rule in [docs/decisions/0002-project-root.md](docs/decisions/0002-project-root.md), and the bibliography representation in [docs/decisions/0003-word-citations.md](docs/decisions/0003-word-citations.md).

The document model adds warnings for undefined labels (`\ref{x}` shows `??`), labels defined twice, citation keys missing from the bibliography, unreadable `.bib` files and citations without any bibliography, each with its file, line and column.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Internal error (a bug in TejTeX) |
| 2 | Usage error (bad command-line arguments) |
| 3 | File error (input missing or not `.tex`; output not `.docx`, folder missing or not writable) |
| 4 | Toolchain error (Pandoc missing or not version 3.9) |
| 5 | Conversion error (Pandoc could not read the input) |
| 6 | Limit exceeded (for example the Pandoc time limit) |

No output file is written when the exit code is not 0.

## Development

```
pytest
```

Tests that need the real Pandoc 3.9 are skipped when it is not on PATH. All other tests use a fake Pandoc. Set `TEJTEX_NO_SKIP=1` to turn every skip into a failure. CI (GitHub Actions, Linux and Windows, Python 3.10 and 3.12) installs Pandoc 3.9, runs everything with `TEJTEX_NO_SKIP=1` and tests a clean install of the built wheel.

[docs/testing.md](docs/testing.md) covers the test layout, the corpus and the LibreOffice and Word checks. Changes are in [CHANGELOG.md](CHANGELOG.md).

| Module | Role |
|---|---|
| `cli.py` | Command line, logging |
| `compiler.py` | Pipeline: frontend → IR → backend |
| `source.py` | Reads the main file, resolves `\input`/`\include` inside the project root, maps positions back to files |
| `frontend.py` | Runs Pandoc (version check, `--sandbox`, timeout, memory cap, JSON log), marks skipped content |
| `caps.py` | Capability registry: support category for each skipped construct |
| `normalize.py` | Placeholders, image checks, equation labels, Pandoc clean-ups; element classification |
| `tree.py` | Pandoc AST traversal and validation |
| `backend/` | DOCX writer: `package.py` (clean package, reproducible ZIP), `writer.py` (routes every model node), `styles.py` (creates the styles the document uses), `numbering.py` (writes the list definitions to `numbering.xml`), `tables.py` (table grid, spans, widths), `media.py` (image parts and sizes), `check.py` (package, relationship, style, numbering, bookmark, link, field and table checks run on every output) |
| `ir/` | Document model: `nodes.py` (content tree), `context.py` (styles, numbering, relationships, references, source map), `build.py` (two passes), `bib.py` (BibTeX reader and formats); no python-docx or lxml |
| `diag.py` | Diagnostics and the report |
| `config.py` | Settings |
| `errors.py` | Exit codes and the error type |

## License

MIT
