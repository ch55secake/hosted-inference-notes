"""Synthetic checks for the paired CSV tool and the research estimates."""
from collections import defaultdict
from itertools import permutations,product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import collect
import compare
import report
import replicate42
import verify

D = report.ROOT


def brute(blocks):
    states = {(0,0)}
    for block in blocks.values():
        alternatives = [(y,z) for w,x,y,z in block]
        next_states=set()
        for perm in permutations(alternatives):
            hits=[b-a for (a,u,_,__),(b,v) in zip(block,perm,strict=True) if u and v]
            for joint,delta in states:
                next_states.add((joint+len(hits),delta+sum(hits)))
        states=next_states
    by_key=defaultdict(list)
    for joint,delta in states:
        by_key[str(joint)].append(delta)
    return {k:[min(v),max(v)] for k,v in by_key.items()}


class Paired(unittest.TestCase):
    def test_fixed(self):
        rows=list(compare.data(D/"example.csv"))
        actual=compare.analyze(rows,64)
        self.assertEqual(actual["before"]["calls"],46)
        self.assertEqual(actual["after"]["calls"],35)
        self.assertEqual(actual["before"]["passed"],5)
        self.assertEqual(actual["after"]["passed"],5)
        self.assertTrue(actual["fewer_calls_and_lower_rate_without_pass_loss"])
        self.assertEqual(compare.analyze(rows[::-1],64),actual)

    def test_identical(self):
        rows=[("g",i,1,2,1,2,1) for i in range(10)]
        ans=compare.analyze(rows,100)
        self.assertEqual(ans["bootstrap"]["relative_calls_per_pass"]["interval"],[0.,0.])
        self.assertEqual(ans["issue_sign"]["two_sided"],1)
        self.assertFalse(ans["fewer_calls_and_lower_rate_without_pass_loss"])

    def test_no_pass(self):
        rows=[("g",i,1,2,1,1,0) for i in range(4)]
        t=compare.analyze(rows,32)
        self.assertIsNone(t["after"]["calls_per_pass"])
        self.assertEqual(t["bootstrap"]["calls_per_pass"]["undefined"],32)
        self.assertFalse(t["fewer_calls_and_lower_rate_without_pass_loss"])

    def test_zero_baseline(self):
        self.assertEqual(compare.delta(1,0,1,1,1),(1,None,1.,0.))

    def test_direction(self):
        rows=[("main",i,1,6,1,4,1) for i in range(6)]
        t=compare.analyze(rows,12)
        self.assertEqual(t["issue_sign"]["two_sided"],2/64)
        self.assertEqual(t["bootstrap"]["calls_per_run"]["interval"],[-2.,-2.])

    def test_failed_runs_charged(self):
        rows=[("tools",1,1,4,1,3,1),("tools",2,1,2,0,7,0)]
        t=compare.analyze(rows,32)
        self.assertEqual(t["delta"]["calls_per_pass"],4)
        self.assertEqual(t["pass_cells"]["11"],[1,4,3])

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            compare.organize([("g",2,1,3,1,2,1)]*2)

    def test_missing(self):
        with self.assertRaises(ValueError):
            compare.organize([("g",1,1,3,1,2,1),("g",2,2,3,1,2,1)])

    def test_integers(self):
        for bad in [(-1,1,1,0),(1,-1,2,1),(1,1,0,2),(True,1,1,1)]:
            with self.assertRaises(ValueError):
                compare.organize([("g",1,1,*bad)])

    def test_bad_csv(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"data.csv"
            header=",".join(compare.FIELDS)+"\n"
            for blob in ("a,b\n",header+"g,a,1,1,1,,0\n",header+"g,x,1,1,1,4,0,e\n"):
                path.write_text(blob)
                with self.assertRaises(ValueError):
                    list(compare.data(path))

    def test_pairing_bounds(self):
        for masks in product((0,1),repeat=8):
            blocks={"a":[(7,masks[0],2,masks[1]),(1,masks[2],9,masks[3])],
                    "b":[(4,masks[4],4,masks[5]),(3,masks[6],2,masks[7])]}
            self.assertEqual(compare.choices(blocks),brute(blocks))

    def test_bounds_repeated(self):
        for bits in product((0,1),repeat=8):
            x={"a":[(4-i,bits[2*i],2*i,bits[2*i+1]) for i in range(4)]}
            self.assertEqual(compare.choices(x),brute(x))

    def test_profile(self):
        verify.verify_profiles()

    def test_count_tool(self):
        example={"tools":7,"calls":{"Bash":2,"Grep":5},"input":1,"output":2,
                 "cacheRead":10,"cacheWrite":0,"tokens":13,"turns":5,"passed":0,
                 "of":1,"overhead":0,"cost":.42,"seconds":1}
        self.assertEqual(collect.measurements(example,False)["calls"],7)
        with self.assertRaises(AssertionError):
            collect.measurements({**example,"tokens":3},False)
        with self.assertRaises(AssertionError):
            collect.measurements({**example,"calls":{"unknown":1}},False)


if __name__=="__main__":
    unittest.main()
