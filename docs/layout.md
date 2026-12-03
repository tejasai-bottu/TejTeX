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

## SyncTeX: from source lines to places on the page

`tejtex build` asks LaTeX for SyncTeX data (`-synctex=1`). LaTeX then writes `main.synctex.gz` next to the PDF; this is the file editors use to jump between source and PDF. `tejtex.synctex.read(pdf, folder)` reads it. All coordinates are points of 1/72 inch from the top-left corner of the page, the same as the text lines.

| Call | Result |
|---|---|
| `sync.spots(file, line)` | The places where the material of a source line was set: one entry per line box, with page, baseline, the box's top and bottom, and a horizontal range |
| `sync.boxes(file, line)` | The boxes LaTeX finished on that source line, largest first, with their exact size |
| `sync.maths()` | Every stretch of mathematics that SyncTeX marks: page, baseline, start and end |
| `sync.ok`, `sync.complete`, `sync.why` | Whether data was read, whether the file was complete, and what is wrong if not |

What a source line means in SyncTeX, as measured on real documents:

- **Running text** is tagged with the source line it was typed on. The horizontal range of a line is accurate to about one word at each end, because SyncTeX records positions between words, not the words themselves.
- **Environments are tagged with the line where they end.** A display equation is found with the line of `\end{equation}`, each row of `align` with the line of `\end{align}`, a `tikzpicture` with its `\end` line, a float with the line of `\end{figure}` or `\end{table}`. These boxes have exact sizes.
- **Table cells** are separate boxes on the line of their row.
- **A footnote** has two places: its mark in the text and its text at the foot of the page.

Limits:

- Text that is typed in one place and typeset in another is tagged with the place where it is typeset: `\title` and `\author` (set by `\maketitle`), the body of a `\newcommand`, a caption in a list of figures.
- Inside a TikZ picture only the picture's outer box is reliable. TikZ places its nodes with drawing commands that SyncTeX cannot see, and the engines disagree about them (XeLaTeX reports the node text at the picture's origin).
- LuaLaTeX tags mathematics with the last line of the file, so `maths()` gives correct positions but no usable source line under LuaLaTeX.
- An image has no record of its own; only the line box that contains it is known. Its exact frame will be read from the PDF.
- A missing, stale (older than the PDF), damaged or cut-off file never stops a build. `read` returns what it could read (complete pages only) and says so in `why`.

## Elements

The element map built on the text lines, the vector graphics of the PDF and SyncTeX is described in [elements.md](elements.md).

## The page of the DOCX

`tejtex build` gives the DOCX the page of the PDF (`tejtex.geometry`, Phase 7.2): the paper size, the margins (`top`, `bottom`, `left`, `right` of the layout), the header distance (`head_top`) and the footer distance (from `foot_skip`), mirrored margins when the odd and even pages differ, and two columns with the measured `\columnwidth` and `\columnsep` when most pages have two. In a two-column document the title block goes into a one-column section of its own, as far as the element map finds title, authors, date or abstract crossing the gutter on the first page (IEEE and article put the abstract in the first column, REVTeX and acmart across the page); the rest follows in a continuous two-column section. Tables and images in the columns are sized to the column. Without a measured layout (or with `tejtex compile`) the template's page is kept.

## The fonts and styles of the DOCX

`tejtex build` also sets the Word styles from the PDF (`tejtex.typeset`, Phase 7.3). Only the styles change, apart from the first paragraph after a heading, which gets no first-line indent of its own; a user who changes a style in Word changes every paragraph that uses it.

- **Body (`Normal`, `Body Text`).** The font of most of the body text (counted in glyphs), its size rounded to half a point, line spacing "at least" `\baselineskip`, first-line indent `\parindent`, space between paragraphs `\parskip`, justified. The first paragraph after a heading has no indent, as in the standard LaTeX classes.
- **Other styles.** For every style the element map finds (title, author, date, abstract, headings, caption, footnote text, code, bibliography): font, size, bold and italic from the PDF font most of its elements use; alignment (centred when both sides are free and equally wide, or for title, authors and date when both sides are free, since authors set side by side are centred in their own boxes; justified for text of several lines that reaches the right edge, otherwise left); line spacing scaled with the size. Headings and captions also get the space above and below them, the median distance to the nearest element above and below (for captions only elements of the same float). The abstract gets its left and right indents. The title block's spacing is left to Phase 7.4.
- The template's theme fonts, colours and borders of the title and heading styles are removed.
- **Fonts.** The PDF's fonts are replaced by fonts that Word has on Windows:

| PDF font | Word font |
|---|---|
| Computer Modern, Latin Modern, CM-Super (EC) | Cambria |
| Times (Nimbus Roman, TeX Gyre Termes, newtx, STIX) | Times New Roman |
| Linux Libertine | Times New Roman |
| Palatino (TeX Gyre Pagella) | Palatino Linotype |
| Helvetica (Nimbus Sans, TeX Gyre Heros) | Arial |
| typewriter fonts (CM Typewriter, Inconsolata, Courier) | Consolas |

Cambria and Times New Roman are about 5% narrower than Computer Modern and 1% narrower than Libertine. That is on purpose: Word justifies a line only by widening its spaces, while TeX also narrows them, so a slightly narrower font breaks the lines where LaTeX does most often (measured in [the Phase 7 report](phase7-test-report.md)).

## The title block of the DOCX

`tejtex build` places the title block where the PDF has it (`tejtex.typeset.plan`, Phase 7.4):

- **Vertical positions from baselines.** The element map gives the baseline of the first and last line of the title, every author, the date, the abstract label and the abstract. Word puts a line's baseline at the top of its line box plus the line height minus the font's descent, where the line height is the larger of the style's line spacing and the font's own height (`winAscent + winDescent`, plus the extra line gap Word adds for some fonts). From that, each paragraph gets the space before it that puts its first baseline on the PDF's: the title measured from the top margin, every other paragraph from the bottom of the one above it in the PDF. When what lies above it in the PDF is not part of the title block (a float that LaTeX put at the top of the column), the space is measured from that element, so a float that Word places elsewhere stays a float error instead of being hidden in the title block's spacing. The first body paragraph or heading gets the same treatment.
- **Authors side by side.** Authors whose boxes share a row in the PDF are written into a borderless table, one cell per author block, with the cells centred where the PDF centres the blocks; authors set one under the other in the same block (acmart) share a cell. A two-column document gets its section break after the whole table.
- **Abstract labels.** When the PDF prints a label before the abstract (article "Abstract", IEEE "Abstract—", acmart "ABSTRACT", elsarticle "Abstract"), the DOCX gets it, with the label's font and position: a paragraph in the new style *Abstract Title*, or, when the label starts the abstract's first line (IEEE), a bold or italic run at the start of the abstract.
- **Date.** `\today` is the date of the build, as in LaTeX, instead of Pandoc's 1970-01-01.

The spaces are written on the title-block paragraphs; the styles keep fonts, sizes and alignment and no spacing of their own. Without a measured layout, without a title in the PDF's first page, or with `tejtex compile`, the title block is written as before.

### Publisher front matter

Before Pandoc reads the source, `tejtex.front` rewrites the front-matter commands of four classes into what Pandoc understands; the user's files are not changed (the rewrite works on TejTeX's own copy of the text, like every other placeholder):

| Class | What the PDF prints | What the DOCX gets |
|---|---|---|
| acmart | author blocks with institution, "city, state, country" and e-mail; `\authornote` as a footnote; "CCS Concepts" (`\ccsdesc`, grouped by top concept, weights 500/300/100 as bold/italic/plain); "Keywords"; the teaser figure; "Acknowledgments" | one author entry per affiliation block, lines in acmart's order; *CCS Concepts* and *Keywords* as unnumbered headings with their text; the teaser as a figure; `CCSXML` and `\orcid` dropped (they print nothing) |
| revtex4-2 | authors grouped by affiliation ("A and B", "A, B, and C"), several affiliations joined with "and", "(X Collaboration)", author notes (`\altaffiliation` "Also at …", `\email`, `\homepage`) as footnotes, a title note, "(Dated: …)", "Acknowledgments" | the same groups and lines; the notes as footnotes; `\preprint` dropped (not printed in reprint mode) |
| IEEEtran | "Index Terms—…" after the abstract, memberships after the names, the drop-cap first word | the keywords as a second abstract paragraph with a run-in "Index Terms—"; `\IEEEmembership` in italics; `\IEEEPARstart{T}{his}` as "T" + small-capital "his" |
| elsarticle | "Graphical Abstract" and "Highlights" pages, "Keywords:", authors and affiliations (keyval or plain) | unnumbered headings *Graphical Abstract* and *Highlights* with their content, "Keywords:" before the keywords (`\sep` as commas), authors with their non-empty affiliation fields |

Author blocks whose first line is set in a different size or shape than the rest (names 12 pt, affiliations 10 pt in acmart; IEEE affiliations in italics) get the measured name look in the *Author* style and the rest of each block in the character style *Author Detail*.

## Footnotes, running heads and page numbers

- **Footnotes** are native Word footnotes (`word/footnotes.xml`, Phase 7.5): Word numbers them, keeps them at the foot of the page that refers to them, and renumbers them when text is moved. Notes that LaTeX marks with symbols (`\thanks` and author notes: ∗, †, ‡, …) use Word's custom marks with the same symbol and do not take a number; body notes are numbered 1, 2, … as in LaTeX. IEEEtran prints its `\thanks` notes without a mark: they get an invisible custom mark (a zero-width space; Word cannot export a document whose custom mark is empty). REVTeX letters the notes in a table a, b, … and restarts for each table; the DOCX uses the same letters as custom marks, with the notes at the page foot. Notes in table cells, several notes in one paragraph and links or bookmarks inside notes work as in the body (the note's links get their own relationships). The `\ref` to a label inside a note still points to it. With a measured map the *Footnote Text* style starts the note's first line where the PDF's mark starts (first-line indent) and has a tab stop where the PDF's note text starts; the mark is followed by a tab, so the text lines up whatever the mark's width. Without a map the mark is followed by a space.
- **Running heads and footers** (`tejtex.furniture`) are read from the PDF's head and foot lines: each line is split where its glyphs leave a gap of more than 1.5 em, each piece is placed left, centred or right on the text block (tab stops at the centre and the right edge; the *Header* and *Footer* styles' own tab stops are cleared in these paragraphs), and a piece that is the page's label (`\thepage`) becomes a `PAGE` field. The most frequent pattern of the odd pages, the even pages (two-sided documents) and the first page decides the Word header and footer; Word's "different first page" and "different odd and even pages" are switched on when those differ. The header and footer distances put the PDF's baselines on Word's, with Word's line metrics. Roman page labels give a lower-roman page number format.
- What changes from page to page in the PDF beyond the page number (a running head with the current section) keeps the most frequent text; page-number restarts (a title page, Elsevier's front-matter pages) need sections and are part of 7.6.


## Line and page locking

`tejtex build` puts the DOCX's line and page breaks where the PDF has them (Phase 7.6); `tejtex build --reflow` leaves breaking to Word, as before 7.6.

- **Where the lines end.** The element map knows, for every word of the document model it found in the PDF, the PDF line it is on. Where two words of one paragraph are on different lines, the DOCX gets a manual line break (`w:br`) in place of the space between them. Word justifies a line that ends with a manual break in a justified paragraph, so a locked line fills the measure as the PDF's does. Locked are body paragraphs, headings, list items, captions, theorem text, footnotes and the abstract.
- **Hyphenated words.** Where LaTeX split a word at the end of a line, the DOCX writes the first part with a hyphen and breaks the line (Kiran's choice, 2 December 2026: an optional hyphen would keep the word whole for search and spell-check, but Word does not show it before a manual line break).
- **Lines that are too wide for Word.** A locked line must fit, or Word wraps it and adds a line. TejTeX measures each locked line in the Word font (the advance widths of Cambria, Times New Roman, Palatino Linotype, Arial and Consolas, read from the font files installed on the build machine) and, when it is wider than the PDF's line, condenses its characters by the smallest character spacing that fits (`w:spacing`, in steps of 1/20 pt), at most 1/20 em per character (0.5 pt at 10 pt, enough for the widest font differences, such as Consolas against Computer Modern's typewriter): a line that needs more is not a font difference but a line the map did not delimit (a missed break), and Word breaks it. On a machine without these fonts nothing is condensed.
- **Page breaks.** In a one-column layout a paragraph that the PDF continues on the next page gets a page break at that line, and a paragraph or heading that starts a new page gets *Page break before*. In two-column layouts only lines are locked: Word keeps figures and tables where they are anchored while LaTeX floats them to the top of a column, so Word's columns hold other content than the PDF's; a forced column break after a column that is fuller in Word left a nearly empty column (the first 7.6 run turned REVTeX's 7 pages into 13 and ACM's 6 into 11). Column locking comes with the two-column floats that are not at the top of a column (Phase 9, after 9.1).
- **Mathematics (Phase 8).** Paragraphs with inline Office Math are locked like other paragraphs: a line may also end just before an inline formula, and lines that contain a formula are not condensed (Word cannot measure the formula). A display equation is its own Word paragraph, so the line before it and the line after it end there anyway; in one-column layouts a page break the PDF has just before or just after a display equation becomes *Page break before* on the equation or on the text after it.
- **Display-equation spacing.** The *Equation* style's space above and below is the median visible gap between display equations and the nearest text line above and below them in the PDF (same column). A heading right after an equation keeps the larger of the equation's space below and its own space above, as LaTeX's `\addvspace` does, instead of Word's sum of both; headings measure their own space above from an equation above them across the whole column, not only where the two boxes overlap.
- **A one-line title** that is wider in the Word font than in the PDF is condensed like a locked line, so it does not wrap and push the first page down.
- **Pages before the title.** When the PDF prints body content on pages before the title block (elsarticle's graphical abstract and highlights), the DOCX writes that content first and starts the title block on a new page, in the PDF's order. The order is kept with `--reflow` too.
- **Title and abstract pages.** A page break the PDF has between the title block and the abstract (report's title page) is a *Page break before* on the abstract's title.
- **Floats (Phase 9.1).** A captioned figure or table that the map found completely and that LaTeX moved away from the text (the text before it ends elsewhere on the page, or on another page) is written at its PDF position: page, column (left, right, or both for `figure*`), top, height and the gap below it, measured to the next text line or float. It goes before the first paragraph, heading or display equation that starts on its PDF page, and a *Page break before* on that paragraph moves to the float. Floats stacked under one another move or stay together. In two-column layouts only floats with no text line above them in their column move (the title block excepted); the others stay at their anchors until columns are locked. On a page with placed floats, display equations carry no space above (it goes to the paragraph before them, or comes from the float's gap), and a heading after text takes the PDF's space above when it differs from its style's by more than 3 pt.
- **Not locked.** Paragraphs with a placeholder or with a formula that stayed TeX source (the source text is wider than the typeset formula), paragraphs whose words the map found less than 95% of (for example bibliography entries that TejTeX formats differently from the `.bbl`) or found out of order (text repeated word for word, where the map can pair the wrong copies), table cells, the title block and code. Word breaks these itself.
- **Editing.** The text stays ordinary Word paragraphs and runs; only the manual line breaks, the hyphens at locked line ends and the character spacing of condensed lines are added. For heavy editing, build with `--reflow`.
