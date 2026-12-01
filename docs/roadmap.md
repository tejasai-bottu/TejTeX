# Roadmap

Goal and requirements: [ADR 0004](decisions/0004-fidelity-goal.md). Phases 1–5 are complete (see [CHANGELOG.md](../CHANGELOG.md)). Phase 6: 6.1 (unified build) and 6.2 (build probe, layout model: [layout.md](layout.md)) complete ([phase6-test-report.md](phase6-test-report.md)); 6.3 element positions: 6.3 complete: 6.3.1 PDF text lines, 6.3.2 SyncTeX, 6.3.3 element map ([elements.md](elements.md)), validated on the [corpus](../corpus/README.md). Phase 7 is next.

| Phase | Name | Main work | Done when |
|---|---|---|---|
| 6 | Dual build and measurement | `tejtex build main.tex` runs the user's LaTeX build and the DOCX step; build probe (page size, margins, columns, font sizes, skips, fonts used); SyncTeX and PDF box extraction; layout model; map every IR element to its page and box | One command gives `main.pdf` and `main.docx`; every element has a measured box; no source file changed |
| 7 | Page and typography | Section properties (paper, margins, columns, column gap); headers, footers and page numbers; PDF fonts (embedded); sizes, leading, paragraph and heading spacing; justification and hyphenation; class style sheets (article, IEEEtran, acmart, llncs, elsarticle); title block, abstract, captions, theorem styles; line and page locking, `--reflow` | Text pages match the PDF page for page |
| 8 | Mathematics | Office Math (OMML) for inline and display math, numbers aligned like LaTeX; math in labels | Equations are native and pass the fidelity check, or fall back to images |
| 9 | Native structures at full fidelity | Native footnotes; table rules (booktabs, `\hline`, `|`), measured column widths, centring, caption position; figures and tables anchored at their PDF positions; list spacing; author-year citations | Tables, footnotes and floats match the PDF |
| 10 | Image fallback engine | Crop any element from the PDF as vector (EMF/SVG) with a 600 dpi PNG fallback; place it at its measured position; keep bookmark and alt text; used for TikZ, PDF/EPS/SVG figures, algorithms, unknown environments | No placeholders remain in the DOCX |
| 11 | Fidelity verification | Render DOCX to PDF (Word COM, LibreOffice); per-page and per-element comparison; automatic fallback to image above a threshold; fidelity report | Each compile reports visual difference and editability share |
| 12 | Benchmark and research | Corpus of real papers across common classes; metrics: visual difference, native share, compile time; comparison with Pandoc and PDF-to-Word converters | Results ready for the paper |
| 13 | Hardening and release | Resource and image limits, security suite, Windows/Linux packaging, documentation, 0.1.0 release | Public release |
