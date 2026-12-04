#!/usr/bin/env python3
"""Build, compile and check the practice book in one go.

Usage: make.py <repo_root> <build_dir> <problems.txt> <output.pdf>

1. build.py writes the LaTeX; tectonic compiles it.
2. Any variant heading that lands in the bottom 3cm of a page gets a
   \\clearpage before it, and the book is rebuilt (repeated until stable).
3. verify.py compares every problem's printed text with the repository.
The PDF is copied to <output.pdf> only if every check passes.
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build  # noqa: E402

PAGE_H, BOTTOM_MARGIN = 841.89, 1.6 * 72 / 2.54
LOW_ZONE = PAGE_H - BOTTOM_MARGIN - 3 * 72 / 2.54   # top of the bottom 3cm


def compile_pdf(bdir):
    r = subprocess.run(["tectonic", "-k", "--keep-logs", "book.tex"], cwd=bdir,
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("tectonic failed:\n" + r.stderr[-3000:])


def low_headings(bdir):
    """Indices of variant headings (bold 12pt 'Variant...' lines, in order) whose
    top is inside the bottom 3cm of the text area."""
    x = subprocess.run(["pdftotext", "-bbox", os.path.join(bdir, "book.pdf"), "-"],
                       capture_output=True, text=True, check=True).stdout
    found, k = [], 0
    for i, pg in enumerate(x.split("<page ")[1:], 1):
        for m in re.finditer(r'yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">(?:Variant|Dominoes|Rare)[^<]*<', pg):
            y0, y1 = float(m.group(1)), float(m.group(2))
            if y1 - y0 < 10.5 or i <= 2:      # body text / contents page
                continue
            if y0 > LOW_ZONE:
                found.append(k)
            k += 1
    return found, k


def main(repo, bdir, plist, out):
    dirs = [l.strip() for l in open(plist) if l.strip()]
    breaks = set()
    for _ in range(6):
        if os.path.isdir(bdir):
            shutil.rmtree(bdir)
        build.build(repo, bdir, dirs, breaks)
        compile_pdf(bdir)
        low, total = low_headings(bdir)
        nheads = sum(len(v["headings"]) for v in __import__("json").load(
            open(os.path.join(bdir, "manifest.json"))).values())
        if total != nheads:
            sys.exit("found %d headings in the PDF, expected %d" % (total, nheads))
        new = set(low) - breaks
        print("pass: %d headings, page breaks before %s" % (total, sorted(breaks | set(low))))
        if not new:
            break
        breaks |= new
    r = subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), repo, bdir, plist])
    if r.returncode != 0:
        sys.exit("verification FAILED; PDF not copied")
    shutil.copyfile(os.path.join(bdir, "book.pdf"), out)
    print("wrote", out)


if __name__ == "__main__":
    main(*sys.argv[1:5])
