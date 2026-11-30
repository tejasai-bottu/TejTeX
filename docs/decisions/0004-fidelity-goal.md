# 0004 — Primary goal: maximum editability with zero visual change

Status: accepted (30 November 2026). Replaces the Milestone 1 principle "semantic structure, not visual reproduction; Word owns layout".

## Goal

From unchanged LaTeX source, TejTeX produces two outputs:

1. **PDF** — the paper exactly as the user's LaTeX toolchain builds it today.
2. **DOCX** — a downloadable Word document that looks as close as possible to that PDF and in which as much content as technically possible stays native and editable.

## Requirements

1. **Maximum editability.** Text, headings, paragraphs, equations, tables, citations, references and other elements are native Word elements wherever technically possible.
2. **Zero visual change.** The DOCX preserves the PDF's appearance as closely as possible: fonts, spacing, alignment, margins, columns, positioning and formatting.
3. **Image fallback.** An element that cannot be reproduced accurately as native Word content is rendered from the PDF as a high-quality image (vector where possible) and placed at its original position.
4. **Selective conversion.** Hybrid output: images only for the elements that need them. Whole pages are never converted to images when their elements can stay editable.
5. **Unchanged LaTeX workflow.** Users write LaTeX exactly as today. Existing sources, commands, packages, engines and build settings work without modification.

Priority: maximum visual fidelity while preserving editability, with no change to the user's source or workflow.

## Decisions

- **The PDF is the ground truth.** TejTeX runs the user's own build (`latexmk`, respecting `.latexmkrc` and `%!TEX` lines) and measures the result. Layout values come from that build, not from guesses about classes and packages.
- **No source changes.** Measurement uses code injected around the user's document at build time (a probe loaded before `\documentclass`), SyncTeX, the `.aux`/`.log` files and the PDF itself. The `.tex` files are never edited.
- **Two models.** The semantic IR (Phase 3) keeps owning meaning. A new layout model owns measured appearance: page geometry, columns, fonts, spacing and the position of every element on every page. The backend combines both.
- **Per-element choice: native or image.** Every element is written natively by default. It becomes an image only when (a) TejTeX cannot represent it (TikZ, unknown environments, unsupported packages) or (b) the fidelity check shows the native version differs from the PDF beyond a threshold. The image keeps the TeX source as alt text and the element keeps its bookmark, so references to it still work.
- **Fidelity is measured, not assumed.** The DOCX is rendered back to PDF (Word on Windows, LibreOffice on Linux) and compared with the LaTeX PDF per page and per element.
- **Line and page breaks.** Word cannot reproduce TeX's line breaking and float placement by itself. By default TejTeX locks lines and pages to the PDF (TeX's break points, floats anchored at their measured positions); text stays editable. A `--reflow` option leaves breaking to Word for heavier editing.

## Consequences

- PDF output is part of TejTeX; a working LaTeX installation becomes a requirement.
- The roadmap is reordered: see [roadmap.md](../roadmap.md). The former Phase 6 (renderer, limits, security) is split into the new phases.
- Success is measured by two numbers per document: visual difference from the PDF and the share of content that stays native and editable.
- Fonts: the DOCX must use the PDF's fonts (Latin Modern and others), embedded where their licence allows; this needs checking in Word because Word embeds TrueType outlines more reliably than CFF-based OpenType.
