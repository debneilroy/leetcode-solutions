# Changelog

Newest first. Times are IST.

## 2026-12-04 21:31 IST: Claude Code (this Mac), session e43bdfe7-67bc-4f0a-8145-753efd0b0a49, commit "Add printable practice book (print/)"

- Added `print/`, a printable practice book. The PDF
  `leetcode-practice-book-15.pdf` is 228 pages (114 sheets) and holds 15
  problems, each with its README statement, pictures and full
  `solution.py`. Also added the scripts that build, check and fetch
  pictures, and a README. Added this CHANGELOG.md and a root CLAUDE.md.
- Since the first draft: renamed the PDF and retitled it "15 Problems". Long
  or empty variant headings got short labels (`SHORT_TITLES`, matched on
  heading text). Fixed a wrong contents page. Pulled 289 sync commits, which
  changed most of the 15 problems, and rebuilt. Added picture support: 14
  pictures, 11 files, downloaded into `print/images/`.
- Tested:
  - `verify.py` passes for all 15 problems. Text matches character by
    character, the code is line-identical, and every picture is counted in
    place.
  - Negative tests were caught: a statement typo, a code typo, an indent
    change, and a picture removed.
  - An independent reviewer agent checked the first build with its own
    method and found no text differences.
  - All 228 pages of the final build were viewed at 55 dpi, and the picture
    pages at 60 dpi.
- Not tested:
  - A real print, including the hairline seams on box-drawing rows.
  - The changes after the review (labels, pictures, the post-pull rebuild)
    were checked by script and by viewing pages, not by a second independent
    reviewer.
  - The solutions' correctness.

<!-- Detailed pre-commit entries for this commit were rolled up into the entry above. -->
