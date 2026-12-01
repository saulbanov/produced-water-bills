#!/usr/bin/env python3
"""Analysis stage: tracker 90R bill files -> views/bills.view.json.

Reads the tracker's saved bill views (read only), applies the term rules, drops
excludes from data/curated.yaml, writes one persisted view. No network, no model.
Env: PWB_TRACKER_VIEWS (default ~/Documents/job-data/tx-lege-tracker/data/views),
PWB_DATA (state root), PWB_VIEW (output, default $PWB_DATA/views/bills.view.json), PWB_SESSION (default 90R).
"""
import datetime, glob, hashlib, json, os, re, sys

import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
TRACKER = os.environ.get("PWB_TRACKER_VIEWS", os.path.expanduser("~/Documents/job-data/tx-lege-tracker/data/views"))
DATA = os.environ.get("PWB_DATA", os.path.expanduser("~/Documents/job-data/produced-water-bills"))
VIEW = os.environ.get("PWB_VIEW", os.path.join(DATA, "views", "bills.view.json"))
SESSION = os.environ.get("PWB_SESSION", "90R")

# Strong terms: a match alone selects the bill. (label, regex)
STRONG = [
    ("produced water", r"produced water"), ("oil and gas waste", r"oil (?:and|or) gas waste"),
    ("oilfield waste", r"oilfield waste"), ("fluid oil and gas waste", r"fluid oil and gas waste"),
    ("saltwater disposal", r"salt ?water disposal"), ("disposal well", r"disposal well"),
    ("injection well", r"injection well"), ("land application", r"land application"),
    ("land farm", r"land ?farm"), ("beneficial use", r"beneficial (?:use|reuse)"),
    ("oilfield water", r"oilfield water"), ("oil and gas wastewater", r"oil and gas wastewater"),
    ("Natural Resources Code chapter 122", r"natural resources code,? chapter 122"),
    ("section 122.001", r"122\.001"), ("Water Code 26.131", r"water code,? (?:section )?26\.131"),
    ("reserve pit", r"reserve pit"), ("waste pit", r"waste pit"), ("drilling pit", r"drilling pit"),
    ("drill cuttings", r"drill cuttings"),
    ("naturally occurring radioactive material", r"naturally occurring radioactive material"),
    ("oilfield radioactive waste", r"oilfield radioactive waste"),
    ("oil and gas regulation and cleanup fund", r"oil and gas regulation and cleanup (?:fund|account)"),
    ("surface disposal", r"surface disposal"), ("flowback", r"flowback"),
    ("orphaned, abandoned or inactive well", r"(?:orphaned|abandoned|inactive) (?:oil |gas |oil and gas )?wells?"),
]
# Weak terms: count only in a bill that also names the Railroad Commission.
WEAK = [("pit", r"\bpits?\b"), ("spill", r"\bspills?\b"), ("plugging", r"\bplugging\b"),
        ("financial security", r"financial security"), ("financial assurance", r"financial assurance")]
# Bond and letter of credit count only within 300 characters of a Railroad Commission mention.
NEAR = [("bond", r"\bbonds?\b"), ("letter of credit", r"letter of credit")]
# Caption-only pass (the method's second pass over captions).
CAPTION = [("Railroad Commission (caption)", r"railroad commission"), ("brine (caption)", r"\bbrine\b")]
RRC = re.compile(r"railroad commission", re.I)
STRONG_RE = [(t, re.compile(r, re.I)) for t, r in STRONG]
WEAK_RE = [(t, re.compile(r, re.I)) for t, r in WEAK]
NEAR_RE = [(t, re.compile(r, re.I)) for t, r in NEAR]
CAPTION_RE = [(t, re.compile(r, re.I)) for t, r in CAPTION]


def norm(s):
    return re.sub(r"\s+", " ", s or "")


def text_of(b):
    bt = b.get("bill_text")
    body = bt.get("body", "") if isinstance(bt, dict) else (bt or "")
    return norm((b.get("caption") or "") + " " + body)


def match(text, caption=""):
    strong = [t for t, r in STRONG_RE if r.search(text)]
    has_rrc = bool(RRC.search(text))
    weak = [t for t, r in WEAK_RE if r.search(text)] if has_rrc else []
    near = []
    for t, r in NEAR_RE:
        for m in r.finditer(text):
            if RRC.search(text[max(0, m.start() - 300):m.end() + 300]):
                near.append(t)
                break
    cap = [t for t, r in CAPTION_RE if r.search(caption)]
    return strong + weak + near + cap


def sha256(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def bill_key(number):  # "HB 262" -> "HB262"
    return number.replace(" ", "")


def main():
    sb_path = os.path.join(TRACKER, "session-bills.json")
    files = sorted(glob.glob(os.path.join(TRACKER, "bills", "TX-%s-*.json" % SESSION)))
    if not os.path.exists(sb_path) or not files:
        print("SKIPPED — no tracker views at %s" % TRACKER)
        return 3
    sb = json.load(open(sb_path))
    cur = yaml.safe_load(open(os.path.join(ROOT, "data", "curated.yaml")))
    excl = set(cur.get("exclude_90R") or [])
    desc = cur.get("descriptions_2027") or {}
    prev, prev_view = {}, {}
    if os.path.exists(VIEW):
        prev_view = json.load(open(VIEW))
        prev = {b["number"]: b.get("first_seen") for b in prev_view.get("bills", [])}
    today = datetime.datetime.now().astimezone().date().isoformat()  # local clock date
    out = []
    for p in files:
        b = json.load(open(p))
        num = b["number"]
        if num in excl:
            continue
        terms = match(text_of(b), b.get("caption") or "")
        if not terms:
            continue
        spons = [s.get("display_name") or s.get("name") for s in (b.get("sponsors") or []) if not s.get("joint")]
        filed = next((a["date"] for a in (b.get("actions") or []) if a.get("type") == "filed"), None) \
            or (b.get("actions") or [{}])[0].get("date")
        out.append({
            "number": num,
            "link": "https://capitol.texas.gov/BillLookup/History.aspx?LegSess=%s&Bill=%s" % (SESSION, bill_key(num)),
            "author": ", ".join(spons[:1]) if spons else "",
            "filed": filed,
            "caption": b.get("caption", ""),
            "matched_terms": terms,
            "description": desc.get(num) or b.get("caption", ""),
            "auto": num not in desc,
            "first_seen": prev.get(num) or (today if prev_view else (filed or today)),
        })
    order = {"HB": 0, "HJR": 1, "SB": 2, "SJR": 3}
    out.sort(key=lambda x: (order.get(x["number"].split()[0], 9), int(x["number"].split()[1])))
    sig = lambda bs: [(b["number"], b["author"], b["description"]) for b in bs]
    unchanged = prev_view and sig(prev_view.get("bills", [])) == sig(out) and prev_view.get("updated")
    view = {
        "built_date": today,
        "updated": prev_view["updated"] if unchanged else today,
        "as_of": sb.get("as_of"),
        "built_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": {"tracker_views": TRACKER, "session_bills_sha256": sha256(sb_path), "session": SESSION,
                   "bills_searched": len(files), "by": "produced-water-bills/select.py"},
        "bills": out,
    }
    os.makedirs(os.path.dirname(VIEW), exist_ok=True)
    json.dump(view, open(VIEW, "w"), indent=1, ensure_ascii=False)
    print("select: %d bills of %d searched; as_of %s" % (len(out), len(files), sb.get("as_of")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
