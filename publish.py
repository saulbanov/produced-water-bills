#!/usr/bin/env python3
"""Publish site/ to the gh-pages branch, only when the page content changed. Never forces.

Env: PWB_DATA, PWB_SITE, PWB_REPO_URL. The gh-pages clone lives in $PWB_DATA/gh-pages.
"""
import os, re, shutil, subprocess, sys

DATA = os.environ.get("PWB_DATA", os.path.expanduser("~/Documents/job-data/produced-water-bills"))
SITE = os.environ.get("PWB_SITE", os.path.join(DATA, "site"))
URL = os.environ.get("PWB_REPO_URL", "https://github.com/saulbanov/produced-water-bills.git")
CLONE = os.path.join(DATA, "gh-pages")
FILES = ["index.html", "produced-water-bills.pdf", ".nojekyll"]


def git(*a, check=True):
    return subprocess.run(["git", "-C", CLONE] + list(a), check=check, capture_output=True, text=True)


def content(path):
    if not os.path.exists(path):
        return None
    t = open(path, encoding="utf-8").read()
    t = re.sub(r"<!-- fh-provenance:.*?-->\n?", "", t)
    return re.sub(r'<meta name="fh-provenance"[^>]*>\n?', "", t)


def main():
    if not os.path.exists(os.path.join(SITE, "index.html")):
        print("SKIPPED — no built site at %s" % SITE)
        return 3
    if not os.path.isdir(os.path.join(CLONE, ".git")):
        os.makedirs(DATA, exist_ok=True)
        subprocess.run(["git", "clone", "-q", URL, CLONE], check=True)
    git("fetch", "-q", "origin")
    if git("rev-parse", "--verify", "-q", "origin/gh-pages", check=False).returncode == 0:
        git("checkout", "-q", "-B", "gh-pages", "origin/gh-pages")
    else:
        git("checkout", "-q", "--orphan", "gh-pages")
        git("rm", "-rf", "-q", ".", check=False)
    page_same = content(os.path.join(SITE, "index.html")) == content(os.path.join(CLONE, "index.html"))
    # Transcripts are fixed files; copy them and let git say whether any changed.
    src_t = os.path.join(SITE, "transcripts")
    if os.path.isdir(src_t):
        os.makedirs(os.path.join(CLONE, "transcripts"), exist_ok=True)
        for f in os.listdir(src_t):
            shutil.copy2(os.path.join(src_t, f), os.path.join(CLONE, "transcripts", f))
    transcripts_same = not git("status", "--porcelain", "--", "transcripts").stdout.strip()
    if page_same and transcripts_same:
        print("publish: page unchanged; nothing pushed")
        return 0
    for f in FILES:
        shutil.copy2(os.path.join(SITE, f), os.path.join(CLONE, f))
    git("add", "-A")
    git("-c", "user.name=produced-water-bills", "-c", "user.email=noreply@users.noreply.github.com",
        "commit", "-q", "-m", "Rebuild page from tracker data")
    r = git("push", "-q", "origin", "gh-pages", check=False)
    if r.returncode:
        print("publish: push failed: " + r.stderr.strip())
        return 1
    print("publish: pushed " + git("rev-parse", "--short", "HEAD").stdout.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
