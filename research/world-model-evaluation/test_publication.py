import json
from hashlib import sha256
from tempfile import TemporaryDirectory
from extract_evidence import verify_archive_bytes
from pathlib import Path
import re
import unittest
from render import exploratory_retry, summarize

HERE = Path(__file__).resolve().parent


class PublicationTests(unittest.TestCase):
    def test_denominators(self):
        d = json.loads((HERE/"evidence.json").read_text(encoding="utf-8"))
        self.assertEqual(len(d["development"]),90)
        self.assertTrue(all(r["schema_valid"] for r in d["development"]))
        p,pn,r,rn,full,n,u = summarize(d["development"])
        self.assertEqual((pn,rn,full,n,u),(86,90,6,81,9))
        self.assertEqual((round(p,3),round(r,3)),(.279,.242))
        self.assertEqual(len(d["guards"]),7)
        self.assertTrue(all(not g["reachable_membership_changed"] and g["grid_pairs"]==48
                            and g["grid_vote_flips"]==0 and g["primary"]["regret"]=="0"
                            for g in d["guards"]))

    def test_exports_and_links(self):
        self.assertEqual(len(list((HERE/"figures").glob("*.dot"))),8)
        for path in (HERE/"figures").glob("*.dot"):
            self.assertIn("<svg",path.with_suffix(".svg").read_text(encoding="utf-8"))
            self.assertEqual(path.with_suffix(".png").read_bytes()[:8],bytes((137,80,78,71,13,10,26,10)))
        for doc in HERE.glob("*.md"):
            for link in re.findall(r"\]\(([^)]+)\)",doc.read_text(encoding="utf-8-sig")):
                if not link.startswith("https://"):
                    self.assertTrue((HERE/link).is_file(),link)

    def test_publication_labels_and_retry_control(self):
        data = json.loads((HERE/"evidence.json").read_text(encoding="utf-8"))
        self.assertEqual(tuple(map(str,exploratory_retry(data["earlier"]["quest5"]["primary"]["Q5-01"]))),
                         ("1399/4140","1/1035"))
        for path in [HERE/"TABLES.md", *sorted((HERE/"figures").glob("*.dot")),
                     *sorted((HERE/"figures").glob("*.svg"))]:
            with self.subTest(path=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertFalse(any(chr(code) in text for code in (195,194,65533)))
                self.assertNotIn(chr(226)+chr(8364),text)
        readme = (HERE/"README.md").read_text(encoding="utf-8")
        for name in ("01-archived-opus","02-d01-local-equivalence",
                     "03-d01-undefined-endpoints","06-reachability"):
            self.assertRegex(readme,rf"!\[[^]]+\]\(figures/{name}\.svg\)")

    def test_distinct_byte_receipts_and_real_mismatch(self):
        blob = b'{"value":1}' + bytes([10])
        checkout = b'{"value":1}' + bytes([13,10])
        historical, pinned = (sha256(x).hexdigest() for x in (checkout,blob))
        with TemporaryDirectory() as temp:
            source = Path(temp)/"fixture.json"
            for raw,status in ((checkout,"archived checkout bytes"),(blob,"pinned Git blob bytes")):
                source.write_bytes(raw)
                self.assertEqual(verify_archive_bytes(source,historical,pinned=pinned),status)
                self.assertEqual(source.read_bytes(),raw)
            for raw in (b'{"value":2}', b'{ "value":1 }' + bytes([10])):
                source.write_bytes(raw)
                with self.assertRaisesRegex(SystemExit,"Byte provenance mismatch for fixture.json"):
                    verify_archive_bytes(source,historical,pinned=pinned)
