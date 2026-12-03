#!/usr/bin/env python3
"""The combined list: produced water and oil and gas waste (read from the daily view and curated.yaml, so it matches the
produced-water page), plus PFAS and air pollution from fossil fuels (data/combined.yaml). Same layout as render.py.

Output: $PWB_DATA/<name>/index.html and <name>-bills.pdf.
Usage: python3 render_combined.py [data/<name>.yaml]   (default data/combined.yaml)
"""
import datetime, json, os, re, subprocess, sys, tempfile

import yaml

import render as R

CONFIG = sys.argv[1] if len(sys.argv) > 1 else os.path.join(R.ROOT, "data", "combined.yaml")
NAME = os.path.splitext(os.path.basename(CONFIG))[0]
OUT = os.path.join(R.DATA, NAME)
PDF = NAME + "-bills.pdf"


def table_2027(L, bills):
    L += ["| Bill | Author | What it does |", "|---|---|---|"]
    for b in bills:
        link = b.get("link") or "https://capitol.texas.gov/BillLookup/History.aspx?LegSess=90R&Bill=%s" % b["number"].replace(" ", "")
        L.append("| [%s](%s) | %s | %s |" % (b["number"], link, R.esc(b["author"]), R.esc(b["description"])))


def section(L, heading, bills_2027, refiles_intro, refiles, not_law, became, none_2027=None):
    L += ["", "## " + heading, "", "### 2027 session, prefiled", ""]
    if bills_2027:
        table_2027(L, bills_2027)
    else:
        L.append(none_2027)
    if refiles:
        L += ["", refiles_intro, ""] + ["- " + r for r in refiles]
    L += ["", "### 2025 session, did not become law", "",
          "| Bill | Author | What it would have done | Where it stopped |", "|---|---|---|---|"]
    for b in not_law:
        sess = b.get("session", "89R")
        label = b["number"] + {"891": " (1st special)", "892": " (2nd special)"}.get(sess, "")
        L.append("| %s | %s | %s | %s |" % (R.link(b["number"], sess, label), R.esc(b["author"]), R.esc(b["description"]), R.esc(b["stopped"])))
    L += ["", "### 2025 session, became law", ""]
    if became:
        for b in became:
            L.append("- %s: %s" % (R.link(b["number"], "89R"), b["text"]))
    else:
        L.append("None.")


def build_markdown(view, cur, com):
    updated = R.long_date(view["as_of"])
    L = ["---", "date: %s" % updated, 'title: "%s"' % com["title"], "---", "", "# " + com["title"], "",
         com["opening"], "", "Updated %s." % updated]
    section(L, "Produced water and oil and gas waste", view["bills"], cur["refiles_intro"], cur["refiles"],
            cur["not_law_2025"], cur["became_law_2025"])
    for s in com["sections"]:
        section(L, s["heading"], s["bills_2027"], cur["refiles_intro"], s["refiles"], s["not_law_2025"],
                s["became_law_2025"], s.get("none_2027"))
    return "\n".join(L) + "\n"


def main():
    view = json.load(open(R.VIEW))
    cur = yaml.safe_load(open(os.path.join(R.ROOT, "data", "curated.yaml")))
    com = yaml.safe_load(open(CONFIG))
    os.makedirs(OUT, exist_ok=True)
    md = build_markdown(view, cur, com)
    open(os.path.join(OUT, NAME + "-bills.md"), "w").write(md)
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, NAME + "-bills.md")
        open(src, "w").write(md)
        out = os.path.join(tmp, "web.html")
        subprocess.run([R.PY, "build.py", "factsheet", src, out, "--web"], cwd=R.BUILDER, check=True, stdout=subprocess.DEVNULL)
        doc = open(out).read()
        doc, n = re.subn(r'<div class="toc">.*?</div>\s*', '<p class="fh-pdf"><a href="%s">Download as PDF</a></p>\n' % PDF, doc, count=1, flags=re.S)
        if n != 1:
            print("render_combined: builder contents box not found; layout changed?", file=sys.stderr)
            return 1
        doc = doc.replace("</head>", "<style>td:first-child { white-space: nowrap; }</style>\n</head>", 1)
        msg = "built %s from %s and %s (tracker as_of %s) by produced-water-bills/render_combined.py" % (
            datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), os.path.basename(R.VIEW), os.path.basename(CONFIG), view["as_of"])
        doc = doc.replace("</head>", '<meta name="fh-provenance" content="%s">\n</head>' % msg, 1)
        open(os.path.join(OUT, "index.html"), "w").write(doc)
        # Each topic after the first starts a new page, so a heading never sits alone at the foot of one.
        later = ", ".join("h2#%s" % re.sub(r"[^a-z0-9]+", "-", s["heading"].lower()).strip("-") for s in com["sections"])
        pdoc = doc.replace("</head>", "<style>\n" + open(os.path.join(R.ROOT, "print.css")).read()
                           + "%s { break-before: page; }\n</style>\n</head>" % later, 1)
        pdoc = re.sub(r'<p class="fh-pdf">.*?</p>\s*', "", pdoc, count=1, flags=re.S)
        scratch = os.path.join(tmp, "print.html")
        open(scratch, "w").write(pdoc)
        subprocess.run([R.CHROME, "--headless=new", "--no-pdf-header-footer", "--print-to-pdf=" + os.path.join(OUT, PDF),
                        "file://" + scratch], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    print("render_combined: -> %s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
