from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from leaseshift.__main__ import main
from leaseshift.core import Event, Lease
from leaseshift.inputs import load_events, load_leases, load_checks, stamp, zeek_time
from leaseshift.report import analyse, render

BASE = Path(__file__).resolve().parents[1] / "examples"


def sample(active=False):
    return analyse(load_leases(BASE/"leases.csv"), load_events(BASE/"events.csv"),
                   load_checks(BASE/"checks.csv"), calibrated=active)


class DataTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def temp(self, name, data):
        path = self.folder/name
        path.write_text(data, encoding="utf8")
        return path

    def test_timestamp_offsets(self):
        self.assertEqual(stamp("2026-09-03T20:14:42+10:00"), stamp("2026-09-03T10:14:42Z"))
        self.assertEqual(zeek_time("1788430482.123456"), stamp("2026-09-03T10:14:42.123456Z"))

    def test_timestamp_must_include_zone(self):
        for t in ("2026-09-03T10:00:00", "2026-09-03T10:00:00+10:75", "2026-02-29T00:00:00Z"):
            with self.assertRaises(ValueError):
                stamp(t)

    def test_precision(self):
        with self.assertRaises(ValueError):
            zeek_time("1788430482.1234567")

    def test_zeek_fixture(self):
        values = load_events(BASE/"conn.log.jsonl","Campus")
        self.assertEqual([v.time for v in values], [v.time for v in load_events(BASE/"events.csv")[:2]])
        self.assertEqual(values[0].ip, "192.0.2.42")

    def test_zeek_scope_required(self):
        with self.assertRaises(ValueError):
            load_events(BASE/"conn.log.jsonl")

    def test_bad_zeek(self):
        for content in ('{"ts":1,"ts":2,"id.orig_h":"192.0.2.1"}', '{"ts":1}', '[]', '{}', 'bad'):
            with self.assertRaises(ValueError):
                load_events(self.temp("z.log", content), "Campus")

    def test_csv_format(self):
        for text in ("", "scope,ip,ip", "scope,ip,time\nA,B", "scope,ip,time\nA,invalid,2026-01-01T00:00:00Z"):
            with self.assertRaises(ValueError):
                load_events(self.temp("x.csv",text))

    def test_ipv6_and_bom(self):
        records = load_events(self.temp("x.csv","\ufeffscope,ip,time\nLab,2001:db8:0:0::1,2026-09-03T01:00:00Z"))
        self.assertEqual(records[0].ip, "2001:db8::1")

    def test_aliases(self):
        data = sample()
        html = render(data)
        for name in ("192.0.2.42", "Laptop 07", "Tablet 03", '"Campus"'):
            self.assertNotIn(name, html)
        self.assertNotEqual(data["cases"][0]["ip"], data["cases"][7]["ip"])
        self.assertEqual(data["cases"][0]["ip"], data["cases"][9]["ip"])

    def test_script_escaping(self):
        name = "</script><b>example</b>"
        data = analyse([Lease("L","192.0.2.4",name,0,9000000,2)],
                       [Event("L","192.0.2.4",1,2)],identifiers=True)
        html=render(data)
        self.assertNotIn(name,html)
        self.assertIn(r"\u003c/script\u003e",html)

    def test_demo(self):
        before=sample()
        after=sample(True)
        self.assertEqual(before["bounds"],(4000000,8000000))
        self.assertEqual(before["cases"][0]["change"],18000000)
        self.assertEqual(before["cases"][0]["initial"],"handover")
        self.assertEqual(after["cases"][0]["initial"],"stable")
        self.assertEqual(after["cases"][1]["initial"],"conflict")
        self.assertEqual(sum(c["initial"]=="stable" for c in before["cases"]),4)
        self.assertEqual(sum(c["initial"]=="stable" for c in after["cases"]),7)

    def test_output_and_overwrite_guard(self):
        html, json_path=self.folder/"case.html", self.folder/"report.json"
        with redirect_stdout(StringIO()),redirect_stderr(StringIO()):
            self.assertEqual(main(["--out",str(html),"--json",str(json_path)]),0)
            self.assertEqual(main(["--out",str(html)]),2)
        self.assertEqual(len(json.loads(json_path.read_text())["cases"]),10)
        self.assertNotIn("__LEASESHIFT_PAYLOAD__",html.read_text(encoding="utf-8"))
        self.assertIn("Lease timeline",html.read_text(encoding="utf-8"))

    def test_never_overwrite_source(self):
        source=self.temp("in.json",(BASE/"conn.log.jsonl").read_text())
        original=source.read_bytes()
        with redirect_stderr(StringIO()):
            code=main(["--leases",str(BASE/"leases.csv"),"--events",str(source),"--scope","Campus",
                       "--json",str(source),"--out",str(self.folder/"r.html"),"--force"])
        self.assertEqual(code,2)
        self.assertEqual(source.read_bytes(),original)
