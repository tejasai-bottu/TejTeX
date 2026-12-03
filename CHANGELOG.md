# Changelog

All dates are 2026. Version 0.1.0 is not released yet.

## Phase 9 — Floats and complex structures

### 9.1 Floats at the PDF's place
- `tejtex build` places figures and tables that LaTeX moved (`[t]`, `[b]`, `[p]`, `figure*`) at their PDF position: a figure is a Word frame anchored to the page, as tall as the PDF's float, with the PDF's gap below; a table stays a native Word table, floating (`w:tblpPr`) under a framed caption; a wide float spans both columns. Floats that LaTeX set where they are in the text, and floats the element map finds only in part, stay in the text. The float goes before the first paragraph, heading or display equation on its PDF page and takes that paragraph's page break.
- In two-column layouts only floats at the top of a column move; Word wraps the other column's text around a float placed elsewhere, so those wait for column locking (GAPS F07).
- On pages with placed floats a display equation's space above becomes the previous paragraph's space below (Word draws an equation with space above lower than its line when a frame is on the page, and the next paragraph overlapped it), and a heading after text takes its space above from the PDF when that differs from its style by more than 3 pt.
- `scripts/fidelity_check.py`: floats on the PDF's page, in its column, in place, floats that overlap other text, and every float's page, column and top in both PDFs.
- Word on 12 papers against Phase 8: visual difference 55.0 → 54.2%; elsevier-article 83.4 → 78.8% (table and figure above the last equation as in the PDF, page 4 83.8 → 65.6%), aps-revtex 48.9 → 47.4% (wide Figure 2 at the top of page 5), twocol-tables 76.4 → 73.6% (Tables 1 and 2 at the top of their columns within 2 pt; same page 79.3 → 74.4% because `table*` is still in column 2, D01); no float overlaps other text; fields update correctly in Word. Details in [docs/phase9-test-report.md](docs/phase9-test-report.md); results in `corpus/fidelity/9.1-word.json`.

## Phase 8 — Native Word equations

- Mathematics is written as native Word equations (Office Math, OMML) instead of TeX source: TejTeX sends every formula of the document model to Pandoc in one batch (`tejtex.maths`) and puts the result in the document's paragraphs. Old font switches (`{\bf x}`, `{\cal M}`, `{\rm d}`) and REVTeX's `\alt`, `\agt`, `\openone` are rewritten for Pandoc first; the source stays as it is. A formula Pandoc cannot read stays TeX source, with a warning that counts them; all 126 formulas of the corpus convert.
- A display equation is a centred paragraph of the new *Equation* style; the text after it continues without indent. Equation numbers are inside the equation, right-aligned by Word's equation-number mechanism (`#` with `m:maxDist`); each number is a `SEQ` field (with `STYLEREF` for `(2.1)`) inside a bookmark, so `\eqref` fields and renumbering work as before; every numbered row of `align` or `eqnarray` gets its own number.
- `tejtex build` measures the space above and below display equations (mapped or partly mapped) in the PDF for the *Equation* style; a heading after an equation keeps the larger of the two spaces, as LaTeX does, instead of their sum; headings measure their space from an equation above them.
- Line and page locking now covers paragraphs with mathematics: the PDF's line breaks before and after inline formulas and, in one-column layouts, page breaks before and after display equations. A paragraph whose words the map found out of order is no longer locked.
- A one-line title that is wider in the Word font than the PDF's line is condensed like a locked line (it wrapped into two lines in math-article and pushed the page down by 17 pt).
- Fixed: a TeX comment in an equation environment hid the next row's number (elsarticle's template has `\nonumber` in a comment; its equation (4) had no number since Phase 5).
- `scripts/fidelity_check.py`: paragraph height of paragraphs with inline mathematics and of display equations, share of locked paragraphs; *TeX source* is now counted per formula.
- Word on 12 papers against 7.6: visual difference 59.3 → 55.0%, same line text 47.5 → 61.8%, same page 81.3 → 83.4%, in place 14.2 → 21.5%; REVTeX back to 7 pages (53.2 → 48.9%), math-article 77.5 → 48.4%, Elsevier 85.9 → 83.4%; display equations no longer the largest height error (REVTeX +330 → −47 pt, math-article paragraphs +307 → −18 pt). Native text 84.9 → 93.2%, TeX source 8.3 → 0%. GAPS: C01 closed, F06 partly, F08 new. Details in [docs/phase8-test-report.md](docs/phase8-test-report.md); results in `corpus/fidelity/8-word.json`.

## Phase 7 — Page and typography

### 7.1 Fidelity harness
- `scripts/fidelity_check.py`: builds each corpus paper, renders its DOCX to PDF (Word, or LibreOffice on Linux), compares every page with the LaTeX PDF (ink overlap with a 2 pt tolerance) and every text element's place (element map on both PDFs), and reports the share of the PDF's text that is native in the DOCX, mathematics as TeX source, not converted, or missing. Overlays show both pages in one image.
- `scripts/word_pdf.vbs`: renders DOCX files to PDF in Word's own hidden instance and never touches a Word that is already running.
- Fixed (found by the first Word render): every top-level heading was numbered 1 in Word (the heading list carried a restart that Word applies to every style-numbered heading); `\ref` fields to sections and theorem numbers followed it.
- Baseline on the corpus recorded in [docs/phase7-test-report.md](docs/phase7-test-report.md): mean visual difference 83%, 0% of the elements in place, 84% of the text native.

### 7.2 Page geometry
- `tejtex build` writes the DOCX on the PDF's page: paper size, margins, header and footer distances, mirrored margins for two-sided layouts, and two columns with the measured column width and gap (`tejtex.geometry`, `backend/page.py`).
- In two-column documents the title block (title, authors, date, and the abstract where the class sets it across the page) is a one-column section; the element map says how far it reaches. The body follows in a continuous two-column section.
- Tables and images in the columns are sized to the column width.
- `tejtex compile` and builds without a measured layout keep the template's page.
- `scripts/fidelity_check.py --template` measures the DOCX on the template page, for before/after comparisons; a paper that fails to render no longer stops the run.

### 7.3 Fonts, sizes and spacing
- `tejtex build` sets the Word styles from the PDF (`tejtex.typeset`): the body font, size, line spacing (`\baselineskip`, "at least"), first-line indent, paragraph space and justification; for title, authors, date, abstract, headings, captions, footnotes, code and bibliography the font, size, bold, italic and alignment the element map measures; the space above and below headings and captions; the abstract's indents. The first paragraph after a heading is not indented.
- PDF fonts are replaced by Word fonts: Computer Modern / Latin Modern / CM-Super → Cambria, Times-like fonts and Libertine → Times New Roman, Palatino → Palatino Linotype, Helvetica → Arial, typewriter → Consolas. The choice was measured on the corpus (Cambria breaks the most lines where LaTeX does).
- The element map records each element's Word style and its PDF font and size; `tejtex build` makes the map whenever the layout is measured.
- `scripts/fidelity_check.py`: columns *same size* and *same lines*; `--plain` measures without the new styles; `--cm` and `--libertine` try other substitutes.
- Two more gaps in [corpus/GAPS.md](corpus/GAPS.md): footnotes at the end of the document instead of the page foot (F02, planned for 7.5) and the article's "Abstract" label (in A05).

### 7.4.1 Title block
- The title block is placed where the PDF has it: every title-block paragraph gets the space before it that puts its first baseline on the PDF's, from the element map's baselines and the line heights Word uses for the fonts (`typeset.plan`). A float above an element in the PDF is measured as a float, not absorbed into the spacing.
- Authors set side by side become a borderless table with the PDF's rows and cell centres (article, IEEE, acmart); stacked names in one block share a cell; two-column documents end their title section after the table.
- Abstract labels from the PDF: a paragraph in the new *Abstract Title* style, or a run-in bold/italic label (IEEE "Abstract—").
- `\today` is the build date (`SOURCE_DATE_EPOCH` if set) instead of 1970-01-01 (B01).
- The element map records each element's first and last baseline and the box of its own first line.
- `scripts/fidelity_check.py`: title top, title height, body dy, floats in place, footnotes at foot; `--baseline` compares paper by paper with an earlier run. The 7.3 results are kept as the baseline in `corpus/fidelity/7.3-word.json`.
- Word on 12 papers against 7.3: visual difference 73.8 → 63.7%, elements in place 1.9 → 10.4%; the title starts within 1 pt of the PDF's in every paper whose title is on page 1.

### 7.4.2 Publisher front matter
- `tejtex.front` rewrites the front matter of acmart, REVTeX, IEEEtran and elsarticle into commands Pandoc reads, on TejTeX's copy of the source: ACM affiliations, e-mails, author notes, CCS concepts, keywords, teaser figure and acknowledgments (`CCSXML` and `\orcid` dropped); REVTeX author groups with affiliations, collaborations, author and title notes, "(Dated: …)" and acknowledgments (`\preprint` dropped); IEEE keywords as "Index Terms—" in the abstract, `\IEEEmembership`, `\IEEEPARstart` as the plain word, `\markboth` out of the body; Elsevier graphical abstract, highlights and keywords titles and author affiliations. No placeholder remains for these commands.
- Author blocks get the measured name look in *Author* and the affiliation lines in the new character style *Author Detail*; authors side by side are one cell each.
- The abstract label is written whenever the PDF prints one, also when the title is not on page 1 (Elsevier); abstracts get their measured first-line indent; the first body paragraph gets its measured space only when it is the paragraph that was measured.
- Word on 12 papers against 7.4.1: ACM 45.5 → 44.0%, REVTeX 48.9 → 48.6%, Elsevier 98.0 → 97.4%, IEEE journal 52.4 → 54.3% (in place 3.4 → 13.8%); text accounted for in the four publisher papers up by 1.7–5.7 points except the IEEE journal (drop-cap paragraph not located, E06). GAPS: A01, A02, A15, B01, B02 closed; A03, A04, A05 partly.

### 7.5 Footnotes, running heads and page numbers
- Footnotes are native Word footnotes at the foot of the page (F02): auto-numbered body notes, custom symbol marks for title and author notes, notes in tables, links and bookmarks inside notes; the package check covers the footnotes part.
- Marks as the class prints them: IEEEtran `\thanks` notes have no mark (an invisible custom mark; an empty one makes Word's PDF export fail); REVTeX notes in a table are lettered a, b, … and restart for each table (A07, numbering).
- The *Footnote Text* style starts the first line where the PDF's mark starts and puts the note's text on a tab stop where the PDF's text starts; unmarked notes get the PDF's first-line indent.
- Headers and footers from the PDF's page furniture (`tejtex.furniture`): running heads, page numbers as `PAGE` fields, left/centre/right pieces on tab stops (the *Header* and *Footer* styles' own tab stops are cleared), different first page and odd/even pages, header and footer distances from the PDF's baselines, roman page numbers (A14).
- `scripts/fidelity_check.py`: Word lines above and below the text block are page furniture, as in the PDF (they were matched to body elements before); new column *running heads and page numbers in place*; a stale PDF from an earlier render is deleted before rendering.
- Word on 12 papers against 7.4: visual difference 63.6 → 62.1% (IEEE journal 54.3 → 42.3%, REVTeX 48.6 → 45.0%, ACM 44.0 → 41.4%), elements in place 11.2 → 13.6%; footnotes at the foot of the right page in twocol-tables (4/4), aps-revtex (9/10) and acm-sigconf (1/1); every running head and page number of the PDF in place in Word where the DOCX has the PDF's pages. GAPS: A14 and F02 closed, A07 numbering; new A19, B05, F03–F05.

### 7.6 Line and page locking
- `tejtex build` puts the DOCX's line breaks where the PDF has them: a manual line break between two words that the element map finds on different PDF lines, a visible hyphen where LaTeX split a word; Word justifies lines that end with a manual break. `--reflow` leaves breaking to Word.
- A locked line that is wider in the Word font than in the PDF is condensed by the smallest character spacing that fits; the widths are read from the Word fonts installed on the build machine (`backend/fonts.py`).
- One-column layouts also get the PDF's page breaks (inside a paragraph, or *Page break before*); two-column layouts get lines only, because forced column breaks need floats in place (Phase 9).
- Not locked: paragraphs with inline mathematics or placeholders, paragraphs the map matches below 95%, table cells, the title block and code.
- Content the PDF prints on pages before the title block (elsarticle's graphical abstract and highlights) comes first in the DOCX; the report's title and abstract pages are pages of their own.
- Indented blocks whose lines end flush right (the article abstract) are justified, not centred.
- `scripts/fidelity_check.py`: column *same line text* (PDF lines found word for word in Word) and `--reflow`.
- Word on 12 papers against 7.5: visual difference 62.1 → 58.9%, same line text 38.8% (`--reflow`) → 47.4%, same page 70.4 → 80.7%; custom-packages 73.4 → 54.7%, report-structure 93.1 → 80.9%, Elsevier 97.4 → 85.9% (pages in the PDF's order); REVTeX 45.0 → 47.3% and ACM 41.4 → 44.7% are worse because locked lines no longer hide the extra height of display mathematics as TeX source, run-in headings and floats. GAPS: A04 closed, F05 partly; new D05, F06, F07.

## Phase 6 — Dual build and measurement

### 6.1 Unified build
- `tejtex build main.tex` runs the user's LaTeX build with latexmk, then compiles the DOCX; `main.pdf` and `main.docx` come from one command.
- Engine from `--engine`, the `% !TEX program` comment, or the user's latexmkrc; pdflatex otherwise. Options `--latexmk`, `--latex-timeout`, `--engine`.
- LaTeX errors exit with code 5 and show the first log errors; a missing latexmk is code 4; a timeout is code 6 and stops the whole process tree.
- `tejtex compile` is unchanged.
- `scripts/build_check.py` compares a `tejtex build` PDF with a plain latexmk PDF (pages, page size, text, fonts) and checks that sources are unchanged.
- CI installs TinyTeX so the real LaTeX tests run on Linux and Windows.

### 6.2 Build probe and layout model
- `tejtex build` loads a probe through latexmk's `-usepretex`; it writes the page geometry, columns, body font and the page labels to the log. Sources and the PDF are unchanged.
- `tejtex.layout`: the layout model (points of 1/72 inch); page sizes come from the PDF (pdfminer.six, new dependency).
- `--layout FILE` writes the model as JSON ([docs/layout.md](docs/layout.md)).
- A build that fails before `\begin{document}` is tried again without the probe; a build that was already up to date without the probe is run once more with it.
- `scripts/layout_check.py` compares the model with the positions of the characters in the PDF; `scripts/build_check.py` also compares the pages pixel by pixel.

### 6.3.1 PDF text lines
- `tejtex.pdftext`: the PDF's text as positioned lines in reading order, with region, column, baseline, font, size and spans.
- `scripts/text_check.py` compares the lines with `pdftotext -raw` and draws them on the rendered pages.

### 6.3.2 SyncTeX
- `tejtex build` runs LaTeX with `-synctex=1` (probed builds only); the PDF stays pixel-identical.
- `tejtex.synctex`: reads `.synctex.gz` or `.synctex` from pdfLaTeX, XeLaTeX and LuaLaTeX; `spots`, `boxes` and `maths` map source lines to places on the page. Missing, stale, damaged or cut-off files are reported and never fail a build.
- A build whose SyncTeX file is missing is run once more, like a build without probe records.
- `tejtex.pdftext`: a superscript or subscript now joins the line it touches (it could join a fraction part above it).
- Fixed: a list, footnote, image or link inside `abstract` stopped the DOCX step with an internal error (found by the REVTeX sample of the corpus).
- `scripts/sync_check.py` checks the mapping on real documents and draws it.

### 6.3.3 Element map
- `tejtex.pdfmap`: locates every element of the document model in the PDF by combining the PDF's glyphs and vector graphics, the text of the model and SyncTeX; status (mapped, partial, missing, empty), confidence (high, medium, low), whether the PDF text matches the model, source lines, boxes per page and column, reading order ([docs/elements.md](docs/elements.md)).
- `tejtex build --map FILE` writes the map as JSON or as a Markdown report. A failure to make the map is a warning; the build still succeeds.
- Columns of every page are measured (`\columnwidth` and `\columnsep` at shipout), so REVTeX's two-column pages are read as two columns.
- Scripts and accents join their line before the page is split into columns; small-caps and letter-spaced words are read as one word.
- Punctuation hanging into the gutter (`microtype` protrusion in acmart) no longer makes a line "wide"; such lines had interleaved the two columns. A page reported with one column in a two-column document (REVTeX's balanced last page) is read in two when its glyphs show the gutter.
- Parts of an element that were not matched are also searched for near the element's other parts, so IEEE authors set side by side are mapped whole; two-word matches far from the rest of their element are dropped instead of misattributed.
- An element's boxes never cover another element's text: a paragraph after a run-in heading gets a box for the rest of its first line and one for its other lines.
- Source lines: text typed in one place and typeset in another (`\title`, `\author` at `\maketitle`) gets the line where it is typed; `tabularx` cells get the row they are typed on; a class-generated heading gets no source line and medium confidence instead of a wrong one.
- No more full LaTeX rebuild on every run when SyncTeX is switched off: the probe records `\synctex`, and only a missing file of a SyncTeX-enabled build is rebuilt.
- Fixed: a `\thanks` note in the title block was written into the DOCX as "[None]"; title-block notes now get LaTeX's symbols (*, †, ‡ …) and do not shift the numbers of the body's footnotes.
- Fixed: IEEE author blocks (`\IEEEauthorblockN`, `\IEEEauthorblockA`) were dropped from the DOCX; names and affiliations are now kept (a document's own definitions of these commands win).
- Fixed: a title or author list longer than 255 characters stopped the DOCX step with an internal error (Word's document properties allow 255); the properties now hold the authors' names only, cut at 255 characters.
- `scripts/map_check.py` draws the map on the rendered pages; `scripts/corpus_check.py` reports mapping figures for every corpus paper.

### Document-model gaps (before Phase 7)
- `scripts/gap_check.py`: for every piece of PDF text that no element of the document model accounts for, SyncTeX names the LaTeX command that printed it; with the unsupported constructs and the unlocated elements this gives the raw findings.
- `corpus/GAPS.md`: the tracked list (31 items): missing content (REVTeX and ACM title blocks, ACM and Elsevier front matter, class-printed titles, float captions, table notes, algorithms), wrong content (`\today` as 1970-01-01, ACM's CCS XML in the text, BibTeX-styled bibliographies, `\char`), unsupported constructs, wrongly built tables, and the element map's positioning problems kept apart.

### Benchmark corpus
- `corpus/`: seven papers written for TejTeX (equations, two columns, tables, TikZ and pgfplots, report structure, custom packages, XeLaTeX, LuaLaTeX) and five publisher-class samples read from the TeX distribution (IEEEtran conference and journal, elsarticle, REVTeX, acmart).
- `scripts/corpus_check.py` measures every paper; `corpus/STATUS.md` holds the result; `tests/test_papers.py` checks the invariants.
- CI installs the LaTeX packages the tests and the corpus need.

## Phase 5 — Advanced document semantics (`6c7a30d`)

- **5.1 Headings.** Heading levels 1–3 are numbered by one outline list linked to the `heading 1`–`3` styles, not by number text, so inserted or moved headings renumber. Starred headings switch the numbering off with `numId` 0.
- **5.2 Figures and tables.** Caption numbers are `SEQ Figure` and `SEQ Table` fields; per-chapter numbers are `{STYLEREF 1 \w}.{SEQ … \s 1}`.
- **5.3 Equations.** Equation numbers are `SEQ Equation` fields, with `\numberwithin`; bookmarks wrap the number.
- **5.4 Theorems.** Theorem numbers are counted from the `\newtheorem` lines (shared counters, numbering within a chapter or section, global counters, `\newtheorem*`) instead of Pandoc's numbers, which differed from LaTeX for unshared counters and starred environments; they are `SEQ` fields per counter.
- **5.5 Cross-references.** References to headings, figures, tables, equations and theorems are `REF` fields (`\w` for headings, `\h` for a link, `\* CHARFORMAT` so they look like the surrounding text). The checker verifies every field code and that every `REF` targets a bookmark.
- **5.6 Bibliography.** `.bib` files (`\bibliography`, `\addbibresource`, `\nocite`, `\bibliographystyle`) are read by a new BibTeX reader and become a `References`/`Bibliography` section: sorted or in citation order, BibTeX-style formats and sentence case, URLs as links. Entry numbers are `SEQ Bib` fields and citation numbers `REF` fields. Missing keys, files and bibliographies are reported. Word's native citation sources were investigated and not adopted (ADR 0003).
- Corpus `tests/data/fields` (checked against `pdflatex` and `bibtex`), `tests/test_fields.py`, `tests/test_bib.py`; `scripts/word_fields.ps1` for the insert-and-update check in Word; the LibreOffice check counts fields and numbered headings.

## Phase 4 — Core DOCX backend (Milestone 1)

### Stage 4.6 — Integration and compatibility

- Theorems (bold head), bibliography entries, code blocks, quotations and labelled environments are written natively. Footnote texts follow at the end of the document with their bookmarks.
- Integration corpus `tests/data/full` with every Phase 4 feature, and `tests/test_full.py`.
- The checker also validates hyperlink targets and schemes, picture relationships, drawing ids, style and numbering identifiers, bookmark order and table structure. Each check has a deliberately broken package in `tests/test_check.py`.
- `scripts/libreoffice_check.py` and `scripts/word_check.ps1` for the compatibility checks; the CI installs the built wheel into a clean environment.
- Docs: `docs/limitations.md`, `docs/testing.md`, `docs/phase4-test-report.md`.
- Word no longer opens generated files in Compatibility Mode. `settings.xml` now uses `compatibilityMode` 15, and the template's spelling state, revision ids and document ids are removed.
- Microsoft Word checks: automated through COM, plus Kiran's hands-on checklist. Phase 4 is complete.

### Stage 4.5 — Bookmarks and hyperlinks

- Bookmarks on headings, captions, equations, theorems, bibliography entries, list items, footnotes and other labelled environments.
- `\ref`, `\eqref`, `\autoref`, `\cref`, `\hyperref` and `\cite` are internal links. `\href` and `\url` are external links.
- Only `http`, `https`, `ftp` and `mailto` targets become links; anything else keeps its text and is reported.
- An undefined `\eqref` shows `(??)`, as in LaTeX.

### Stage 4.4 — Tables and images (`fa20feb`)

- Native tables with merged cells, repeating header rows, alignment, relative widths and captions; the `Table` style is based on `Table Grid`.
- Images in `word/media/` with the model's relationship ids, each file stored once, sized from `\includegraphics` options.
- PNG, JPEG, GIF, BMP and TIFF are recognised by content. Other formats get a `render` diagnostic and a placeholder.

### Stage 4.3 — Lists and numbering (`dfa610a`)

- Native list numbering with independent restarts, nesting, LaTeX's label formats per depth, custom `\item[…]` labels and description lists.
- `\item[…]` labels are no longer lost, and enumitem `label=` and `start=` are mapped. Item references match LaTeX, including with enumitem.

### Stage 4.2 — Paragraphs and formatting (`41d7f66`)

- Model styles on paragraphs, built-in heading styles (Navigation Pane), native character formatting, title block, placeholder styles.

### Stage 4.1 — Backend foundation (`83db7bc`)

- Clean, byte-for-byte reproducible DOCX package, routing for every model node, OOXML checker on every output.

## Phase 3 — Semantic document model (`8e03458`)

- Word-independent content tree and document context. Covers styles, list numbering, relationships, references, the source map, and LaTeX numbering rules.
- Project root rule for included files (ADR 0002).

## Phase 2 — LaTeX frontend (`003a756`)

- Pandoc 3.9 with `--sandbox`, a time and memory limit and a JSON log.
- Include resolution, the capability registry and diagnostics with file, line and column; marker pass for skipped content (ADR 0001).

## Phase 1 — Foundation (`698951c`)

- Command line, configuration, exit codes, Pandoc version check, CI on Linux and Windows, MIT licence.
