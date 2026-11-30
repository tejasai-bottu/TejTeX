# The layout model

The semantic IR ([ir.md](ir.md)) says what a document means. The layout model says what the LaTeX PDF looks like. It is measured during `tejtex build` and never guessed from the class or the packages ([ADR 0004](decisions/0004-fidelity-goal.md)).

`tejtex build main.tex --layout layout.json` writes it as JSON. The DOCX backend starts using it in Phase 7.

## How it is measured

- **The probe.** `tejtex build` passes latexmk a `-usepretex` option that loads `tejtex-probe.tex` (shipped inside the package, found through `TEXINPUTS`) just before the document class. The probe adds code to LaTeX's `begindocument/end` and `shipout/before` hooks. This code only writes lines such as `<tejtex textwidth=345.0pt/tejtex>` to the `.log` file. It makes no boxes, uses no `\write` register and creates no files, so the PDF is the same as without it (checked pixel by pixel, see [phase6-test-report.md](phase6-test-report.md)).
- **The PDF.** The size of every page is read from the PDF itself, because the PDF page and LaTeX's `\paperwidth` can differ (for example an `a4paper` class option without `geometry`).
- **Nothing in the project is edited.** No source file changes and no file is added to the project folder.

All lengths are in points of 1/72 inch (the unit of PDF and Word), rounded to 0.001. TeX points are converted with 72/72.27.

## Fields

| Field | Meaning |
|---|---|
| `measured` | `false` when the probe did not run (LaTeX older than 2020-10, or a latexmk setup that ignores `-usepretex`); then only `engine`, `cls`, `width`, `height` and `pages` are set |
| `engine`, `cls`, `options` | `pdftex`, `xetex` or `luatex`; the document class and its options |
| `width`, `height` | Size of the first page in the PDF |
| `left`, `right`, `top`, `bottom` | Distance from the page edges to the text block on odd pages; `top` is below the header |
| `twoside`, `left_even`, `right_even` | Two-sided layout and its margins on even pages |
| `text_width`, `text_height` | Size of the text block |
| `columns`, `column_width`, `column_sep`, `column_rule` | Columns at `\begin{document}` |
| `head_top`, `head_height`, `head_sep`, `foot_skip` | Header box: distance from the page top, height, gap to the text; footer baseline below the text block |
| `font`, `family`, `series`, `shape`, `encoding` | The body font as TeX names it, and its NFSS attributes |
| `size`, `leading`, `stretch` | Body font size, baseline distance (with `\baselinestretch` applied) and the stretch factor |
| `par_indent`, `par_skip` | Paragraph indent and the natural space between paragraphs |
| `pages` | For every page: `n`, `width`, `height`, the printed page number `label` and `columns` |
| `raw` | Every value the probe wrote, as TeX printed it (glue keeps its `plus` and `minus` parts) |

## Limits

- Values are those at the end of `\begin{document}`. Later changes (`\newgeometry`, `\onecolumn`, `multicol`) show only in `pages[].columns` for `\twocolumn`/`\onecolumn`; the positions of single elements come in stage 6.3.
- Font sizes of headings, captions and footnotes are not probed; they are read from the PDF in stage 6.3.
- A latexmkrc that sets its own `$pre_tex_code` loses it during `tejtex build`, because `-usepretex` replaces it.

## Text lines

`tejtex.pdftext.read(pdf, layout)` returns, for every page, the lines of text in reading order. A line has `page`, `region` (`head`, `body`, `foot`, `margin`), `column` (0 full width, 1 left, 2 right), `x0`, `x1`, `y` (baseline, measured from the top of the page), `font`, `size`, `text` and `spans` (runs in one font and size with their own `x0`, `x1`). Stage 6.3.3 matches these lines with the elements of the IR. Limits are listed in [phase6-test-report.md](phase6-test-report.md).
