# Printable practice book

`leetcode-practice-book-15.pdf` is an A4, double-sided practice book. It contains
the 15 hardest and longest problems in this repo, listed in `problems.txt`, in
book order. For each problem it prints the README problem statement (title,
difficulty, tags, examples, constraints, similar problems) and the whole
`solution.py` with every variant, exactly as written, including the README's
example pictures. It is 228 pages, or 114 sheets printed double-sided.

## Rebuilding it

```bash
python3 print/fetch_images.py . print/problems.txt   # only if READMEs gained pictures
python3 print/make.py . /tmp/practice-book print/problems.txt print/leetcode-practice-book-15.pdf
```

Run this from the repo root. It needs `pandoc`, `tectonic` and `pdftotext`
(poppler). The second argument is a scratch build folder. `make.py` runs these
steps:

1. `build.py` writes the LaTeX: a statement via pandoc, then the code via the
   LaTeX `listings` package. `tectonic` compiles it.
2. Any "Variant" heading that would land in the bottom 3 cm of a page gets a
   page break, and the book is rebuilt.
3. `verify.py` extracts the printed text of every problem from the PDF and
   compares it, character by character (ignoring whitespace), with the repo's
   README and `solution.py`. It also checks that the code given to LaTeX is
   byte-identical to `solution.py`, indentation included. The PDF is written
   only if every problem matches. It also checks that each problem's pages
   carry as many pictures as its README links to.

To print a different set of problems, make a new list file in the same format
(one `Difficulty/NNNN-Title` folder per line) and run `make.py` with it.

## What is not printed exactly as in the repo, and why

- **Colour emoji** have no printable font. They become plain symbols: ✅→✔,
  ❌→✘, 🟡🟢🔴🔵→●, 🔸→◆, 📞→☎, 🔙→←, 🧠/⏱→\*. In the Difficulty line the ●
  is dropped. See `EMOJI_MAP` in `build.py`.
- **Tabs** become 4 spaces.
- **Pictures** in the READMEs are hosted on leetcode.com. `fetch_images.py`
  downloads them once into `print/images/`, and the book prints them from
  there. The build stops if a picture is missing.
- **Markdown markup** (`**bold**`, `` `code` ``, `- ` bullets, links) is shown
  as formatting rather than as the raw symbols.
- **Bold labels.** `**Input:**`-style marks inside the README's example
  boxes print as bold "Input:" (as on LeetCode) instead of literal asterisks,
  and "Example N:" lines are printed in bold.
- **Variant headings and line numbers.** Bold headings repeat each
  `# Variant …` comment line so it appears in the contents. Headings too long
  for one line, or empty (162's bare "Variant:"), get a short label instead (`SHORT_TITLES` in `build.py`). The
  full line is still printed as the first code line under the heading. Line
  numbers match the real line numbers in `solution.py`.
- **Blank lines at chunk edges.** Blank lines directly before a `# Variant …`
  line and at the very end of a file are not printed, so the line numbers skip
  them there. No text is lost.
- **Known cosmetic quirk.** On screen, rows with box-drawing characters may
  show hairline seams in the grey code background. These are seams between the
  shaded strips the renderer draws for each line, not missing text.

These are problems in the source files, printed as they are:
- **Broken emphasis.** A few READMEs have broken `*` marks, e.g. in 339.

## Technical notes (why the code looks the way it does)

- **Symbols touching letters or digits.** The `listings` package places
  characters above U+00FF incorrectly when they touch letters or digits
  (`4→2→1` printed as `→→421`). `build.py` therefore passes each such
  character to LaTeX through listings' `escapeinside` delimiters `(*@ … @*)`.
  These delimiters never occur in the sources, and the build stops if they
  ever do.
- **Straight quotes and dashes.** TeX's font ligatures are turned off, so `"`,
  `'` and `--` print exactly as typed. Pandoc's TeX shorthand for — – “ ” ‘ ’ …
  is avoided by hiding those characters from pandoc behind placeholders.
- **Keeping headings with their code.** `\needspace` misjudges the remaining
  space right after a listing, so `make.py` checks heading positions in the
  compiled PDF instead.
