# Document-model gaps found by the corpus

Tracked list of what the Word output is missing or gets wrong, measured on the twelve corpus papers on 2026-12-01 (Windows, TeX Live 2026). Each item has an ID; its status changes when a phase closes it, and the corpus must show the change.

**How it was made.** `python scripts/gap_check.py > gaps.json` builds every paper, makes the element map and then, for every piece of PDF body text that no element of the document model accounts for, asks SyncTeX which source line produced it and names the LaTeX command or environment on that line. It also lists every unsupported construct (`[TejTeX: \x is not supported]` placeholders) and every element the map reports as partial or missing. Each finding was then checked in the PDF, the source and the DOCX and sorted into one of these categories:

| Category | Meaning | Who fixes it |
|---|---|---|
| **A. Missing content** | Printed in the PDF, absent from the document model, so absent from the DOCX | Converter (Phases 7–10) |
| **B. Wrong content** | In the DOCX but not in the PDF, or different from it | Converter |
| **C. Unsupported construct** | In the DOCX only as a visible placeholder | Converter, or image fallback (Phase 10) |
| **D. Model built wrongly** | The content is there, but its structure is wrong (a table read as a paragraph) | Converter |
| **E. Positioning** | Element and PDF text both exist; the element map cannot place it exactly | Element map, not a content gap |
| **F. Text differences** | Same content, different numbering or formatting | Converter |

## Body text not attributed to any element

| Paper | Unattributed body glyphs | Main causes |
|---|---|---|
| math-article, tikz-figures, xelatex-unicode, lualatex-twocol, ieee-conference | 0 | — |
| report-structure | 9 | A05 ("Appendix A" label) |
| elsevier-article | 42 | A04 (front-matter titles) |
| ieee-journal | 33 | A05, A12 |
| custom-packages | 56 | A08, A09, A10 |
| twocol-tables | 76 | D01 |
| aps-revtex | 2039 | A01 (391), A06 (888), A07 (93), B04 (about 600), E |
| acm-sigconf | 2755 | A02/A03 (1222 + 62), B04 (1401), A06, A11 |

Almost all of it is missing or different **content** (A, B, D). Positioning problems (E) account for a few dozen glyphs per paper.

## The list

| ID | Cat. | Construct | Papers | What the PDF shows | What the DOCX has now | Phase | Status |
|---|---|---|---|---|---|---|---|
| A01 | A, C | REVTeX title block: `\affiliation` (4), `\altaffiliation`, `\email`, `\homepage`, `\collaboration` (2), `\preprint` | aps-revtex | institutions under the authors, "(MUSO Collaboration)", the author footnotes (also at…, e-mail, homepage), preprint numbers | 10 placeholders; 391 glyphs missing | 7.4 | closed in 7.4.2, checked in Word: affiliations, "and", collaborations, author and title notes as footnotes, date; `\preprint` dropped (not printed in reprint mode) |
| A02 | A, C | ACM title block: `\affiliation` (8, with `\institution`, `\city`, `\country`), `\email` (6), `\orcid`, `\authornote` | acm-sigconf | institutions, places and e-mails under each author; "Both authors contributed equally" | 16 placeholders; most of 1222 glyphs at `\maketitle` missing | 7.4 | closed in 7.4.2, checked in Word: institutions, places, e-mails in acmart's order, `\authornote` as a footnote; open: the `\authornotemark` on the second author |
| A03 | A, B, C | ACM front matter: `\ccsdesc` (4), `\keywords`, `\received` (3), the copyright and permission block, conference line, ISBN/DOI, "ACM Reference Format", teaser figure caption | acm-sigconf | "CCS Concepts: • …", "Keywords: …", the permission block and footnote area on page 1, "Received 20 February 2007; …" on the last page | placeholders; permission block, ISBN/DOI, teaser caption and received line missing | 7.4 | partly closed in 7.4.2, checked in Word: CCS Concepts, Keywords, teaser as a figure; open: ACM Reference Format, permission block, conference line, ISBN/DOI, `\received` |
| A04 | A, C | Elsevier front matter: `graphicalabstract`, `highlights`, `keyword` environments, the "Abstract" label, `\affiliation` | elsevier-article | "Graphical Abstract", "Highlights", "Keywords:", "Abstract" headings; affiliation | the contents are there, their titles are not; affiliation is a placeholder | 7.4 | closed in 7.6, checked in Word: the Graphical Abstract and the Highlights come first, each on its own page, then the abstract page, as in the PDF (every element on the PDF's page: same page 3.2 → 100%); 7.4.2: titles, affiliation fields |
| A05 | A, F | Titles a class prints for an environment or section: REVTeX `acknowledgments` ("ACKNOWLEDGMENTS"), acmart `acks` ("Acknowledgments"), report `\appendix` ("Appendix A"), IEEEtran `\appendices` ("APPENDIX A"), article `abstract` ("Abstract", a centred label, or a section heading in two-column documents; found in 7.3) | aps-revtex, acm-sigconf, report-structure, ieee-journal, math-article, twocol-tables | the title | missing, or a plain numbered heading ("4") | 7.4 | abstract labels closed in 7.4.1, acknowledgments (REVTeX, acmart) in 7.4.2, checked in Word; appendix labels open (with F01) |
| A06 | A | Float captions and floats the model loses: REVTeX table captions ("TABLE I. …", `table` and `table*`), REVTeX `video` float, acmart `table*` caption | aps-revtex, acm-sigconf | the caption text and the float | caption missing (888 glyphs in REVTeX) | 9 | open |
| A07 | A, C | Table notes: `\footnotemark` in a `tabular`, `\footnotetext` after it | aps-revtex | marks a–e in the cells and the notes under the table | placeholders; 93 glyphs missing | 9 | open: `\footnotemark[n]` and `\footnotetext[n]` are still placeholders; since 7.5 (checked in Word) a REVTeX `\footnote` in a table is a Word footnote lettered a, b, … and restarted for each table, as REVTeX numbers its table notes, but at the foot of the page instead of under the table |
| A08 | A, C | Algorithms: `algorithmic` (`\While`, `\If`, `\EndWhile`, `\EndIf`, `\State`), line numbers | custom-packages | the numbered pseudocode | `\While`, `\If` placeholders; "end while", "end if", "return" and the numbers missing | 10 (native list if it can be made faithful) | open |
| A09 | A | `lstlisting` caption and line numbers | custom-packages | "Listing 1: Timing one merge." and line numbers | missing | 9 | open |
| A10 | A | `siunitx` units (`\SI{…}{\gibi\byte}`) | custom-packages | "GiB" | the unit is dropped | 9 | open |
| A11 | B | Characters typed with `\char` (`{\char'134}author`) | acm-sigconf | "\author", "\table" | "’134author", "’134table": Pandoc does not read `\char` | 9 | open |
| A12 | A | `IEEEbiography` photo box | ieee-journal | "PLACE PHOTO HERE" | missing | 10 | open |
| A13 | C | `\tableofcontents` | report-structure | the table of contents | placeholder (should become a Word TOC field) | 9 | open |
| A14 | C | `\markboth` and running heads | ieee-journal (and every class with heads) | running heads | placeholder in the body | 7.5 | closed in 7.5, checked in Word: the IEEE journal head with the page number at the right margin; REVTeX page numbers at the top right from page 2; acmart running heads on even and odd pages and none on page 1; article and report page numbers centred in the footer (report: none on the first page) |
| A15 | C | `\IEEEPARstart` (drop cap) | ieee-journal | a two-line initial | placeholder inside the first paragraph | 7.4 | closed in 7.4.2 as the plain word ("This demo …", checked in Word); the two-line drop cap itself is not reproduced |
| A16 | C | `\onlinecite` (5), `\pageref` | aps-revtex | citation numbers without brackets, a page number | placeholders | 9 | open |
| A17 | C | `\multicolumn` in a table head | twocol-tables, aps-revtex | spanning header cells | placeholders | 9 | open |
| A18 | C | acmart `\Description` (figure alt text, not printed) | acm-sigconf | nothing | placeholder text; should become the image's alt text | 9 | open |
| A19 | A | `\maketitle` without `\date` (found in 7.5) | the 7.5 footnote check document | the build date under the authors | no date line | 7.6 | open |
| B01 | B | `\date{\today}` | aps-revtex (any paper that prints `\today`) | "(Dated: December 1, 2026)": the day LaTeX ran | "1970-01-01": Pandoc runs sandboxed without a clock | 7.4 | closed: date fixed in 7.4.1, "(Dated: December 1, 2026)" in 7.4.2, checked in Word |
| B02 | B | acmart `CCSXML` environment (prints nothing) | acm-sigconf | nothing | the raw XML (`<ccs2012> <concept> …`) as a paragraph | 7.4 | closed in 7.4.2: `CCSXML` dropped, no XML text in the Word output |
| B03 | B | Every placeholder of category C | all with placeholders | the construct's output | the visible text `[TejTeX: \x is not supported]` | 7–10; none may remain after Phase 10 | open |
| B04 | B, F | Bibliography text: TejTeX formats entries from the `.bib` file, the PDF uses the BibTeX style's `.bbl` | aps-revtex, acm-sigconf, custom-packages | entries in apsrev / ACM-Reference-Format style; REVTeX prints no "References" heading | own formatting; 10 REVTeX and 17 ACM entries only partly match; an extra "References" heading in REVTeX | 9 | open |
| B05 | B | `\footnote` in an article `tabular` (found in 7.5) | the 7.5 footnote check document | the mark only; LaTeX drops the note's text | the mark and a footnote with the text | – | by design: the DOCX keeps the author's text |
| C01 | C | Mathematics, inline and display, written as its TeX source (planned for Phase 8) | math-article, elsevier-article, xelatex-unicode, lualatex-twocol, custom-packages, aps-revtex, acm-sigconf, twocol-tables | typeset formulas | TeX source text, wider and taller than the formula: 8.3% of the corpus's body text, REVTeX equations 330 pt and math-article's paragraphs 307 pt too tall | 8 | closed in Phase 8, checked in Word: all 126 formulas are Office Math, equation numbers are fields inside the equations and update in Word |
| D01 | D | `table*` with `tabularx`, `X` columns and a `\multicolumn` head | twocol-tables | an 8-column table | cells missing, `$\times$` lost | 9 | open |
| D02 | D | REVTeX tables with `d` (dcolumn) and `r`/`c` column types | aps-revtex | tables | read as paragraphs that contain the column specification and `&` | 9 | open |
| D03 | D | Table cells holding only mathematics | aps-revtex | `r_c`, `r_0`, `\kappa r_0` in the head | cell text not found in the PDF; probably the model's cells are shifted | 9 | open |
| D04 | D | Subfigures | tikz-figures | one figure with sub-captions | separate figures | 9 | open |
| D05 | D | Run-in headings (`\paragraph`, REVTeX's fourth level) (found in 7.6) | aps-revtex | the heading and its text on one line | two paragraphs, one line more | 9 | open |
| E01 | E | Display equations whose neighbouring text is only partly matched | elsevier-article (6), aps-revtex (3) | equations | mapped as partial | map | open |
| E02 | E | Inline mathematics with no text between its neighbours (`$\times$` in a cell, maths in table heads) | twocol-tables, aps-revtex | maths | missing in the map | map | open |
| E03 | E | Footnote marks next to each other or in the title block | ieee-journal, aps-revtex | † ‡ | "shares its place with" another element | map | open |
| E04 | E | Elements surrounded by placeholders (ACM teaser image, `\Description`) | acm-sigconf | the image | not located | after A03 | open |
| E05 | E | TikZ pictures: outer box only, by design | tikz-figures | drawings | partial | 10 | by design |
| E06 | E | Paragraph set around an IEEE drop cap (found in 7.4.2) | ieee-journal | the first paragraph | in the DOCX, but the element map does not locate it (166 glyphs reported missing) | map | open |
| F01 | F | Section numbering styles (I., A., 1)), appendix letters, subfigure references (2b), author-year citations, equation numbers of `subequations` (2a) | IEEE, REVTeX, ACM, custom-packages | the class's numbering | the document model's numbers | 7, 8, 9 | open; the equation part is a known limitation after Phase 8 (Kiran, 3 Dec); checked in Word in Phase 8: the `subequations` equations are native but have no letters, `\eqref` to them shows (??), and `\tag{2.6$'$}` keeps its TeX (2.6$'$) |
| F02 | F | Footnotes (found in 7.3) | twocol-tables, report-structure, lualatex-twocol (every paper with `\footnote`) | the note at the foot of the page that refers to it | `[1] text` paragraphs at the end of the document; should be native Word footnotes | 7.5 | closed in 7.5, checked in Word: native Word footnotes at the foot of the page that refers to them in twocol-tables (∗, 1–3), lualatex-twocol, aps-revtex (∗ † ‡ § on page 1, table notes a, b), acm-sigconf, ieee-journal (unmarked, as IEEEtran prints its `\thanks`) and a check document with title, author, body, table-cell and link notes; Word numbers them and renumbers them after edits. Open parts: F03–F05; report-structure's notes are on other pages because its pages differ (7.6) |
| F03 | F | REVTeX `reprint` puts body footnotes into the bibliography (`footinbib`) (found in 7.5) | aps-revtex | a citation-style mark and the note as bibliography entry 7 | a Word footnote numbered 1 at the page foot | 9 | open |
| F04 | F | Footnote rule and first symbol (found in 7.5) | every paper with footnotes | a rule 0.4 of the column wide (article); "∗" (U+2217) | Word's separator of about 2 in; "*" (Times New Roman, Palatino and Arial have no U+2217) | 7.6 | open |
| F05 | F | Page-number restarts and unnumbered pages (found in 7.5) | report-structure (title page), elsevier-article (front-matter pages) | the title page without a number, numbering that restarts | one page numbering for the document; the first page without a number when the PDF's first page has none | 7.6 | partly closed in 7.6, checked in Word: the report's title page and abstract page are pages of their own and Elsevier's front-matter pages come first; open: numbering restarts and unnumbered pages other than the first (Word prints 2 on the report's abstract page, LaTeX nothing) |
| F06 | F | Line breaks of paragraphs that are not locked (found in 7.6) | math-article, custom-packages, xelatex-unicode, lualatex-twocol and every paper with inline mathematics | the PDF's lines | Word's own breaks in paragraphs with inline mathematics or placeholders (TeX source is wider than the formula), in paragraphs the map matches below 95% (TejTeX's bibliography text, B04), in table cells, the title block and code | 8, 9 | partly closed in Phase 8, checked in Word: paragraphs with inline mathematics are locked (math-article, xelatex-unicode, lualatex-twocol: same line text 10–48% → 45–92%); open for placeholders, partly matched paragraphs, table cells, the title block and code |
| F07 | F | Column and page breaks in two-column layouts (found in 7.6) | twocol-tables, lualatex-twocol, IEEE, REVTeX, ACM | the PDF's columns | Word's: lines are locked, columns are not, because Word keeps floats at their anchors; forced column breaks left near-empty columns (REVTeX 7 → 13 pages, ACM 6 → 11 in the first 7.6 run). one note of twocol-tables follows its reference to page 2 and two of aps-revtex's notes are no longer on the PDF's page | 9 | open |
| F08 | F | Height of display equations (found in Phase 8) | xelatex-unicode, lualatex-twocol, aps-revtex, math-article | LaTeX's display height | Cambria Math: 5–8 pt taller with fractions and large operators (xelatex-unicode +7.9 pt, lualatex-twocol +5.4 and +5.2 pt), shorter elsewhere (aps-revtex −47 pt over 8 equations, math-article −19 pt over 7); the *Equation* style's space is one median for every equation | – | open; known limitation after Phase 8 (Kiran, 3 Dec), not a blocker |

## How to update this list

Run `python scripts/gap_check.py` on the corpus after a change, compare with the table above, and change the status of the items that are closed (`closed in <commit>`). New findings get the next free ID in their category.
