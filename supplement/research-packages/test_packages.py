"""Deterministic small cases for the design, grading and inference."""
import unittest

import common
import score
import analysis
import verify


def example(n=4):
    rows=[]
    for i in range(n):
        for b in (1,2,3,4):
            plain=(i<n//2)==(b in (1,4))
            row=dict.fromkeys(analysis.METRICS,0)
            row.update(task=str(i),project="test",arm="plain" if plain else "names",
                       block=b,pair=1+(b-1)//2,solved=1,ops=5 if plain else 3,bytes=700)
            rows.append(row)
    return rows


class Assignment(unittest.TestCase):
    def test_frozen(self):
        cases=common.cases()
        self.assertEqual(common.schedule(cases),common.read("schedule.json"))
        self.assertEqual(len(cases),18)
        rows=common.allocation(cases)
        for group in analysis.group(rows,"project").values():
            self.assertEqual(len(group),24)
            for sub in analysis.group(group,"block").values():
                self.assertEqual(sum(t["arm"]=="names" for t in sub),3)
            for sub in analysis.group(group,"task").values():
                self.assertIn("".join(t["arm"][0] for t in sub),["pnnp","nppn"])

    def test_header(self):
        cases=common.cases()
        for r in common.schedule(cases):
            c=cases[r["task"]]
            p=common.ticket(dict(r,arm="plain"),c)
            q=common.ticket(dict(r,arm="names"),c)
            self.assertEqual(p+c["locations"],q)
            self.assertLessEqual(len(q.encode())-len(p.encode()),384)


class Computation(unittest.TestCase):
    def test_extreme_and_ties(self):
        for n,m in [(2,2),(4,6),(6,20)]:
            rows=example(n)
            self.assertEqual(analysis.test(rows),dict(assignments=m,extreme=2,undefined=0,p=2/m))
            self.assertEqual(analysis.test(rows),verify.crosscheck(rows))
            for r in rows:
                r["ops"]=4
            self.assertEqual(analysis.test(rows)["p"],1)
            self.assertEqual(analysis.test(rows),verify.crosscheck(rows))

    def test_reversed_pair(self):
        rows=example(2)
        for r in rows:
            r["solved"]=int(r["pair"]==1)
        self.assertEqual(analysis.common_successes(rows)["cells"],{"00":2,"01":0,"10":0,"11":2})
        self.assertEqual(analysis.common_successes(rows,True)["cells"],{"00":0,"01":2,"10":2,"11":0})
        self.assertIsNone(analysis.common_successes(rows,True)["on_joint"]["plain"]["rate"])

    def test_all_fail(self):
        rows=example()
        for r in rows:
            r["solved"]=0
        self.assertEqual(analysis.test(rows),dict(assignments=6,undefined=6,extreme=6,p=None))
        self.assertEqual(analysis.test(rows),verify.crosscheck(rows))
        self.assertIsNone(analysis.deltas((2,4,2,5,3,0,4))[0])
        self.assertEqual(analysis.interval([None,None]),dict(limits=None,undefined=2))

    def test_some_undefined(self):
        rows=example()
        for r in rows:
            r["solved"]=int(r["block"]==1 and r["task"] in ("0","2"))
        self.assertEqual(analysis.test(rows)["undefined"],2)
        self.assertEqual(analysis.test(rows),verify.crosscheck(rows))
        self.assertEqual(analysis.interval([1,None,41]),dict(limits=[2,40],undefined=1))


    def test_receipts(self):
        r=common.read("schedule.json")[0]
        log=[dict(cmd=["issue"],ok=True,size=1432)]
        self.assertFalse(score.accepted(log))
        log.append(dict(cmd=["read","var","test"],ok=True,size=342))
        log.append(dict(cmd=["read","23-20"],ok=False,size=22))
        log.append(dict(cmd=["read","2-4","word"],ok=True,size=246))
        log.append(dict(cmd=["submit"],ok=False,size=40))
        self.assertFalse(score.accepted(log))
        log.append(dict(cmd=["submit"],ok=True,size=10))
        self.assertTrue(score.accepted(log))
        obs=score.measure(r,log,False)
        self.assertEqual((obs["ops"],obs["rejected"],obs["reads"]),(6,2,3))
        self.assertEqual((obs["first"],obs["later"]),(342,268))
        self.assertEqual((obs["initial_search"],obs["any_search"]),(1,1))
        self.assertEqual(obs["solved"],0)
        self.assertEqual(score.measure(r,log[:1]+log[-1:],True)["immediate"],1)


class Standalone(unittest.TestCase):
    def test_all_reports(self):
        import hint
        for k,c in common.cases().items():
            first=c["original"][0]
            actual=hint.hint(c["source"],c["issue_text"],first["output"],
                             c["reference"][0]["output"],first["frames"])
            self.assertEqual(actual,c["locations"],k)

    def test_decorators_and_frames(self):
        import hint
        src="class Outer:\n    @method\n    def café():\n        return 5\n"
        output=hint.hint(src,"",frames=[1,2])
        self.assertTrue(output.startswith(hint.HEADER+"Outer.café 2-4 2\n"))
        self.assertEqual(hint.hint(src,"nonsense"),"")
        for n in (0,5,True):
            with self.assertRaises(ValueError):
                hint.hint(src,"",frames=[n])

    def test_portable_cli(self):
        import subprocess,sys,hint
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            script=p/"hint.py"
            script.write_bytes((common.BASE/"hint.py").read_bytes())
            src="raise RuntimeError('no imports')\ndef record():\n    return visible\n"
            (p/"target.py").write_text(src)
            args=[sys.executable,"-ISB",str(script),"target.py","--issue","-","--frame","2"]
            proc=subprocess.run(args,cwd=p,input=b"visible",capture_output=True,check=True)
            self.assertEqual(proc.stdout,hint.hint(src,"visible",frames=[2]).encode())
            args[3]=str(common.BASE/"common.py")
            rejected=subprocess.run(args,cwd=p,input=b"visible",capture_output=True)
            self.assertNotEqual(rejected.returncode,0)
            self.assertIn(b"inside the current project",rejected.stderr)

    def test_ranker_parity(self):
        from random import Random
        import hint,locator
        gen=Random(4567)
        for _ in range(60):
            text="".join(f"def name_{i}():\n    return word_{gen.randrange(15)}\n"
                         for i in range(gen.randrange(1,40)))
            query=f"word_{gen.randrange(15)}"
            stack=[gen.randint(1,len(text.splitlines())) for _ in range(gen.randrange(5))]
            result=hint.hint(text,query,frames=stack)
            self.assertLessEqual(len(result.encode()),384)
            self.assertLessEqual(len(result.removeprefix(hint.HEADER).splitlines()),8)
            self.assertEqual(result,locator.locate(text,query,stack))


if __name__=="__main__":
    unittest.main()
