# The element map

The element map says where every element of the document model (the IR, [ir.md](ir.md)) is in the LaTeX PDF. Phase 7 uses it to decide, element by element, what can be rebuilt as native Word content and what needs an image ([ADR 0004](decisions/0004-fidelity-goal.md)).

```
tejtex build main.tex --map map.json     # all data, for programs
tejtex build main.tex --map map.md       # a readable report
```

Making the map never fails the build: if it cannot be made, TejTeX warns and writes the PDF and the DOCX as usual.

## Elements

| Kind | What it is |
|---|---|
| `title`, `author`, `date`, `abstract` | The title block |
| `heading` | `\section` … `\subparagraph`, `\chapter` |
| `paragraph` | A paragraph of the document model (Pandoc joins text around a display equation into one paragraph, and `\newpage` does not end one) |
| `list`, `list-item` | Lists and their items; the item label (`1.`, `•`, `(a)`) belongs to the item |
| `theorem` | `\newtheorem` environments; the head (`Theorem 2.1 (Title).`) belongs to the theorem, the body is its paragraphs |
| `math` | Inline mathematics |
| `equation`, `equation-number` | A display equation (one element for `equation`, `align`, `\[ \]`, …) and each of its numbers |
| `citation`, `reference`, `footnote-mark` | `\cite`, `\ref`/`\eqref`/…, and the mark of a footnote in the text |
| `footnote` | The text of a footnote at the foot of the page |
| `table`, `cell`, `caption` | A table (its box includes its rules), each cell, and the caption |
| `figure`, `image` | A figure and each included image |
| `tikz` | A TikZ, PGF or similar picture |
| `placeholder` | Anything else the converter does not support (for example `\tableofcontents`) |
| `code` | `verbatim` |
| `bibliography`, `bib-entry` | The bibliography and its entries |

For every element the map records: `kind`, `name`, `parent`, `src` (source file and lines), `boxes` (page and rectangle in points from the top-left corner, one box per column or page the element occupies), `order` (position in the PDF's reading order), `status`, `confidence`, `same`, `note`, `expected` (the text in the document model), `found` (the text in the PDF), `style` (the Word style the element is written with, for blocks), `font` and `size` (the PDF font and size of most of its own text), `first` and `last` (the baselines of its first and last line, in points from the top of the page) `own` (the box of the first line of its own text, without its children's: the "Abstract" label of an abstract) and `first_font` and `first_size` (font and size of its first word: an author block's name). Phase 7.3 measures the Word styles from `style`, `font` and `size`; 7.4 places the title block with `first`, `last` and `own`.

## How elements are found

Three sources are combined:

1. **The PDF's glyphs** (`pdftext`): every character with its position, font and size, grouped into lines in reading order, two-column pages included (the columns of every page are measured from LaTeX, which also works for REVTeX, whose class sets its columns without LaTeX's two-column mode). A page that LaTeX reports with one column in a two-column document (REVTeX's balanced last page) is read in two when its glyphs show the other pages' gutter: no line crosses it, and the right-hand lines start at the second column. Punctuation that hangs into the gutter (`microtype` protrusion, ACM) does not join the two columns.
2. **The text of the document model.** Its words are matched with the words in the PDF (`difflib` on word sequences, then local searches for what was not matched, e.g. table cells read in a different order or authors set side by side). Elements without text of their own (mathematics, citations, references, footnote marks) take the glyphs between the matched text before and after them. Adjacent ones are told apart by the SyncTeX positions of mathematics, by the punctuation between them, or by the source lines of the display equations.
3. **SyncTeX** (`synctex`): the source line behind every placed box. It gives the source location of each element, confirms the text match, and gives the boxes of things that are not text: the exact frame of a display equation, the outer box of a TikZ picture, and the line box of an `\includegraphics` (which identifies the image in the PDF).

Images come from the PDF's image objects, table rules and the strokes of drawings from its vector graphics.

**Boxes.** An element gets one box per line first; boxes that touch are joined, unless the joined box would cover text of another element. So a paragraph after a run-in heading (`\paragraph`, REVTeX's fourth-level heads) has one box for the rest of its first line and one for its other lines, and never covers the heading.

**Source lines.** Where SyncTeX places text typed elsewhere (`\title` and `\author` are typeset at `\maketitle`), the source line that SyncTeX gives does not contain the element's words. The map then searches the source files for the line that contains them (or the few adjacent lines, for an `\author` typed over several lines) and reports it, with the note "typed at main.tex:5, typeset at main.tex:9". Table cells are checked against SyncTeX's own line only (`tabularx` typesets all its cells at `\end{tabularx}`); if that line does not hold the cell's text, the table's lines above it are searched for the one line that does. If no single line contains the text (a heading the class generates, such as "References", or a cell value that occurs on two rows), no source is given and confidence is `medium`.

## Status, confidence and text

**Status** is about the position only:

- `mapped`: the element's place is known. For text: the first and last words and at least 80% of the words were found (if not all, `same` is `no` and the note says how many words differ). For mathematics and marks: found between matched neighbours (or on the same line as its neighbour).
- `partial`: only part of the element, or only its outer box, was located: fewer words, an uncertain end, a TikZ picture (outer box only), an unsupported construct (only the place of its PDF output), a figure or table with parts that are not mapped.
- `missing`: not located. Nothing is guessed.
- `empty`: an empty table cell. It has no position and none is invented.

**Confidence**: `high` means two independent sources agree (the PDF text and SyncTeX, or a SyncTeX box for a non-text element); `medium` means one source (for example without SyncTeX data); `low` means inferred from the neighbouring text only.

**Text matches** (`same`): whether the PDF shows the text of the document model. `no` is a conversion difference, not a position problem: REVTeX and IEEE number sections `I.`, `II.`, the document model `1`, `2`; subfigure references read `2b` in the PDF and `4` in the model; an author-year citation; a bibliography entry formatted differently. These are the differences Phase 7 must resolve.

## Report

`--map map.md` writes a summary per kind (elements, mapped with high and medium confidence, partial, missing, empty, text differs), then one row per element (page, reading order, confidence, status, text matches, note, source), then the PDF text that no element accounts for (page furniture such as running heads and page numbers is counted separately).

## Known limits

- Inside a TikZ picture only the outer box is mapped; text and shapes inside are counted, not located one by one. Without SyncTeX the box comes from the text between the picture's neighbours, or the picture is missing.
- Constructs the document model does not contain cannot be mapped: REVTeX affiliations and `\email`, ACM affiliations and CCS concepts, publisher front matter (graphical abstracts, highlights), material Pandoc drops. Their PDF text is listed as not attributed. (IEEE author blocks were in this list; they are now converted.)
- A page that LaTeX reports with one column is read in two only on the glyph evidence above; a one-column page of a two-column document that holds only a wide table whose cells avoid the gutter would be read in two columns (its cells are still matched, in a different order).
- When the document model is wrong (a `table*` that Pandoc does not parse, subfigures read as figures), the map reports what it can find of the wrong elements as partial; it does not repair the model.
- Several display equations without text between them are told apart by their SyncTeX source lines; without SyncTeX across a page break they are reported missing.
- An inline element at the start of a paragraph after a float, or several inline elements without text or punctuation between them, may be located only together; the others then say "shares its place with element N".
- Text that occurs in the PDF but not in the model (a running head, a class-generated "Keywords:") is reported, not assigned.
