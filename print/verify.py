#!/usr/bin/env python3
"""Check that a built practice-book PDF matches the repository text exactly.

Usage: verify.py <repo_root> <build_dir> <problems.txt>

For every problem it rebuilds the expected text straight from the repo's
README.md and solution.py, extracts the printed text from the PDF pages of
that problem in content-stream order (dropping running headers, page
numbers and code line numbers),
and compares the two character by character, ignoring only whitespace.
Line breaks and indentation can't be compared from a PDF, so it also checks
that the code fed to LaTeX is byte-identical to solution.py (line for line,
indentation included).

Normalisations applied to BOTH sides: whitespace removed; '*' and '`' removed
(markdown markup, and the README has some broken emphasis marks); the
documented emoji substitutions (build.EMOJI_MAP) applied to the source;
markdown bullets/links/escapes resolved. The '↪' wrap marker and '■' list
bullets are removed from the PDF side only.
"""
import html
import json
import os
import re
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build import clean  # emoji map + tab expansion only

HEADER_MAX_Y = 42.0      # running header sits above this (pt from top)
FOOTER_MIN_Y = 800.0     # page number sits below this
LINENO_MAX_H = 7.6       # code line numbers are 6pt; code text is ~7.9pt tall


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("*", "").replace("`", "")
    return re.sub(r"\s+", "", s)


def pdf_words(pdf, first, last):
    xml = subprocess.run(["pdftotext", "-raw", "-bbox", "-f", str(first), "-l", str(last), pdf, "-"],
                         capture_output=True, text=True, check=True).stdout
    xml = re.sub(r"<!DOCTYPE[^>]*>", "", xml)
    xml = xml.replace('xmlns="http://www.w3.org/1999/xhtml"', "")
    root = ET.fromstring(xml)
    out = []
    for page in root.iter("page"):
        for w in page.iter("word"):
            y0, y1 = float(w.get("yMin")), float(w.get("yMax"))
            t = w.text or ""
            if y1 < HEADER_MAX_Y or y0 > FOOTER_MIN_Y:
                continue
            if t.isdigit() and (y1 - y0) < LINENO_MAX_H:
                continue
            out.append(t)
    return out


def md_strip(lines):
    out = []
    for ln in lines:
        s = ln.strip()
        if s.startswith("```") or s == "---":
            continue
        s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)            # pictures (counted separately)
        s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)        # links -> text
        s = re.sub(r"^[-+] ", "", s)                           # bullet markers
        s = re.sub(r"\\([\\`*_{}\[\]()#+\-.!<>|~^])", r"\1", s)  # md escapes
        # HTML entities are decoded by markdown except inside `code spans`
        bits = s.split("`")
        s = "`".join(html.unescape(x) if i % 2 == 0 else x for i, x in enumerate(bits))
        out.append(s)
    return "\n".join(out)


def sections(readme):
    lines = readme.splitlines()
    secs, cur = {}, None
    for ln in lines:
        m = re.match(r"##\s+(.*)", ln)
        if m:
            cur = m.group(1).strip()
            secs[cur] = []
        elif cur:
            secs[cur].append(ln)
    return lines, secs


def expected_text(pdir, headings):
    readme = clean(open(os.path.join(pdir, "README.md"), encoding="utf-8").read())
    lines, secs = sections(readme)
    title = re.match(r"#\s+(.*)", lines[0]).group(1)
    meta = {}
    for ln in lines[1:12]:
        m = re.match(r"\*\*(Difficulty|Tags|Accepted):\*\*\s*(.*)", ln.strip())
        if m:
            meta[m.group(1)] = m.group(2).replace("●", "")
    url = re.search(r"Problem link:\s*(\S+?)\*?$", readme, re.M).group(1)
    parts = [title, "Difficulty:", meta.get("Difficulty", ""), "Tags:", meta.get("Tags", "")]
    if meta.get("Accepted"):
        parts += ["Accepted:", meta["Accepted"]]
    parts += ["Link:", url, "Problem", md_strip(secs.get("Problem", []))]
    sim = [l for l in secs.get("Similar Problems", []) if l.strip() and l.strip() != "---"]
    if sim:
        parts += ["Similar Problems", md_strip(sim)]
    parts.append("Solution")
    code = clean(open(os.path.join(pdir, "solution.py"), encoding="utf-8").read()).splitlines()
    # insert the printed variant headings (labels added by the build) before their line
    heads = {h["line"]: h["text"] for h in headings}
    for i, ln in enumerate(code, 1):
        if i in heads:
            parts.append(heads[i])
        parts.append(ln)
    return "\n".join(parts)


def first_diffs(a, b, n=5, ctx=40):
    sm = SequenceMatcher(None, a, b, autojunk=False)
    out = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op != "equal":
            out.append("%s  expected[%d]: ...%s[[%s]]%s...\n        pdf[%d]:      ...%s[[%s]]%s..." % (
                op, i1, a[max(0, i1 - ctx):i1], a[i1:i2], a[i2:i2 + ctx],
                j1, b[max(0, j1 - ctx):j1], b[j1:j2], b[j2:j2 + ctx]))
            if len(out) >= n:
                break
    return out


def main(repo, bdir, plist):
    dirs = [l.strip() for l in open(plist) if l.strip()]
    pdf = os.path.join(bdir, "book.pdf")
    manifest = json.load(open(os.path.join(bdir, "manifest.json")))
    npages = int(re.search(r"Pages:\s+(\d+)", subprocess.run(
        ["pdfinfo", pdf], capture_output=True, text=True).stdout).group(1))
    aux = open(os.path.join(bdir, "book.aux"), encoding="utf-8").read()
    pages = dict(re.findall(r"\\newlabel\{(prob:[^}]*)\}\{\{[^}]*\}\{(\d+)\}", aux))
    starts = [int(pages[manifest[d]["label"]]) for d in dirs]
    ok_all = True
    for k, d in enumerate(dirs):
        pdir = os.path.join(repo, d)
        first = starts[k]
        last = starts[k + 1] - 1 if k + 1 < len(dirs) else npages
        words = pdf_words(pdf, first, last)
        got = norm(" ".join(words)).replace("↪", "").replace("■", "")
        exp = norm(expected_text(pdir, manifest[d]["headings"]))
        # whitespace check: code given to LaTeX == solution.py line for line
        src = clean(open(os.path.join(pdir, "solution.py"), encoding="utf-8").read()).splitlines()
        fed = []
        for fn in manifest[d]["chunks"]:
            txt = open(os.path.join(bdir, fn), encoding="utf-8").read()
            # undo the build's escape wrapping of characters above U+00FF
            txt = re.sub(r"\(\*@(.)@\*\)", r"\1", txt, flags=re.S)
            fed += txt.splitlines()
        code_ok = (fed == src)
        # pictures: as many printed in this problem's pages as the README has
        want_img = len(re.findall(r"!\[[^\]]*\]\([^)]*\)", open(os.path.join(pdir, "README.md"), encoding="utf-8").read()))
        lst = subprocess.run(["pdfimages", "-list", "-f", str(first), "-l", str(last), pdf],
                             capture_output=True, text=True, check=True).stdout.splitlines()[2:]
        got_img = sum(1 for l in lst if l.split()[2] == "image")
        img_ok = (got_img == want_img)
        if not img_ok:
            print("    pictures: README has %d, PDF pages have %d" % (want_img, got_img))
        code_ok = code_ok and img_ok
        ok = (got == exp) and code_ok
        ok_all &= ok
        print("%-55s pages %3d-%3d  chars %6d  text %s  code-lines %s  pictures %d/%d" % (
            d, first, last, len(exp), "MATCH" if got == exp else "DIFF ",
            "IDENTICAL" if fed == src else "DIFFER", got_img, want_img))
        if got != exp:
            for line in first_diffs(exp, got):
                print("   ", line)
    print("ALL MATCH" if ok_all else "MISMATCHES FOUND")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
