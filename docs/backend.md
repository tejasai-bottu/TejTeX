# The DOCX backend

Phases 4 and 5. Package `tejtex.backend`. It writes the document model (`tejtex.ir`, see [ir.md](ir.md)) as a DOCX package.

## Rule: the model owns meaning, the backend owns representation

The backend does not decide anything the model already knows. It takes numbers, bookmark names, relationship ids, list instances and levels, style ids and placeholder texts from the model and writes them as Word structures. It never computes a figure number, resolves a label or chooses a list's restart behaviour.

This is enforced: the backend may import only `tejtex.ir.nodes`, `tejtex.errors` and its own modules from TejTeX (`tests/test_backend.py::test_backend_imports_only_the_model`).

## Contract

```
data = backend.render(doc)        # bytes of a .docx package
backend.write(doc, out)           # render, then write the file
```

- Every model node type is routed (`writer.BLOCKS`, `writer.INLINES`; `ListItem`, `Row`, `Cell`, `BibEntry`, `Meta` and `Document` are handled by their parents). A test fails if a node type is added to the model without a route. A node of an unknown type is an internal error (exit code 1).
- A node type with a native handler is written as Word structures. `Rule` (a horizontal rule) has no text and writes nothing.
- A `Footnote` inline is a native Word footnote (Phase 7.5): a `w:footnoteReference` in the text and a `w:footnote` in `word/footnotes.xml` whose paragraphs are in the `footnote text` style; numbered notes use Word's automatic number, symbol and letter marks are custom marks, labels inside a note become bookmarks there ([layout.md](layout.md#footnotes-running-heads-and-page-numbers)).
- Mathematics is Office Math (Phase 8). Before writing, `tejtex.maths` sends every formula of the model to Pandoc in one JSON document (`-t docx`) and keeps the `m:oMath` (inline) or `m:oMathPara` (display) Pandoc writes for it in `Math.omml`; old font switches (`{\bf x}`, `{\cal M}`) and REVTeX's `\alt`, `\agt`, `\openone` are rewritten first. An inline formula is an `m:oMath` inside the paragraph. A display formula ends the paragraph: it becomes a paragraph of its own in the `Equation` style, and the text after it continues in a new paragraph of the same style without first-line indent. A formula Pandoc cannot read stays TeX source text, with a warning that counts them.
- Equation numbers are inside the equation (below): the formula is an equation array (`m:eqArr`) with `m:maxDist`, each numbered row ends with `#` and the number in parentheses, and Word right-aligns it. An `eqnarray` that Pandoc writes as a matrix becomes an equation array with one row per matrix row and an alignment mark (`&`) before the relation, so that every row can carry its own number.
- Every package is checked before it is written (below). A package that fails is an internal error, and no file is written.

## Package

The backend starts from python-docx's default template and removes what does not belong to the document:

| Removed or replaced | Why |
|---|---|
| `docProps/thumbnail.jpeg` | python-docx's own preview image |
| `customXml/*` | template leftovers |
| `word/stylesWithEffects.xml` | Word 2010 compatibility copy of the styles, 430 KB |
| `docProps/app.xml` | claimed "Microsoft Macintosh Word"; now `Application: TejTeX` |
| `docProps/core.xml` | creator "python-docx", a 2013 timestamp; now title and authors from the document, no timestamps |
| `word/settings.xml` | Word 2010 compatibility, so Word showed "Compatibility Mode"; a claim that spelling was already checked; the template's revision ids and document ids. Now `compatibilityMode` 15 and none of the rest |

The ZIP is rewritten with a fixed timestamp (1980-01-01) and a stable entry order, so the same input gives a byte-identical file.

## Paragraphs, headings and runs (Stage 4.2)

- `Paragraph` → `w:p` with the model's style (`BodyText`, `Compact`, `BlockText`, `Caption`, …).
- `Heading` → `w:p` with Word's built-in `heading 1`–`heading 6` style (outline levels 0–5), which puts it in Word's Navigation Pane and LibreOffice's Navigator. The paragraph carries no direct formatting, so changing its style in Word behaves normally. Since Phase 5 the number is not text: it comes from the outline list linked to the heading styles (see "Dynamic numbering and fields").
- `TextRun` → `w:r` with only the properties the model sets: `w:b`, `w:i`, `w:u`, `w:strike`, `w:vertAlign` (superscript/subscript), `w:smallCaps`; code uses the `Verbatim Char` character style. Italic is whatever the model says, so `\emph` inside italic text is upright, as in LaTeX.
- `Break` → `w:br`. Characters that XML 1.0 does not allow (control characters, lone surrogates) are removed.
- Placeholders: inline → run with the `TejTeX Placeholder Char` style, block → paragraph with the `TejTeX Placeholder` style (both red italic), so unsupported content stays visible.
- Title block from the metadata: `Title`, one `Author` paragraph per author, `Date`, then the abstract paragraphs (`Abstract` style). The document properties carry the title and authors as well.

### Styles (`backend/styles.py`)

The model decides which styles a document uses (`StyleRegistry`); the backend makes sure each exists. Styles already in the template are reused (`Normal`, `Body Text`, `heading 1`–`6`, `Title`, `caption`). Missing ones are created with the model's id, name and base style and a simple look:

| Style | Type | Look |
|---|---|---|
| Compact | paragraph, based on Body Text | 2 pt before and after |
| Author, Date | paragraph | centred |
| Abstract | paragraph | indented 0.5 in on both sides, 10 pt |
| Figure | paragraph | centred, keep with next |
| Block Text (built-in) | paragraph | indented 0.5 in on both sides |
| Source Code | paragraph | Consolas 10 pt |
| Bibliography (built-in) | paragraph | 0.5 in hanging indent |
| footnote text (built-in) | paragraph | 10 pt |
| TejTeX Placeholder | paragraph | red italic |
| Hyperlink (built-in) | character | blue, underlined |
| Verbatim Char | character | Consolas |
| footnote reference (built-in) | character | superscript |
| TejTeX Placeholder Char | character | red italic |
| Table | table, based on Table Grid | single 0.5 pt borders on every cell (inherited) |

Word's own style names are used for built-in styles, so Word treats them as its built-in styles.

## Lists and numbering (Stage 4.3)

The model gives every list its numbering instance (abstract definition, level, start value) and every custom `\item[...]` label its own instance. The backend writes them to `word/numbering.xml` and puts `w:numPr` on the paragraphs (`backend/numbering.py`).

- **Ids.** The template's definitions stay (abstract 0–8 and instances 1–9, used by Word's `List Bullet` and `List Number` styles). The model's abstract definitions are added after them (`w:abstractNumId` 9, 10, …) and its instances after the template's (`w:numId` 10, 11, …), so ids never clash.
- **Levels.** Each abstract definition is `hybridMultilevel` with nine levels, each with the model's format and text (`decimal` `%1.`, `lowerLetter` `(%2)`, `bullet` `•`, …), a left indent of 0.5 in per level and a 0.25 in hanging indent, like Word's own lists.
- **Restarts.** Every instance has `w:lvlOverride`/`w:startOverride` for its level with the model's start value. Lists that share an abstract definition therefore restart independently, the way LaTeX starts every `enumerate` at 1, or at the value set with `\setcounter{enumi}`.
- **Items.** The first paragraph of an item gets `w:numPr` (`w:numId`, and `w:ilvl` = the list's level). The number is not text in the paragraph, so pressing Enter at the end of an item in Word gives the next number, and Tab and Shift+Tab change the level.
  - Further paragraphs of the item are indented to the item's text (`w:ind w:left`) without a number.
  - A nested list uses its own instance at its own level.
  - An item that starts with a nested list, and an empty item, get an empty numbered paragraph, so the number is not lost.
- **Custom labels.** `\item[(x)]` uses the label's instance, which has format `none` and the label as level text. The label does not step the counter, so the next ordinary item continues the count, as in LaTeX.
- **Description lists.** The term is bold at the start of the item's first paragraph, which has a 0.5 in hanging indent; further paragraphs are indented by 0.5 in. Nested lists inside use the next level.

`tests/data/lists` covers nesting to four levels, mixed `itemize`/`enumerate`, custom labels, restarts, `\setcounter`, enumerate-package and enumitem formats, multi-paragraph and empty items, description lists and item references. `tests/test_lists.py` replays Word's numbering rules on the generated `numbering.xml` and checks that every label matches what LaTeX prints.

Limitations:

- One paragraph holds one number, so an item that starts with a nested list shows its number on its own line; LaTeX puts both on one line.
- Math in a custom label is shown as its TeX source (`\star`): Word's level text is plain text and cannot hold an equation.
- enumitem `resume` is reported and not applied; the list restarts.

## Tables (Stage 4.4, part 1)

`Table` → a native `w:tbl` (`backend/tables.py`):

- **Grid.** The cells are placed on the grid the way Word expects: a cell is put in the first free column of its row, skipping columns that a row span from above still covers. A row with fewer cells than the table is padded with empty cells.
- **Merged cells.** A column span becomes `w:gridSpan`. A row span becomes `w:vMerge` (`restart`, then `continue` in the rows below), with the text centred vertically, as `\multirow` does.
- **Header rows.** The model's header rows (`\hline` or `\midrule` after the first row) get `w:tblHeader`, so Word repeats them on every page.
- **Alignment.** A cell's own alignment (`\multicolumn{2}{c}{…}`) or its column's (`l`, `c`, `r`) is written as paragraph alignment in the cell. Left is Word's default and is not written.
- **Widths.** Columns with a relative width from the model (`p{0.4\linewidth}`) get that share of the text width. The other columns share the rest equally, at least 0.5 in each. The table spans the text width, like a table inserted in Word.
- **Borders.** The table uses the `Table` style, which is based on Word's built-in `Table Grid`, so every cell has a thin border. Changing the `Table` style in Word restyles every table at once.
- **Cells.** Cell content goes through the normal routing, so paragraphs, runs, lists, images and nested tables in a cell are native. A nested table is followed by an empty paragraph, which Word requires. Two tables in a row are separated by an empty paragraph, because Word joins adjacent tables into one.
- **Captions.** The caption goes above the table, as `Table 1: Scores by group`, in Word's `caption` style, and is kept with the table. The number and the word "Table" come from the model.

Limitations:

- Pandoc does not keep the source's rules (`|`, `\hline`, `\toprule`), so every table gets the same grid borders.
- Pandoc does not keep the caption's position either, so a caption written below a table in LaTeX goes above it.
- Fixed widths (`p{3cm}`) arrive without a size and are treated like automatic columns.

## Images and figures (Stage 4.4, part 2)

`Image` → a DrawingML inline picture (`wp:inline`) in a run (`backend/media.py`):

- **Parts.** Each relationship from the model becomes one part, `word/media/image<n>.<ext>`, related to the document with the model's id (`rTej1`, …). An image used several times is stored once and every use points to the same part. Content types come from the file.
- **Formats.** The model accepts PNG, JPEG, GIF, BMP and TIFF, recognised by their first bytes, not by their names. PDF, EPS, SVG and anything else get a `render` diagnostic with the source location and a visible placeholder (`[image: figs/plot.pdf]`). A missing file gets a warning (Phase 2) and the same placeholder.
- **Size.** `width` and `height` from `\includegraphics` in `%`, `in`, `cm`, `mm`, `pt`, `bp`, `pc`, `px`, `em`, `ex` or as a multiple of `\linewidth`, `\textwidth`, `\columnwidth` or `\textheight`. With one of them the aspect ratio is kept. With neither, the image's own size and resolution are used. An image wider than the text is scaled down to the text width.
- **Alt text.** Alt text from the source is written to `wp:docPr/@descr`; Pandoc's default text `image` is not. Every picture has a unique `docPr` id.
- **Figures.** A `Figure` writes its blocks (`Figure` style: centred, kept with the caption), then the caption below, as `Figure 2: Two plots`.

Limitations:

- `scale=` and `angle=` are dropped by Pandoc without a report.
- Vector images need the renderer (a later phase).
- A file with a valid header but broken content is shown as a placeholder without a diagnostic.

## Bookmarks and hyperlinks (Stage 4.5)

The model gives every label a Word bookmark name and resolves every reference; the backend places the bookmarks and wraps references in `w:hyperlink`.

**Bookmarks** — `w:bookmarkStart`/`w:bookmarkEnd` with the model's name and a running id:

| Label on | Bookmark spans |
|---|---|
| `\section`…`\subsubsection`, `\chapter` | the heading's text (`Results`); its number comes from the outline list |
| figure, table with a caption | the caption's number fields (`2.1`) |
| figure, table without a caption | an empty bookmark at the start of the figure's first paragraph, or of the table's first cell |
| equation (each numbered row) | the number fields inside the parentheses (`2`) |
| theorem-like environment | the number fields (`1.1`); the name (`Note`) when it is unnumbered |
| `\bibitem`, `.bib` entry | the number field inside the brackets (`1`) |
| `\label` in a list item, footnote or paragraph | an empty bookmark at the label's position |
| other labelled environment | an empty bookmark at the start of its first paragraph |

Names follow Word's rules (a letter first, then letters, digits and `_`, at most 40 characters) and are unique ignoring case. The model makes them so: `fig:a` → `fig_a`, a second label that normalises to the same name → `fig_a_2`, `1abc` → `L1abc`, long labels are cut to 40 characters with a numeric suffix when needed. A label defined twice keeps its first place and gets a warning. The original LaTeX label stays in the model (`label` fields) and in the source map.

A bookmark wraps exactly what LaTeX's `\ref` prints for the label, so a `REF` field to it gives the same text (Phase 5).

**Internal links** — references to numbered headings, figures, tables, equations and theorems, and the numbers in citations, are `REF` fields since Phase 5 (see "Dynamic numbering and fields"). The rest are `w:hyperlink w:anchor="<bookmark>"` around the text the model resolved: references to list items (`2(a)i`), footnotes and other labels, and `\hyperref[label]{text}`. Forward and backward references work the same way because the model resolves them before anything is written. An undefined reference is written as `??` (`(??)` for `\eqref`) without a link; the model has already warned with the source location. Internal links have no character style, so they look like the surrounding text, as in a printed LaTeX document.

**External links** — `\href{url}{text}` and `\url{url}` become `w:hyperlink r:id="rTej<n>"` with the model's relationship id, a `TargetMode="External"` relationship in `word/_rels/document.xml.rels`, and the `Hyperlink` character style on their runs (runs with their own character style, such as code, keep it). The model allows only `http`, `https`, `ftp` and `mailto` targets without spaces or quotes. Anything else (`javascript:`, `file:`, `data:`, relative paths) keeps its text without a link and gets a `partial` warning with the source location.

Links are never nested: a reference inside the text of another link is written as text.

## Theorems, bibliography, code and footnotes (Stage 4.6)

- **Theorems.** `Theorem 1 (Title).` starts the first paragraph of the body, with the name, number and final full stop in bold, as LaTeX's default theorem style prints it. The body's italics come from the model. Since Phase 5 the number is a field.
- **Bibliography.** One paragraph per entry in the `Bibliography` style (hanging indent): `[1] Author. Title. Year.` Since Phase 5 the number is a field, and entries can come from `.bib` files (see [ir.md](ir.md)). The entry text is static; titles are italic where the style puts them in italics, and a URL is an external link.
- **Code blocks.** One paragraph in the `Source Code` style; line breaks are kept.
- **Footnotes.** Native Word footnotes at the foot of the page, see the contract above.

## Dynamic numbering and fields (Phase 5)

Numbers that LaTeX computes are Word structures that Word recomputes. Inserting, deleting or moving a heading, figure, table, equation or theorem in Word renumbers the document and its references after **Update Field** (F9 on a selection; Ctrl+A, F9 for the whole document). Every field carries the number LaTeX prints as its cached result, so the document shows the right numbers before any update and in programs that do not update fields.

**Headings (5.1).** One multilevel list (`w:multiLevelType` `multilevel`) has the levels `%1`, `%1.%2` and `%1.%2.%3`, each linked to its style with `w:pStyle`. The styles `heading 1`–`heading 3` carry the list (`w:numPr` in the style), so a heading paragraph has neither number text nor a `w:numPr` of its own, and a paragraph that gets a heading style in Word is numbered at once. A starred heading has `w:numId` 0, which switches the style's numbering off for that paragraph. Levels 4–9 have no number, as in LaTeX's default `secnumdepth`. In documents with `\chapter`, level 1 is the chapter. The list is written only when the document has a numbered heading.

**Captions, equations and theorems (5.2–5.4).** A number is a `SEQ` field, one sequence per LaTeX counter: `Figure`, `Table`, `Equation`, one per theorem counter (`theorem`; `\newtheorem{lemma}[theorem]` shares it) and `Bib` for the bibliography. When LaTeX numbers within a heading level (figures, tables and equations per chapter in documents with `\chapter`; `\newtheorem{x}{X}[section]`; `\numberwithin{equation}{section}`), the number is two fields: the heading number in full context, a full stop, and the sequence restarted at every heading of that level.

```
Figure {STYLEREF 1 \w}.{SEQ Figure \* ARABIC \s 1}: A plot        → Figure 2.1: A plot
x = y #({STYLEREF 2 \w}.{SEQ Equation \* ARABIC \s 2})            → (1.2.1)   (in the equation, right-aligned)
Theorem {STYLEREF 1 \w}.{SEQ theorem \* ARABIC \s 1} (Main).      → Theorem 1.1 (Main).
Remark {SEQ remark \* ARABIC}.                                    → Remark 2.
[{SEQ Bib \* ARABIC}] D. Knuth. The TeXbook. …                    → [1] D. Knuth. …
```

Equation numbers are simple fields (`w:fldSimple`) inside the equation's last argument (`m:d`), which is what Word accepts there; the bookmark wraps them. This is the pair of fields Word's own Insert ▸ Caption writes with chapter numbering, with the documented `\w` switch (which LibreOffice also understands) in place of Word's `\s`. An unnumbered theorem (`\newtheorem*`) has no field.

**Bookmarks.** The bookmark of a caption, equation, theorem or bibliography entry wraps only its number fields, so a `REF` to it gives exactly what LaTeX's `\ref` prints. A heading's bookmark wraps its text; its number comes from the list.

**Cross-references (5.5).** A `\ref`, `\eqref`, `\autoref` or `\cref` to a numbered heading, figure, table, equation or theorem is a `REF` field:

```
Section {REF sec_bg \w \h \* CHARFORMAT}     → Section 1.1   (\w: the heading's paragraph number in full context)
({REF eq_first \h \* CHARFORMAT})            → (2.1)         (the text of the bookmark)
Figure {REF fig_later \h \* CHARFORMAT}      → Figure 2.1    (\autoref; the name stays text)
```

`\h` makes the result a link, so Ctrl+click goes to the target. The text that LaTeX adds around the number (`(` `)` for `\eqref`, the name for `\autoref` and `\cref`) stays outside the field. A reference to a list item, a footnote or another label has no Word number to refer to and stays a static internal link. An undefined reference stays `??` with its warning.

**Citations (5.6).** Each number in a `\cite` is a `REF` to its entry's bookmark, so citations follow the bibliography numbers: `[{REF bib_a \h \* CHARFORMAT}, {REF bib_b \h \* CHARFORMAT}, p. 5]`. A missing key stays `?` with its warning.

A field is written as runs: `w:fldChar begin`, `w:instrText` with the code, `w:fldChar separate`, the result, `w:fldChar end`. Word formats an updated `SEQ` or `STYLEREF` result like the first character of the code, so a bold theorem number is bold in every one of these runs. A `REF` result would copy the formatting of the bookmarked text (a reference to a theorem became bold in Word), so `REF` fields have `\* CHARFORMAT`: the result looks like the field code, which has the surrounding text's formatting. No field uses `\* MERGEFORMAT`.

The cached results come from the model, never from the backend. `tests/helpers.py::update` replays Word's rules for `SEQ`, `STYLEREF` and `REF` on a package; the tests check that an update would change nothing, and that inserting or moving content changes the numbers the way Word does.

## Floats at the PDF's place (Phase 9.1)

With a layout (`tejtex build`), `Typeset.floats` lists the figures and tables to place, keyed by the paragraph, heading or display equation they go before; `Writer.place` writes them there instead of at their place in the text:

- **Figure** → its paragraphs (image or placeholder, caption) share one `w:framePr`: anchored to the page (`hAnchor`, `vAnchor` = `page`), at the PDF's left edge and width, `h` at least the PDF's height, `wrap="around"`, `vSpace` = the PDF's gap below (4–24 pt). The first paragraph's space before puts the content at the PDF's top inside the free band.
- **Table** → the caption paragraphs are a frame without vertical spacing; the table gets `w:tblpPr` (page-anchored, at the PDF's table body, `bottomFromText` = the gap below) and `w:tblOverlap never`. It stays a normal Word table.
- **Stacking.** Floats of one page are written in column order, top to bottom; the next float in the same column starts below the previous one's Word height (frames: paragraph heights from the fonts and style spacing; tables: rows from cell widths and paragraph heights, plus 3 pt a row).
- **Page break.** A *Page break before* on the anchor moves to the first float paragraph: a frame written before a paragraph with a page break would land on the previous page.
- **Wide floats** (`col` 0 in a two-column document) are written at the full text width.
- **Equations on float pages** (`Typeset.flat`) have no space before; the space goes to the previous paragraph's space after (the larger of both after another equation).
- **Headings on float pages** (`Typeset.heads`) get the PDF's space before.

Word behaviour these choices rest on is in [phase9-test-report.md](phase9-test-report.md).

## Validation (`backend/check.py`)

`check(data)` returns a list of problems; empty means the package passed. It runs on every output before it is written.

- **Package.** The file is a ZIP without duplicate entries, and every `.xml` and `.rels` part is well-formed (parsed without entity expansion or network access). `[Content_Types].xml` declares a content type for every part, including media, and every declared override exists.
- **Relationships.** In every relationship file, ids are unique and every internal target exists. Every external target is a hyperlink with an allowed scheme, so a `javascript:` or `file:` target is caught.
- **Document references.**
  - The main document is WordprocessingML with a body, and every `r:id`, `r:embed` and `r:link` in it has a relationship.
  - A hyperlink has exactly one target: `w:anchor` or `r:id`. Its `r:id` must be an external hyperlink relationship.
  - A picture's `r:embed` must be an image part.
  - Drawing ids (`wp:docPr/@id`) are unique positive numbers.
- **Styles.** Every paragraph, character and table style used is defined. Style ids are unique, and every base style (`w:basedOn`) exists.
- **Numbering.** Every `w:numId` used is defined, and every numbering instance has its abstract definition. `numId` and `abstractNumId` values are unique, and levels are 0–8.
- **Bookmarks.**
  - Ids are unique, and every start has an end that comes after it.
  - Names follow Word's rules (a letter first) and are unique ignoring case.
  - Every internal hyperlink (`w:anchor`) targets an existing bookmark.
- **Fields.**
  - Every complex field is balanced: `begin`, an optional `separate`, then `end`, and it has a code.
  - Every `REF`, `PAGEREF` and `NOTEREF` field, complex or `w:fldSimple`, targets an existing bookmark (ignoring case, as Word does).
  - A `SEQ` name follows Word's naming rules, and `STYLEREF` names a heading level 1–9 or a quoted style.
- **Tables.**
  - Every table has a grid, and every row covers exactly the grid's columns (`w:gridSpan` counted).
  - A vertical merge continues only below a merged cell.
  - Every cell ends with a paragraph.

`tests/test_check.py` builds a deliberately broken package for each of these checks.

## Compatibility (Stage 4.6)

Microsoft Word and LibreOffice were checked on the integration corpus and the stage samples. Results and differences are in [phase4-test-report.md](phase4-test-report.md); known gaps are in [limitations.md](limitations.md).

## Stages

| Stage | Work | Native node types | Status |
|---|---|---|---|
| 4.1 | Package foundation, contract, validation, determinism | — (text fallback for all) | Done |
| 4.2 | Styles and paragraphs | `Paragraph`, `Heading`, `TextRun`, `Break`, `Placeholder`, metadata | Done |
| 4.3 | Numbering and lists | `List`, `ListItem` (`numbering.xml`, `w:numPr`), custom item labels, description lists | Done |
| 4.4 | Tables and images | `Table`, `Row`, `Cell` (`w:tbl`, spans, header rows, widths), `Figure`, `Image` (`word/media`, DrawingML inline), captions | Done |
| 4.5 | Bookmarks and hyperlinks | `Anchor`, `CrossReference`, `Citation`, `Hyperlink`, bookmarks on headings, captions, equations, theorems, bibliography entries, containers; checker extensions | Done |
| 4.6 | Integration and compatibility | `Theorem`, `Bibliography`, `CodeBlock`, `Quote`, `Container`, equation numbers, footnote texts; integration corpus; Word and LibreOffice checks | Done |
| 5.1 | Dynamic heading numbering | heading styles linked to one outline list in `numbering.xml` | Done |
| 5.2–5.4 | Dynamic figure, table, equation and theorem numbers | `SEQ` and `STYLEREF` fields; theorem counters from `\newtheorem` | Done |
| 5.5 | Dynamic cross-references | `REF` fields; checker for field codes and targets | Done |
| 5.6 | Bibliography and citations | `.bib` files, `SEQ Bib` entry numbers, `REF` citation numbers | Done |
