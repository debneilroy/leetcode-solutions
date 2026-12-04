#!/usr/bin/env python3
"""Build a printable LaTeX book of LeetCode problems (statement + solution.py).

Normally run through make.py (build + compile + page-break fix + verify).
Direct use: build.py <repo_root> <out_dir> <problem_dir> [<problem_dir> ...]
Problem dirs are relative to repo_root, e.g. Hard/0489-Robot-Room-Cleaner.
Writes <out_dir>/book.tex, per-problem code chunks and manifest.json (used by
verify.py); compile with `tectonic book.tex` inside <out_dir>.
Content is reproduced as written; the only substitutions are colour emoji that
no print font has (see EMOJI_MAP) and tab expansion.
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys

EMOJI_MAP = {
    "\u2705": "\u2714",      # ✅ -> ✔
    "\u274C": "\u2718",      # ❌ -> ✘
    "\U0001F7E1": "\u25CF",  # 🟡 -> ●
    "\U0001F7E2": "\u25CF",  # 🟢 -> ●
    "\U0001F534": "\u25CF",  # 🔴 -> ●
    "\U0001F535": "\u25CF",  # 🔵 -> ●
    "\U0001F538": "\u25C6",  # 🔸 -> ◆
    "\U0001F4DE": "\u260E",  # 📞 -> ☎
    "\U0001F519": "\u2190",  # 🔙 -> ←
    "\U0001F9E0": "*",       # 🧠 -> *
    "\u23F1": "*",           # ⏱ -> *
    "\uFE0F": "",            # emoji variation selector (invisible)
}
KEYCAP = re.compile("([0-9#*])\uFE0F?\u20E3")  # 1️⃣ -> (1)

# A variant heading: "# ... Variant ..." at column 0 (one '#', one space),
# preceded by a blank line. Comment lines that merely start with "Variant"
# inside an explanation are listed in NOT_HEADINGS.
VARIANT_RE = re.compile(r"^# ((?:Rare |Dominoes )?Variant\b.*)$")
NOT_HEADINGS = (
    "# Variant (Mathematical):",                       # 0339 worked example
    "# Variant:  value \u00d7 own_depth",              # 0339 formula line
)


def clean(text):
    text = KEYCAP.sub(r"(\1)", text)
    for k, v in EMOJI_MAP.items():
        text = text.replace(k, v)
    return text.expandtabs(4)


# listings cannot place characters above U+00FF correctly under XeTeX: it moves
# them in front of the letters/digits they touch ("4→2→1" prints "→→421").
# Each such character is therefore handed to LaTeX through listings' escape
# mechanism (escapeinside, delimiters below), which typesets it in place.
# The delimiters never occur in the repository's files (checked by the build).
ESC_OPEN, ESC_CLOSE = "(*@", "@*)"


def lst_protect(text):
    if ESC_OPEN in text or ESC_CLOSE in text:
        raise SystemExit("escape delimiter found in source text")
    return "".join(ESC_OPEN + c + ESC_CLOSE if ord(c) > 0xFF else c for c in text)


def tex_escape(s):
    rep = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$",
           "&": r"\&", "#": r"\#", "^": r"\^{}", "_": r"\_", "%": r"\%",
           "~": r"\textasciitilde{}"}
    return "".join(rep.get(c, c) for c in s)


# Characters pandoc would rewrite into TeX shorthand (--- `` '' etc.), which
# no longer turn back into the real character once TeX ligatures are off.
# They are swapped for private-use placeholders around the pandoc call.
PANDOC_SHIELD = ["\u2014", "\u2013", "\u201C", "\u201D", "\u2018", "\u2019", "\u2026", "\u00A0"]


def md_to_latex(md):
    for k, ch in enumerate(PANDOC_SHIELD):
        md = md.replace(ch, chr(0xE000 + k))
    fmt = ("markdown-tex_math_dollars-raw_tex-raw_html-superscript-subscript"
           "-smart-implicit_figures+raw_attribute")
    out = subprocess.run(["pandoc", "-f", fmt, "-t", "latex", "--wrap=preserve"],
                         input=md, capture_output=True, text=True, check=True)
    tex = out.stdout
    for k, ch in enumerate(PANDOC_SHIELD):
        tex = tex.replace(chr(0xE000 + k), ch)
    return tex


def readme_parts(path):
    raw = clean(open(path, encoding="utf-8").read())
    lines = raw.splitlines()
    meta = {"title": "", "difficulty": "", "tags": "", "accepted": "", "url": ""}
    m = re.match(r"#\s+(.*)", lines[0])
    meta["title"] = m.group(1).strip() if m else os.path.basename(os.path.dirname(path))
    for ln in lines[1:12]:
        for key, label in (("difficulty", "Difficulty"), ("tags", "Tags"), ("accepted", "Accepted")):
            mm = re.match(r"\*\*%s:\*\*\s*(.*)" % label, ln.strip())
            if mm:
                meta[key] = mm.group(1).strip()
    mu = re.search(r"Problem link:\s*(\S+?)\*?$", raw, re.M)
    if mu:
        meta["url"] = mu.group(1)
    meta["difficulty"] = meta["difficulty"].replace("\u25CF", "").strip()

    # split into ## sections
    sections, cur, buf = {}, None, []
    for ln in lines:
        mm = re.match(r"##\s+(.*)", ln)
        if mm:
            if cur:
                sections[cur] = buf
            cur, buf = mm.group(1).strip(), []
        elif cur:
            buf.append(ln)
    if cur:
        sections[cur] = buf
    return meta, sections


LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+\S")
# A README picture on a line of its own: ![alt](https://.../name.png)
IMAGE_LINE = re.compile(r"^\s*!\[[^\]]*\]\(([^)\s]+)\)\s*$")
IMAGE_ANY = re.compile(r"!\[[^\]]*\]\([^)]*\)")
# pictures are downloaded once into print/images/ (see fetch_images.py)
IMAGES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")


def image_file(url):
    name = os.path.basename(url.split("?")[0])
    path = os.path.join(IMAGES_DIR, name)
    if not os.path.isfile(path):
        raise SystemExit("missing picture %s for %s: run print/fetch_images.py" % (path, url))
    return name


def statement_md(body_lines):
    """Prepare the Problem section: whitespace-only lines -> blank, fenced
    blocks -> raw LaTeX listings (keeping **bold**), 'Example N:' in bold."""
    out, i = [], 0
    while i < len(body_lines):
        ln = body_lines[i]
        if ln.strip().startswith("```"):
            j = i + 1
            block = []
            while j < len(body_lines) and not body_lines[j].strip().startswith("```"):
                block.append(body_lines[j])
                j += 1
            while block and not block[0].strip():
                block.pop(0)
            while block and not block[-1].strip():
                block.pop()
            out += ["", "```{=latex}", r"\begin{lstlisting}[style=example]"]
            out += [lst_protect(x) for x in block]
            out += [r"\end{lstlisting}", "```", ""]
            i = j + 1
            continue
        mi = IMAGE_LINE.match(ln)
        if mi:
            out += ["", "```{=latex}",
                    r"\begin{center}\includegraphics[width=0.6\linewidth,height=4.5cm,"
                    r"keepaspectratio]{images/%s}\end{center}" % image_file(mi.group(1)),
                    "```", ""]
            i += 1
            continue
        if IMAGE_ANY.search(ln):
            raise SystemExit("picture inside a line of text is not supported: " + ln)
        # HTML entities (e.g. &ldquo;) are decoded here, outside `code spans`,
        # exactly as markdown would, so the shielded characters survive pandoc
        if "&" in ln:
            bits = ln.split("`")
            ln = "`".join(html.unescape(x) if i % 2 == 0 else x for i, x in enumerate(bits))
        if not ln.strip():
            # drop blank lines between two list items (keeps lists compact)
            prev = next((x for x in reversed(out) if x.strip()), "")
            nxt = next((x for x in body_lines[i + 1:] if x.strip()), "")
            if LIST_ITEM.match(prev) and LIST_ITEM.match(nxt):
                i += 1
                continue
            out.append("")
        elif re.match(r"^\s*Example \d+:\s*$", ln):
            out.append("**" + ln.strip() + "**")
        else:
            out.append(ln)
        i += 1
    while out and out[-1].strip() in ("", "---"):
        out.pop()
    return "\n".join(out) + "\n"


def split_solution(code_lines):
    """Return [(title or None, first_line_no, [lines])], split at Variant headings."""
    chunks, start, title = [], 0, None
    for idx, ln in enumerate(code_lines):
        m = VARIANT_RE.match(ln)
        if m and any(ln.startswith(x) for x in NOT_HEADINGS):
            m = None
        if m and idx > 0 and not code_lines[idx - 1].strip():
            chunks.append((title, start + 1, code_lines[start:idx]))
            start, title = idx, m.group(1).strip()
    chunks.append((title, start + 1, code_lines[start:]))
    return [c for c in chunks if any(l.strip() for l in c[2])]


# Short labels for variant headings that are too long for one line in the
# contents and the heading, or that say nothing on their own. Keyed by
# (problem folder, start of the heading text), so the labels survive lines
# moving when the sync tool updates a file. The full original line is still
# printed as the first line of the code below the heading.
SHORT_TITLES = {
    ("Hard/0827-Making-A-Large-Island", "Variant : You are given an n \u00d7 m binary matrix grid. You can change"):
        "Variant: Flip 0s that don't touch other islands",
    ("Hard/0827-Making-A-Large-Island", "Variant: You are given an n \u00d7 m binary matrix grid. Find the size of the largest water"):
        "Variant: Largest water region not bordering land",
    ("Hard/0987-Vertical-Order-Traversal-of-a-Binary-Tree", "Variant 1 : Print the vertical order traversal"):
        "Variant 1: Print each column on its own line",
    ("Hard/0987-Vertical-Order-Traversal-of-a-Binary-Tree", "Variant : Return traversal as a single 1D list"):
        "Variant: Return a single 1D list (LeetCode 314)",
    ("Medium/0162-Find-Peak-Element", "Variant:"):          # the whole line is just "Variant:"
        "Variant: Follow-up questions",
    ("Medium/0236-Lowest-Common-Ancestor-of-a-Binary-Tree", "Variant 1 : Find LCA of N-ary tree"):
        "Variant 1: LCA of an N-ary tree",
    ("Medium/0560-Subarray-Sum-Equals-K", "Variant 1 : Return True if there exists at least one continuous subarray"):
        "Variant 1: Does any subarray sum to k? (True/False)",
    ("Medium/1650-Lowest-Common-Ancestor-of-a-Binary-Tree-III", "Variant 1 : Definition of node is different"):
        "Variant 1: Node value is a character or string",
    ("Easy/0303-Range-Sum-Query---Immutable", "Variant : Given an array of 1's and 0's"):
        "Variant: Count 1s in a subarray of a huge 0/1 array",
}


def short_label(d, title):
    """(key, label) for a heading: an exact match of the whole text wins,
    otherwise the longest matching start of the text."""
    best = None
    for (dd, start), label in SHORT_TITLES.items():
        if dd == d and (title == start or (len(start) > 12 and title.startswith(start))):
            if best is None or len(start) > len(best[0][1]):
                best = ((dd, start), label)
    return best or (None, None)


def short(s, n=78):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "\u2026"


def build(repo, outdir, dirs, break_before=()):
    """break_before: global indices (0-based, in book order) of variant headings
    that get a \\clearpage first (decided by make.py from the previous run)."""
    hcount = 0
    used_short = set()
    os.makedirs(os.path.join(outdir, "code"), exist_ok=True)
    if os.path.isdir(IMAGES_DIR):
        shutil.copytree(IMAGES_DIR, os.path.join(outdir, "images"), dirs_exist_ok=True)
    body, checklist, manifest = [], [], {}
    for d in dirs:
        pdir = os.path.join(repo, d)
        meta, sec = readme_parts(os.path.join(pdir, "README.md"))
        slug = re.sub(r"[^A-Za-z0-9]", "", d)
        label = "prob:" + slug
        title_tex = tex_escape(meta["title"])
        checklist.append((title_tex, meta["difficulty"], label))
        manifest[d] = {"label": label, "headings": [], "chunks": []}

        body.append(r"\clearpage")
        body.append(r"\problemstart{%s}{%s}{%s}{%s}{%s}{%s}" % (
            title_tex, tex_escape(meta["difficulty"]), tex_escape(meta["tags"]),
            tex_escape(meta["accepted"]), tex_escape(meta["url"]), label))
        if "Problem" in sec:
            body.append(r"\section*{Problem}")
            body.append(md_to_latex(statement_md(sec["Problem"])))
        if "Similar Problems" in sec and any(l.strip() for l in sec["Similar Problems"]):
            sim = [l for l in sec["Similar Problems"] if l.strip() and l.strip() != "---"]
            body.append(r"\section*{Similar Problems}")
            body.append(r"{\small " + md_to_latex("\n".join(sim) + "\n") + "}")

        code = clean(open(os.path.join(pdir, "solution.py"), encoding="utf-8").read())
        code_lines = code.splitlines()
        body.append(r"\section*{Solution}")
        body.append(r"\addcontentsline{toc}{subsection}{Solution}")
        for k, (vtitle, first, lines) in enumerate(split_solution(code_lines)):
            fn = "code/%s_%02d.py" % (slug, k)
            with open(os.path.join(outdir, fn), "w", encoding="utf-8") as f:
                f.write(lst_protect("\n".join(lines) + "\n"))
            manifest[d]["chunks"].append(fn)
            if vtitle:
                key, label = short_label(d, vtitle)
                if label:
                    used_short.add(key)
                else:
                    label = short(vtitle)
                    if label.endswith("\u2026"):
                        print("warning: heading cut off; add a SHORT_TITLES entry for",
                              (d, first), file=sys.stderr)
                manifest[d]["headings"].append({"line": first, "text": label})
                if hcount in break_before:
                    body.append(r"\clearpage")
                hcount += 1
                t = tex_escape(label)
                body.append(r"\variantheading{%s}" % t)
            body.append(r"\lstinputlisting[style=py,firstnumber=%d]{%s}" % (first, fn))

    # a SHORT_TITLES entry that matched nothing means the source moved: stop
    stale = [k for k in SHORT_TITLES if k[0] in dirs and k not in used_short]
    if stale:
        raise SystemExit("SHORT_TITLES entries no longer match a Variant line: %s" % stale)

    rows = []
    for i, (t, diff, label) in enumerate(checklist, 1):
        rows.append(r"%d & %s & %s & \pageref{%s} & $\square$ & $\square$ & $\square$ \\" % (
            i, t, tex_escape(diff), label))

    tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "preamble.tex"),
               encoding="utf-8").read()
    doc = tpl.replace("%%CHECKLIST%%", "\n".join(rows)).replace("%%BODY%%", "\n".join(body))
    with open(os.path.join(outdir, "book.tex"), "w", encoding="utf-8") as f:
        f.write(doc)
    with open(os.path.join(outdir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2], sys.argv[3:])
