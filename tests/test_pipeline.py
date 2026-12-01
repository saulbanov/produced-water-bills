"""select on current tracker data returns the 8 bills in the approved PDF; render keeps every approved bill and link.
Run: python3 -m unittest discover -s tests   (needs the tracker views and the FH builder pin)."""
import json, os, re, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPROVED_MD = os.path.expanduser("~/Documents/Claude Code/pw-working-group/deliverables/print/produced-water-bills.md")
EXPECT = ["HB 262", "HB 484", "HB 502", "HB 691", "HB 793", "HJR 46", "SB 264", "SB 338"]


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        env = dict(os.environ, PWB_DATA=cls.tmp)
        for s in ("select_bills.py", "render.py"):
            subprocess.run([sys.executable, os.path.join(ROOT, s)], check=True, env=env, stdout=subprocess.DEVNULL)
        cls.view = json.load(open(os.path.join(cls.tmp, "views", "bills.view.json")))
        cls.html = open(os.path.join(cls.tmp, "site", "index.html")).read()

    def test_select_exact_eight(self):
        self.assertEqual([b["number"] for b in self.view["bills"]], EXPECT)

    def test_render_has_every_approved_bill_and_link(self):
        md = open(APPROVED_MD).read()
        links = set(re.findall(r"\]\((https://capitol[^)]+)\)", md))
        self.assertGreater(len(links), 40)
        for l in links:
            self.assertIn(l.replace("&", "&amp;"), self.html)

    def test_provenance_and_pdf_link(self):
        self.assertIn('name="fh-provenance"', self.html)
        self.assertIn('href="produced-water-bills.pdf"', self.html)
        self.assertNotIn('class="toc"', self.html)
        self.assertTrue(os.path.getsize(os.path.join(self.tmp, "site", "produced-water-bills.pdf")) > 10000)

    def test_transcripts_section_and_files(self):
        self.assertIn("Hearing transcripts", self.html)
        for slug in ("2026-08-11_senate-natural-resources", "2026-09-02_senate-water-agriculture",
                     "2026-09-14_house-energy-resources", "2026-09-15_house-energy-resources-day-2",
                     "2026-09-21_senate-natural-resources"):
            for ext in ("html", "pdf"):
                self.assertIn('href="transcripts/%s.%s"' % (slug, ext), self.html)
                self.assertTrue(os.path.exists(os.path.join(self.tmp, "site", "transcripts", "%s.%s" % (slug, ext))))


if __name__ == "__main__":
    unittest.main()
