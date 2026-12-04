#!/usr/bin/env python3
"""Download the pictures the listed problems' READMEs link to, into print/images/.

Usage: fetch_images.py <repo_root> <problems.txt>
Only https://assets.leetcode.com/ links are fetched; files already present are
skipped. Run it again after the sync tool adds pictures to a README.
"""
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = re.compile(r"!\[[^\]]*\]\((https://assets\.leetcode\.com/[^)\s]+)\)")


def main(repo, plist):
    os.makedirs(os.path.join(HERE, "images"), exist_ok=True)
    for d in [l.strip() for l in open(plist) if l.strip()]:
        text = open(os.path.join(repo, d, "README.md"), encoding="utf-8").read()
        for url in IMG.findall(text):
            path = os.path.join(HERE, "images", os.path.basename(url))
            if os.path.exists(path):
                continue
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=30).read()
            if not (data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff"):
                sys.exit("not a PNG/JPEG: " + url)
            open(path, "wb").write(data)
            print("saved", path)


if __name__ == "__main__":
    main(*sys.argv[1:3])
