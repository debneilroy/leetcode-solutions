# leetcode-solutions

LeetCode problems and solutions, one folder per problem under `Easy/`,
`Medium/`, `Hard/` and `Unknown/`. Each folder has a `README.md` (statement) and
`solution.py`. These folders and `index.html` are generated and pushed by a
sync tool (see README.md), so don't hand-edit them.

`print/` is hand-made and not touched by the sync tool. It holds a printable
practice-book PDF and the scripts that build and verify it. See
`print/README.md`. Rebuild with `python3 print/fetch_images.py .
print/problems.txt` (new pictures only), then `python3 print/make.py .
<scratch_dir> print/problems.txt print/leetcode-practice-book-15.pdf`.

Change log: CHANGELOG.md (newest first).

## Current state

- `print/`, CLAUDE.md and CHANGELOG.md were committed and pushed to main on
  2026-12-04 (commit "Add printable practice book (print/)"). The book is 228
  pages, built from the repo as of origin/main d156864, and verified against
  it.
- Left uncommitted on purpose, since they predate this work: `.DS_Store`
  modified, `Easy/.DS_Store` deleted, `longest-problems.md` untracked. That
  file wrongly calls Mouse and Cheese in 489 a stray "bleed"; it is a
  deliberate variant.
- The sync tool keeps updating problem files. After pulling, rerun
  `fetch_images.py` and `make.py`. The PDF is rewritten only if every check
  passes.
- Open: the solutions' correctness was never checked, only that the PDF
  copies them exactly.
