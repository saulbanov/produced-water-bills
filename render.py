#!/usr/bin/env python3
"""Presentation stage: views/bills.view.json + data/curated.yaml -> site/index.html + PDF.

Reads only the view and curated.yaml. Builds markdown, runs the Future Heist
builder (--web), removes its contents box, adds a PDF link, prints the PDF with
the print fixes in print.css. Env: PWB_DATA, PWB_VIEW, PWB_SITE (output dir),
PWB_FH_BUILDER (dir holding build.py), PWB_CHROME.
"""
import datetime, html, json, os, re, shutil, subprocess, sys, tempfile

import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("PWB_DATA", os.path.expanduser("~/Documents/job-data/produced-water-bills"))
VIEW = os.environ.get("PWB_VIEW", os.path.join(DATA, "views", "bills.view.json"))
SITE = os.environ.get("PWB_SITE", os.path.join(DATA, "site"))
BUILDER = os.environ.get("PWB_FH_BUILDER", os.path.expanduser("~/Documents/runtime/fh-builder/_builder"))
CHROME = os.environ.get("PWB_CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
PY = sys.executable
NEW_DAYS = 7


def long_date(iso):
    d = datetime.date.fromisoformat(iso[:10])
    return "%s %d, %d" % (d.strftime("%B"), d.day, d.year)


def link(num, leg, label=None):
    return "[%s](https://capitol.texas.gov/BillLookup/History.aspx?LegSess=%s&Bill=%s)" % (label or num, leg, num.replace(" ", ""))


def esc(s):
    return s.replace("|", "\\|")


def build_markdown(view, cur):
    today = datetime.date.fromisoformat(view["built_date"])
    bills = view["bills"]
    produced = any("produced water" in b["matched_terms"] for b in bills)
    opening = cur["opening"] + ("" if produced else ' No 2027 bill uses the phrase "produced water."')
    L = ["---", "date: %s" % long_date(view["updated"]),
         'title: "Texas bills on produced water and oil and gas waste"', "---", "",
         "# Texas bills on produced water and oil and gas waste", "", opening, "",
         "Updated %s." % long_date(view["updated"]), "",
         "## 2027 session, prefiled", "", "| Bill | Author | What it does |", "|---|---|---|"]
    for b in bills:
        new = ""
        fs = b.get("first_seen")
        if fs and 0 <= (today - datetime.date.fromisoformat(fs)).days <= NEW_DAYS:
            new = " (new)"
        L.append("| [%s](%s)%s | %s | %s |" % (b["number"], b["link"], new, esc(b["author"]), esc(b["description"])))
    L += ["", cur["refiles_intro"], ""] + ["- " + r for r in cur["refiles"]]
    L += ["", "## 2025 session, did not become law", "",
          "| Bill | Author | What it would have done | Where it stopped |", "|---|---|---|---|"]
    for b in cur["not_law_2025"]:
        L.append("| %s | %s | %s | %s |" % (link(b["number"], "89R"), esc(b["author"]), esc(b["description"]), esc(b["stopped"])))
    L += ["", "## 2025 session, became law", ""]
    for b in cur["became_law_2025"]:
        L.append("- %s: %s" % (link(b["number"], "89R"), b["text"]))
    if cur.get("transcripts"):
        L += ["", "## Hearing transcripts", "", cur["transcripts_intro"], ""]
        for x in cur["transcripts"]:
            L.append("- **[%s](transcripts/%s.html)** ([PDF](transcripts/%s.pdf))<br>\n  %s" % (x["label"], x["slug"], x["slug"], x["summary"]))
    return "\n".join(L) + "\n"


def stamp(doc, view):
    msg = "built %s from %s (tracker as_of %s, session-bills sha256 %s) by produced-water-bills/render.py" % (
        view["built_at"], os.path.basename(VIEW), view["as_of"], view["source"]["session_bills_sha256"][:16])
    comment = "<!-- fh-provenance: %s -->\n" % msg
    meta = '<meta name="fh-provenance" content="%s">\n' % html.escape(msg, quote=True)
    doc = doc.replace("</head>", meta + "</head>", 1)
    return doc.replace("<!DOCTYPE html>", "<!DOCTYPE html>\n" + comment, 1) if "<!DOCTYPE html>" in doc else comment + doc


def main():
    if not os.path.exists(VIEW):
        print("SKIPPED — no view at %s" % VIEW)
        return 3
    if not os.path.exists(os.path.join(BUILDER, "build.py")):
        print("SKIPPED — no FH builder at %s" % BUILDER)
        return 3
    view = json.load(open(VIEW))
    cur = yaml.safe_load(open(os.path.join(ROOT, "data", "curated.yaml")))
    os.makedirs(SITE, exist_ok=True)
    md = build_markdown(view, cur)
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "produced-water-bills.md")
        open(src, "w").write(md)
        out = os.path.join(tmp, "web.html")
        subprocess.run([PY, "build.py", "factsheet", src, out, "--web"], cwd=BUILDER, check=True, stdout=subprocess.DEVNULL)
        doc = open(out).read()
        doc, n = re.subn(r'<div class="toc">.*?</div>\s*', '<p class="fh-pdf"><a href="produced-water-bills.pdf">Download as PDF</a></p>\n', doc, count=1, flags=re.S)
        if n != 1:
            print("render: builder contents box not found; layout changed?", file=sys.stderr)
            return 1
        doc = doc.replace("</head>", "<style>td:first-child { white-space: nowrap; }</style>\n</head>", 1)  # keep 'HB 262' on one line
        doc = stamp(doc, view)
        open(os.path.join(SITE, "index.html"), "w").write(doc)
        open(os.path.join(SITE, ".nojekyll"), "w").write("")
        # Hearing transcripts: fixed files in the repo, copied beside the page.
        tdir = os.path.join(SITE, "transcripts")
        os.makedirs(tdir, exist_ok=True)
        for x in cur.get("transcripts", []):
            for ext in ("html", "pdf"):
                src_t = os.path.join(ROOT, "transcripts", "%s.%s" % (x["slug"], ext))
                if not os.path.exists(src_t):
                    print("render: missing transcript %s" % src_t, file=sys.stderr)
                    return 1
                shutil.copy2(src_t, tdir)
        # PDF from a scratch copy with the print fixes; the download link is dropped there.
        pdoc = doc.replace("</head>", "<style>\n" + open(os.path.join(ROOT, "print.css")).read() + "</style>\n</head>", 1)
        pdoc = re.sub(r'<p class="fh-pdf">.*?</p>\s*', "", pdoc, count=1, flags=re.S)
        scratch = os.path.join(tmp, "print.html")
        open(scratch, "w").write(pdoc)
        pdf = os.path.join(SITE, "produced-water-bills.pdf")
        if not os.path.exists(CHROME):
            print("SKIPPED — no Chrome at %s; PDF not rebuilt" % CHROME)
            return 3
        subprocess.run([CHROME, "--headless=new", "--no-pdf-header-footer", "--print-to-pdf=" + pdf, "file://" + scratch],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    print("render: %d 2027 bills -> %s" % (len(view["bills"]), SITE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
