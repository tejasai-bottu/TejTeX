# TejTeX benchmark corpus

Real-looking LaTeX papers that every part of TejTeX is run against. They are the permanent regression corpus: each new feature has to keep all of them building, and the measurements in [STATUS.md](STATUS.md) show how far the Word output is from the PDF.

## What is in it

`papers.json` is the list. There are two kinds of entry.

**Papers in this repository** (`file`). Written for TejTeX and released under the project's MIT licence. Each one is built around features that are hard to convert:

| Paper | Class, engine | Features |
|---|---|---|
| `math-article` | article, pdfLaTeX | numbered and unnumbered display equations, `align`, `multline`, `cases`, matrices, under-braces, theorems and proofs, custom operators and macros |
| `twocol-tables` | article (two columns), pdfLaTeX | booktabs tables, `\multirow`, `\multicolumn`, `tabularx`, a table across both columns, footnotes, `\thanks`, an image |
| `tikz-figures` | article, pdfLaTeX | TikZ flow chart and automaton, pgfplots charts, subfigures |
| `report-structure` | report (two-sided), pdfLaTeX | title page, table of contents, chapters, running headers, nested lists, description list, quotation, verbatim, footnotes, appendix, `thebibliography` |
| `custom-packages` | article, pdfLaTeX | siunitx, listings, algorithm + algpseudocode, natbib author-year with BibTeX, cleveref, enumitem, colour, own macros and environments, hyperref |
| `xelatex-unicode` | article, XeLaTeX | fontspec with OpenType fonts, unicode-math, accented and non-Latin text typed directly |
| `lualatex-twocol` | article (two columns), LuaLaTeX | unicode-math, table, footnote, equations |

**Samples from the TeX distribution** (`dist`). The sample papers that ship with the publisher classes (IEEEtran, elsarticle, REVTeX, acmart). They are *not* copied into this repository: the scripts read them from the installed TeX distribution (`texmf-dist/doc/…`) and build a temporary copy. They run wherever the class and its documentation are installed and are skipped elsewhere.

[GAPS.md](GAPS.md) is the tracked list of what the Word output is missing or gets wrong on these papers (missing content, wrong content, unsupported constructs, wrongly built structures), kept apart from the element map's positioning problems. `python scripts/gap_check.py > gaps.json` produces the raw findings.

## Rules for adding a paper

1. One folder per paper with `main.tex` and everything it needs (images, `.bib`). No generated files.
2. Only files we may redistribute: written for TejTeX, or under a licence that allows it (state the licence and the origin in `papers.json`). Papers under other licences are not copied; they can be listed with the place to fetch them from.
3. The paper must build with a plain `latexmk` run and the engine named in `papers.json`. TejTeX never needs a change in the source.
4. List the features it covers and the files it needs (`needs`, checked with `kpsewhich`).
5. Run `python scripts/corpus_check.py --write` and commit the new `STATUS.md`.

## Running it

```
python scripts/corpus_check.py            # build everything, print the table
python scripts/corpus_check.py --write    # also update STATUS.md
python scripts/corpus_check.py math-article tikz-figures
python -m pytest tests/test_papers.py
```

For each paper the script builds a copy with `tejtex build` and another with plain `latexmk`, and reports:

| Column | Meaning |
|---|---|
| sources unchanged | every `.tex`, `.bib`, `.cls`, `.sty` and `.bst` file is byte-for-byte the same after the build, and the build made no such file that plain `latexmk` does not also make (REVTeX, for example, writes a `Notes.bib` itself) |
| pdf same as plain latexmk | every page renders to the same pixels as the plain build |
| columns | the column counts LaTeX reported for the pages (see the known limit below) |
| layout | the page layout was measured |
| text | share of the characters TejTeX reads from the PDF that `pdftotext` also reads (the `pdftotext` next to `pdflatex` is used: Git for Windows ships a Poppler build that cannot decode the XeLaTeX and LuaLaTeX fonts and returns U+FFFD) |
| synctex | SyncTeX data read completely |
| lines on a SyncTeX box | share of the PDF's body text lines that sit on a line box known to SyncTeX |
| words on their source line | of the words that occur once in the source and once in the PDF: found at the place SyncTeX gives for their source line + found for a neighbouring line / all |
| elements | elements of the document model (empty table cells not counted) |
| mapped, partial, missing | share of elements whose position is known, count of elements located only in part, count not located ([docs/elements.md](../docs/elements.md)) |
| high confidence | share of elements whose position is confirmed by two independent sources |
| text differs | elements whose PDF text differs from the document model (numbering styles, author-year citations, bibliography formatting) |
| text attributed | share of the PDF's body text that belongs to some element |
| docx placeholders | constructs the Word output still replaces by a placeholder |

The tests in `tests/test_papers.py` check the invariants (build, unchanged sources, measured layout, readable text, complete SyncTeX data) for every paper that can be built on the machine.

## Planned additions

Published papers with their LaTeX source (arXiv) will be added as a list of identifiers and checksums that a script downloads, so that papers whose licence does not allow redistribution can still be used locally. Only papers under CC BY or CC0 will be copied into the repository.
