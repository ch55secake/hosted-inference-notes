"""Small examples for rates, exchanges, extraction and the local counter."""
from copy import deepcopy
from fractions import Fraction
import json
import subprocess
import sys
import unittest

import collect
import design
import extra
import ledger
import study

HERE=design.HERE


class Layout(unittest.TestCase):
    def setUp(self):
        self.rows=collect.load()

    def test_index(self):
        self.assertEqual(len(design.keys()),448)
        self.assertEqual(len(set(k[1] for k in design.keys())),11)
        self.assertTrue(collect.check(self.rows))

    def test_repeat_rows(self):
        self.assertEqual(collect.duplicates(self.rows),[])
        two=[self.rows[0],dict(self.rows[0],arm="other")]
        self.assertEqual(len(collect.duplicates(two)),1)
        with self.assertRaises(AssertionError):
            collect.check(self.rows+[self.rows[0]])

    def test_bad_counts(self):
        for key,val in (("calls",{"Bash":True}),("of",0),("tokens",1),
                        ("price",0),("task",False),("round",0),("finalChars",None)):
            with self.assertRaises(AssertionError):
                collect.schema(dict(self.rows[0],**{key:val}))

    def test_missing_chars(self):
        v=next(r for r in self.rows if r["panel"]=="screen-django")
        self.assertIsNone(study.totals([v])["finalChars"])
        with self.assertRaises(AssertionError):
            collect.schema(dict(v,finalChars=0))

    def test_arm_order_and_null(self):
        z=study.compare(self.rows,("screen-django","stock","stock2"),draws=10)
        self.assertIsNone(z["text"])
        self.assertEqual(z["totals"][0]["n"],16)
        self.assertEqual(z["totals"][1]["n"],16)


class Rates(unittest.TestCase):
    def test_different_grades(self):
        left=(12,15,100,400,3,3)
        right=(10,13,80,300,2,3)
        d=study.change(left+right)
        self.assertEqual(d["rate"],.25)
        self.assertEqual(d["absolute_rate"],1)
        self.assertLess(d["pass_fraction"],0)
        self.assertLess(d["requests"],0)

    def test_zero_pass(self):
        good=(10,12,5,20,2,2)
        bad=(4,6,3,20,0,2)
        self.assertIsNone(study.change(good+bad)["rate"])
        self.assertIsNone(study.change(bad+good)["absolute_rate"])
        self.assertIsNone(study.exchanges([good+bad])["fraction"])
        self.assertEqual(study.pct_interval([None,None]),dict(undefined=2,limits=None))

    def test_exchange(self):
        u=(4,5,1,6,1,1,2,3,1,6,1,1)
        self.assertEqual(study.exchanges([u]*4),
                         dict(assignments=16,at_least=2,undefined=0,ties=2,fraction=.125))
        v=u[:6]*2
        self.assertEqual(study.exchanges([v]*3)["fraction"],1)

    def test_bootstrap(self):
        u=(5,6,5,10,1,1,4,5,3,9,1,1)
        z=study.bootstrap([u,u],30)
        self.assertEqual(z["absolute_rate"],dict(undefined=0,limits=[-1,-1]))
        self.assertEqual(study.pct_interval([1,None,41]),dict(undefined=1,limits=[2,40]))

    def test_hidden_work(self):
        self.assertEqual(extra.threshold(9,3,7,5,2),Fraction(10,5))
        self.assertEqual(extra.threshold(5,1,2,1),4)
        self.assertIsNone(extra.threshold(4,3,2,0))
        with self.assertRaises(ValueError):
            extra.threshold(3,4,2,1)


class Capture(unittest.TestCase):
    def setUp(self):
        self.seq=list(ledger.read_events((HERE/"example.jsonl").read_bytes().splitlines()))

    def test_count(self):
        d=ledger.counts(self.seq)
        self.assertEqual([d["requests"],d["cli_turns"]],[2,3])
        self.assertTrue(d["turns_equal_requests_plus_one"])
        self.assertEqual((d["last_text_utf16"],d["earlier_text_utf16"]),(5,9))

    def test_incomplete(self):
        for seq in ([],self.seq[:-1],self.seq[1:],self.seq*2,
                    self.seq[:-1]+[dict(self.seq[-1],is_error=True)],
                    self.seq[:-1]+[dict(self.seq[-1],session_id="mixed")]):
            with self.assertRaises(ValueError):
                ledger.counts(seq)

    def test_replay(self):
        self.seq.insert(2,deepcopy(self.seq[1]))
        d=ledger.counts(self.seq)
        self.assertEqual(d["requests"],3)
        self.assertEqual(d["repeated_tool_ids"],1)
        self.assertFalse(d["turns_equal_requests_plus_one"])

    def test_unicode_other_and_hidden(self):
        self.seq[4]["message"]["content"][0]["text"]="a\U0001F600"
        self.seq[3]["message"]["content"][0].update(name="private",input={"code":"sensitive"})
        d=ledger.counts(self.seq)
        self.assertEqual(d["last_text_utf16"],3)
        self.assertEqual(d["tool_counts"]["Other"],1)
        self.assertNotIn("private",json.dumps(d))
        self.assertNotIn("sensitive",json.dumps(d))

    def test_failed_parse_omits_payload(self):
        for raw in (b'{"private":"message",}',b'{"private":NaN}',b'{"private":1,"private":2}'):
            proc=subprocess.run([sys.executable,"-ISB",str(HERE/"ledger.py")],
                                input=raw,capture_output=True)
            self.assertEqual(proc.returncode,2)
            self.assertEqual(proc.stdout,b"")
            self.assertNotIn(b"private",proc.stderr)

    def test_nonassistant_event(self):
        self.seq.insert(2,{"type":"stream_event","content":[{"type":"tool_use"}]})
        self.assertEqual(ledger.counts(self.seq)["requests"],2)


if __name__=="__main__":
    unittest.main()
