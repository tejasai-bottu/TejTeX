# Phase 8 test report — native Word equations

Date: 3 December 2026. Word 16.0, all twelve corpus papers. Compared with the 7.6 baseline in [corpus/fidelity/7.6-word.json](../corpus/fidelity/7.6-word.json), which is unchanged. The Phase 8 results are kept in [corpus/fidelity/8-word.json](../corpus/fidelity/8-word.json).

The order of measurement was agreed before the work started: keep 7.6 as the baseline, add paragraph-height measures for paragraphs with inline mathematics and for display equations and take them on the 7.6 code, then build native equations and measure their effect on line locking, page placement and the visual difference across the whole corpus, and report editability last.

## What was built

- **Native equations** (`tejtex.maths`). After the document model is built, every formula (inline and display) is sent to Pandoc in one JSON document and converted to Word's Office Math (OMML); the result is kept on the formula and written into the paragraph. Pandoc's maths reader (texmath) does not know the old font switches `{\bf x}`, `{\cal M}`, `{\rm d}` or REVTeX's `\alt`, `\agt`, `\openone`; these are rewritten to `\mathbf{x}`, `\mathcal{M}`, `\lesssim`, `\gtrsim`, `\mathbb{1}` for the conversion only. A formula Pandoc still cannot read stays TeX source, with a warning that counts them. All 126 formulas of the corpus convert.
- **Display equations** are paragraphs of their own in the new *Equation* style (centred); the text after an equation continues in a new paragraph without first-line indent.
- **Equation numbers** are inside the equation, as Word's own equation numbers: the equation is an equation array with `m:maxDist`, a numbered row ends with `#` and the number in parentheses, and Word sets it right-aligned. The number is a `SEQ Equation` field (with a `STYLEREF` field for `(2.1)`) in a bookmark, so `\eqref` fields and Word's renumbering work as before. Every numbered row of `align` or `eqnarray` has its own number; `eqnarray`, which Pandoc writes as a matrix, becomes an equation array with an alignment mark before the relation. Checked in Word: *Update Field* on REVTeX gives the same numbers 1–10 and the same references (Eq. (2), Eqs. (8), (9) and (10)). A TeX comment in an equation no longer hides a row's number: elsarticle's template writes `\nonumber` after the first row and again in a comment after `\\`, which TejTeX read as a `\nonumber` on the second row too, so its equation (4) had no number since Phase 5 (found in the Word output).
- **Spacing.** The *Equation* style's space above and below is the median visible gap between display equations (mapped or partly mapped) and the nearest text line above and below them in the PDF. A heading after an equation keeps the larger of the two spaces, as LaTeX's `\addvspace` does, not their sum; a heading's own space above is measured from an equation above it anywhere in the column, not only where the two boxes overlap.
- **Locking with mathematics.** Paragraphs with inline formulas are now locked: a line may also end just before a formula, and lines containing a formula are not condensed. In one-column layouts a page break the PDF has just before or just after a display equation is kept (*Page break before* on the equation or on the text after it). A paragraph whose words the map found out of order is no longer locked (see below).
- **One-line titles** that are wider in the Word font than in the PDF are condensed like locked lines.
- **Harness.** New table per paper: paragraphs with inline mathematics and display equations that are within half a line of the PDF's height, their total extra height in Word, and the share of locked paragraphs. *TeX source* is counted per formula (it was per document: one native formula made every formula count as native).

## Before: the 7.6 code with the new measures

The 7.6 code measured with the Phase 8 harness reproduces `7.6-word.json` exactly (visual difference of all twelve papers identical). Its height measures are the left side of the next table.

## Paragraph height (7.6 → 8)

A paragraph or equation has the *same height* when Word's is within half a line of the PDF's. *Extra height* is Word minus PDF, summed over the paper.

| Paper | Paragraphs with inline maths: same height | Extra height | Display equations: same height | Extra height | Paragraphs locked |
|---|---|---|---|---|---|
| math-article | 0% → 71.4% of 7 | +306.8 → −18.4 pt | 28.6% → 71.4% of 7 | +131.3 → −18.6 pt | 12.5 → 100% |
| twocol-tables | 100% → 100% of 1 | 0.0 → 0.0 pt | – | – | 85.7 → 100% |
| custom-packages | 33.3% → 66.7% of 3 | −120.5 → −104.9 pt | – | – | 25.0 → 75.0% |
| xelatex-unicode | 100% → 50.0% of 2 | −3.0 → +8.2 pt | 0% → 0% of 1 | +15.9 → +7.9 pt | 33.3 → 100% |
| lualatex-twocol | 75.0% → 75.0% of 4 | −8.9 → +10.8 pt | 0% → 100% of 2 | −5.0 → +10.6 pt | 0 → 100% |
| elsevier-article | 100% → 100% of 1 | 0.0 → 0.0 pt | – | – | – |
| aps-revtex | 50.0% → 100% of 2 | +11.6 → +3.5 pt | 0% → 25.0% of 8 | +329.8 → −47.3 pt | 88.3 → 90.0% |
| acm-sigconf | 0% → 100% of 1 | +10.9 → 0.0 pt | 33.3% → 66.7% of 3 | −8.7 → −4.3 pt | 98.5 → 100% |

tikz-figures, report-structure and the two IEEE papers have no mathematics; all their paragraphs were and are locked.

The largest errors of 7.6 are gone: REVTeX's display equations were 330 pt too tall in total and math-article's paragraphs with inline mathematics 307 pt. What remains is smaller and has two signs. Word's display equations in Cambria Math are 5–8 pt taller than LaTeX's when they hold a fraction or a large operator (xelatex-unicode +7.9 pt, lualatex-twocol +5.4 and +5.2 pt, within half a line in lualatex), and shorter elsewhere (REVTeX −47 pt over 8 equations, math-article −19 pt over 7); new gap F08. custom-packages' −105 pt is the paragraph holding the algorithm placeholders (A08), not mathematics.

## Lines, pages and visual difference (7.6 → 8)

| Paper | Pages PDF/DOCX | Visual difference | Same lines | Same line text | Same page | In place | Left aligned |
|---|---|---|---|---|---|---|---|
| math-article | 2/2 → 2 | 77.5 → 48.4% | 30.0 → 60.0% | 10.2 → 44.9% | 73.9 → 100% | 0.0 → 39.1% | 47.8 → 60.9% |
| twocol-tables | 2/2 → 2 | 77.0 → 76.4% | 94.4 → 94.4% | 71.4 → 75.0% | 76.8 → 79.3% | 4.9 → 15.9% | 28.0 → 28.0% |
| tikz-figures | 2/1 → 1 | 80.6 → 80.2% | 72.7 → 72.7% | 53.3 → 53.3% | 92.3 → 92.3% | 23.1 → 30.8% | 53.8 → 61.5% |
| report-structure | 8/7 → 7 | 80.9 → 80.9% | 97.4 → 97.4% | 73.1 → 73.1% | 4.8 → 4.8% | 1.6 → 1.6% | 57.1 → 57.1% |
| custom-packages | 2/2 → 2 | 54.7 → 55.4% | 88.9 → 94.4% | 13.5 → 21.6% | 100 → 100% | 21.7 → 26.1% | 56.5 → 60.9% |
| xelatex-unicode | 1/1 → 1 | 40.6 → 33.0% | 100 → 83.3% | 41.7 → 83.3% | 100 → 100% | 55.6 → 77.8% | 77.8 → 100% |
| lualatex-twocol | 1/1 → 1 | 40.3 → 33.7% | 88.9 → 100% | 48.0 → 92.0% | 100 → 100% | 23.3 → 26.7% | 40.0 → 43.3% |
| ieee-conference | 1/1 → 1 | 34.5 → 34.5% | 100 → 100% | 59.1 → 59.1% | 100 → 100% | 5.3 → 5.3% | 31.6 → 31.6% |
| ieee-journal | 1/1 → 1 | 42.3 → 42.3% | 95.8 → 95.8% | 63.6 → 63.6% | 100 → 100% | 31.0 → 31.0% | 48.3 → 48.3% |
| elsevier-article | 4/4 → 4 | 85.9 → 83.4% | 100 → 100% | 46.2 → 80.8% | 100 → 100% | 0.0 → 0.0% | 45.2 → 45.2% |
| aps-revtex | 7/8 → 7 | 53.2 → 48.9% | 74.8 → 76.3% | 34.8 → 37.7% | 51.7 → 48.7% | 3.4 → 4.2% | 25.3 → 18.9% |
| acm-sigconf | 6/6 → 6 | 43.7 → 42.6% | 85.9 → 88.3% | 55.4 → 57.5% | 75.7 → 76.2% | 0.5 → 0.0% | 50.0 → 52.3% |
| mean | | 59.3 → 55.0% | 85.7 → 88.6% | 47.5 → 61.8% | 81.3 → 83.4% | 14.2 → 21.5% | 46.8 → 50.7% |

Same size is unchanged (96.0 → 95.9%). Footnotes at foot: twocol-tables 3 → 4 of 4, REVTeX 7 → 8 of 10.

## Reading the results, paper by paper

- **math-article** (77.5 → 48.4%): the paper Phase 8 changes most. Its paragraphs were not locked in 7.6 because the TeX source of the formulas is much wider than the formulas; now every paragraph is locked (12.5 → 100%), the lines match (same line text 10.2 → 44.9%), every element is on the PDF's page and 39% are in place (0 before). Getting there needed three corrections that the first runs exposed (below): page breaks at display equations, the title on one line, and heading spacing after equations.
- **xelatex-unicode** (40.6 → 33.0%) and **lualatex-twocol** (40.3 → 33.7%): lines with inline formulas are now Word lines word for word (same line text 41.7 → 83.3% and 48.0 → 92.0%). In xelatex-unicode one of the six measured paragraphs is now one line taller (same lines 100 → 83.3%): the paragraph around equation (1), whose fraction is 7.9 pt taller in Cambria Math (F08). In lualatex-twocol both display equations are within half a line, but each is about 5 pt taller, which the paragraphs with inline maths add up to +10.8 pt.
- **aps-revtex** (53.2 → 48.9%, 8 → 7 pages): the eighth page of 7.6 is gone, and the display equations are no longer the largest error (+330 → −47 pt). But fewer elements are on the PDF's page (51.7 → 48.7%) and fewer are left-aligned with it (25.3 → 18.9%). With the equations their real height, REVTeX's columns no longer carry the extra height that partly offset what Word does differently in the columns: the tables read as paragraphs (D02), run-in headings on a line of their own (D05) and floats kept at their anchors (F07). Without column locking the content shifts between columns, and the per-page differences move with it (page 5: 52.9 → 42.3%, page 6: 53.5 → 61.4%). The first native run, in which six REVTeX formulas were still TeX source (`{\bf p}`, `{\cal M}`, `\alt`), scored 42.3%; that figure came partly from the wrong equation heights and is not kept as a target.
- **elsevier-article** (85.9 → 83.4%, same line text 46.2 → 80.8%, same page 100%): the lines are right much more often and pages 3 and 4 are closer to the PDF (78.4 → 76.8%, 92.1 → 83.8%). Two steps were needed. In the first native run, without page breaks at display equations, the native equations were so much shorter than the TeX source that the last `eqnarray*` and the appendix moved up to page 3 (same page 100 → 54.8%); the PDF's page break before that equation is now kept. And Elsevier's equations are all only partly mapped (E01), so the *Equation* style got no spacing from them and Word set them without space between; partly mapped equations now count for the spacing (sixth run). What remains on page 4 is the floats: LaTeX puts the table and the figure above the last equation, Word below it where they are anchored (F07), and the figure is a placeholder because its image file is missing.
- **custom-packages** (54.7 → 55.4%): more lines match (same lines 88.9 → 94.4%, same line text 13.5 → 21.6%) and more elements are in place (21.7 → 26.1%), but page 1 is 1.4 points more different. The page is dominated by the algorithm, which is still a placeholder 105 pt shorter than the PDF's (A08), so everything below it is higher in Word in both runs; the measures do not separate a maths effect.
- **twocol-tables** (77.0 → 76.4%), **tikz-figures** (80.6 → 80.2%), **acm-sigconf** (43.7 → 42.6%): small gains; the one-line title (twocol-tables, tikz-figures) and the native formulas in ACM's paragraphs.
- **report-structure** and the **IEEE** papers: no mathematics, unchanged.

## Editability (after the layout results)

Share of the PDF's body text that is native Word content in the DOCX, as mathematics written as TeX source, not converted (placeholders) or missing:

| Paper | Native 7.6 → 8 | TeX source 7.6 → 8 | Not converted | Missing |
|---|---|---|---|---|
| math-article | 58.7 → 100% | 41.3 → 0% | 0.0% | 0.0% |
| twocol-tables | 91.2 → 91.3% | 0.1 → 0% | 5.2% | 3.5% |
| tikz-figures | 84.1 → 84.1% | 0% | 15.9% | 0.0% |
| report-structure | 82.2 → 82.2% | 0% | 17.4% | 0.4% |
| custom-packages | 85.6 → 94.2% | 8.6 → 0% | 1.9% | 3.9% |
| xelatex-unicode | 88.7 → 100% | 11.3 → 0% | 0.0% | 0.0% |
| lualatex-twocol | 88.9 → 100% | 11.1 → 0% | 0.0% | 0.0% |
| ieee-conference | 100 → 100% | 0% | 0.0% | 0.0% |
| ieee-journal | 84.2 → 84.2% | 0% | 0.0% | 15.8% |
| elsevier-article | 75.8 → 99.0% | 23.2 → 0% | 0.0% | 1.0% |
| aps-revtex | 89.6 → 92.8% | 3.2 → 0% | 0.1% | 7.1% |
| acm-sigconf | 90.0 → 90.2% | 0.2 → 0% | 1.3% | 8.5% |
| mean | 84.9 → 93.2% | 8.3 → 0% | 3.5% | 3.3% |

No formula of the corpus is TeX source any more; what is not native is the placeholders (TikZ, algorithms, the table of contents; Phases 9–10) and text the model does not have (A-gaps). Every equation opens in Word's equation editor; numbers and references stay fields.

## How the results were reached (seven Word runs)

1. **n1** — native formulas and numbers. REVTeX 7 pages, math-article 77.5 → 70.5%. Six REVTeX formulas were still TeX source: texmath does not know `{\bf …}`, `{\cal …}`, `\alt`, `\agt`, `\openone`. The harness still showed 0% TeX source because it counted per document. Elsevier's same page dropped 100 → 54.8%.
2. **n2** — the rewrite of old font switches and REVTeX symbols (all 126 formulas native), *TeX source* per formula, page breaks at display equations, and the guard against out-of-order matches. Elsevier's same page back to 100%. math-article got a third page (81.2%): Word's page 1 was taller than the PDF's, and the PDF's page break after the Lemma pushed the rest of the page to a new one.
3. **n3** — the cause of the taller page 1, part one: the heading after Definition 1.1's equation had 57 pt of space in Word against 15 pt in the PDF. Its space above was measured from the paragraph text above the centred equation (the boxes do not overlap), and Word added the equation's space below to it. Both fixed. lualatex-twocol 44.2 → 34.3%; math-article still had three pages.
4. **n4** — part two: the title wrapped into two lines in Word (461 pt in Cambria against 444 pt in the PDF, 17 pt taller; found in 7.3: Computer Modern's 17 pt optical size is narrower than Cambria scaled up). A one-line title is now condensed (0.3 pt per character here). math-article 48.4%, 2 pages, every element on the PDF's page. The page break was kept throughout; it was the extra height that was removed.
5. **n5** — `eqnarray` rows. Pandoc writes `eqnarray` as a matrix, so both numbers of REVTeX's (1) and (2), and (8)–(10), were set together; each row is now a row of the equation array with its own number (REVTeX equations same height 12.5 → 25%).
6. **n6** — equation spacing from partly mapped equations (Elsevier 86.3 → 83.5%).
7. **n7** — comments in equations (Elsevier's equation (4); Elsevier 83.5 → 83.4%, same line text 76.9 → 80.8%). The results above are this run.

**Out-of-order matches.** A test paragraph that repeats the same sentence around formulas showed that the element map can pair the words after a formula with a later copy of the sentence; the paragraph then got line breaks in the wrong places. A paragraph whose matched words are not in increasing order in the PDF is now left to Word. On the five papers that build in the Linux workspace this applies to 3 of twocol-tables' 79 blocks and to none in the other four.

## Checked in the Word output

- math-article: two pages as in the PDF; the title on one line; equations (1)–(4) with their numbers at the right margin, the `align` of Theorem 2.1 with (2) and (3) on its rows, the `cases` of Lemma 2.2, the matrix of page 2; page 1 ends after the Lemma's equation and page 2 starts with "In matrix form", as in the PDF.
- aps-revtex: (1) and (2) on their own rows, (3) for the long one-line equation, (4) and (5) on the second rows of their `eqnarray`, (8), (9), (10) on three rows; "Note the open one in Eq. (2)" and "They turn out to be Eqs. (8), (9), and (10)" are `REF` fields; after *Update Field* Word shows the same numbers and references.
- lualatex-twocol: the locked lines read as in the PDF ("We draw k items from a stream of unknown length n / so that every subset of size k is equally likely. Reser- / voir sampling does this in one pass and O(k) memory."), with k, n and O(k) as equations; the display with ∏ and (1).
- elsevier-article: page 3 ends with the equations (1)–(3) and the unnumbered `align*` and `eqnarray*` before the page break; page 4 starts with the last `eqnarray*`, then the table, the figure (placeholder), the appendix and the references; the PDF has the table and the figure above that equation.
- Word test documents (`review/8`): fields inside an equation's number work only with the equation array's `m:maxDist`; without it Word did not set the `#` number.

## What remains open

- **F08** (new): display equations in Cambria Math are up to 8 pt taller (fractions, large operators) or shorter than LaTeX's; per-equation height is not corrected.
- **F01**: `subequations` (REVTeX's (6a), (6b)) have no letters, and `\eqref` to them shows "(??)"; `\tag` keeps TeX in its text (REVTeX "(2.6$'$)").
- **F07**: two-column layouts lock lines but not columns; REVTeX's same page and left alignment fell because the equations no longer offset other errors in the columns.
- **Details seen in Word**: `\operatorname*{arg\,min}_{…}` has its limit as a subscript, not below; `\underbrace` labels are set small without the brace's full width; the space below some display equations is smaller than LaTeX's (median spacing for every equation).
- Inline formulas are not condensed: a locked line with a formula that is wider in Word than in the PDF may wrap.

## Tests

- `tests/test_maths.py` (9, new): inline and display formulas become OMML with real Pandoc; old font switches and REVTeX symbols convert, an unknown command stays TeX with a warning; a failing Pandoc leaves TeX source; numbered equations are native with `SEQ` fields, bookmark and `m:maxDist`; every row of an equation array gets its number; `eqnarray` matrix rows become equation-array rows; inline OMML stays in its paragraph; a heading after an equation keeps the larger space; a comment does not hide an equation number.
- `tests/test_lock.py` (+1, 8): page breaks before and after display equations in one column; the native-maths test now checks that every locked line equals the PDF's line.
- `tests/test_typeset.py` (+3): equation spacing from the visible gaps; a heading's space counts a centred equation above it (one and two columns); a one-line title too wide for Word is condensed, a two-line one is not.
- `tests/test_fidelity.py` (+1): paragraph heights and locked share.
- `tests/test_full.py`: the deterministic-output test builds with mathematics.
- `tests/test_fields.py`: equation numbers carry the row index.

| Run | Result |
|---|---|
| Linux (Python 3.10, TeX Live 2022) | 655 passed, 8 skipped |
| Windows 11 laptop (Python 3.14, TeX Live 2026, Word 16.0) | 660 passed, 3 skipped (symlinks; `tejtex.exe` blocked by Smart App Control), 27 min |
| GitHub Actions run 47152550572, commit `f26976d` (Ubuntu and Windows, Python 3.10 and 3.12) | 4/4 jobs green |

## Phase 8 closed

Kiran, 3 December 2026: Phase 8 met its objectives and is closed. The results support the main hypothesis: native equations remove excess height and improve layout fidelity (visual difference 59.3 → 55.0%, same line text 47.5 → 61.8%, same page 81.3 → 83.4%, in place 14.2 → 21.5%, native text 84.9 → 93.2%). The strongest evidence is REVTeX's return from 8 pages to 7, with the equations' excess height going from +330 pt to −47 pt: TeX-source mathematics was a cause of the 7.6 pagination regression. All 126 formulas are native, equation numbering and `eqnarray` rows are handled, paragraphs with mathematics are locked, the Word output was checked with fields updated, and CI passed.

- F08 (display-equation heights) and F01 (`subequations` letters, `\tag` with mathematics) are known limitations, tracked in GAPS, not blockers.
- 0% TeX source shows that every formula became a native Word equation, not that every equation is semantically right; correctness still rests on visual and content checks (the details listed under *What remains open* were found that way).
- [corpus/fidelity/7.6-word.json](../corpus/fidelity/7.6-word.json) stays as it is; [corpus/fidelity/8-word.json](../corpus/fidelity/8-word.json) is the Phase 8 result and the baseline for Phase 9.
- Next, Phase 9, floats and complex structures, in this order: floats at the PDF's position; REVTeX tables read as paragraphs (D02); run-in headings (D05); subfigures (D04); `table*` (D01); two-column page locking (F07) only once float placement is stable.
