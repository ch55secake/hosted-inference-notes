"""Unit and end-to-end checks on hand-written cases only."""
from pathlib import Path
import sys
import unittest

from edits import Edit, direct, parse, pair, choices, unfence
from experiment import run


class TestFormat(unittest.TestCase):
    def test_range(self):
        dst = '    b = a + 3'
        self.assertEqual(parse('3:4\n'+dst),Edit(2,4,(dst,)))
        self.assertEqual(parse('3:4\n3|'+dst),Edit(2,4,(dst,)))
        self.assertEqual(parse('```python\n3:4\n'+dst+'\n```'),Edit(2,4,(dst,)))
        self.assertIsNone(parse("I fixed it."))
        self.assertIsNone(direct(['pass'],parse('2:2\npass')))
        self.assertEqual(direct(['pass'],parse('1:1\nx = 0')),'x = 0\n')

    def test_pair(self):
        src = ['if a:', '    b = c']
        p = '<<<<<<< SEARCH\nb = c\n=======\nb = a\n>>>>>>> REPLACE'
        self.assertEqual(pair(p,src),'if a:\n    b = a\n')
        self.assertIsNone(pair(p,src*2))
        self.assertIsNone(pair(p.replace('b = c','b=c'),src))
        self.assertEqual(unfence('Done\n```python\nprint(3)\n```\n'),'print(3)')

    def test_order(self):
        src=['a=1','b=2','c=3','print(a+b+c)']
        for a in range(5):
            for b in range(a,5):
                edit=Edit(a,b,('z=5',))
                seq=list(choices(src,edit))
                got=[s for s,_ in seq]
                self.assertEqual(len(set(got)),len(got))
                self.assertNotIn(direct(src,edit),got)
                self.assertEqual(len(got),14)
                self.assertEqual([m['shift'] for _,m in seq],sorted(m['shift'] for _,m in seq))


@unittest.skipUnless(sys.platform=='darwin' and sys.version_info[:2]==(3,13),'requires macOS 3.13 workers')
class TestTrial(unittest.TestCase):
    def test_endpoint(self):
        task=dict(id=1,source='a,b=map(int,input().split())\nprint(a-b)\n',examples=[['1 2','3']])
        before='print(a+b)'
        res=run('select',task,dict(range='1:1\n'+before))
        m=res['meta']
        self.assertFalse(m['range']['green'])
        self.assertFalse(m['one']['green'])
        self.assertTrue(m['placed']['green'])
        self.assertEqual(m['placed']['shift'],2)
        audit=run('audit',dict(id=1,tests=[['4 2','6']]),res['picks'])
        self.assertTrue(audit['outcomes']['placed']['blind'])

    def test_no_override(self):
        task=dict(id=2,source='x=int(input())\nprint(x)\n',examples=[['1','3']])
        res=run('select',task,dict(range='2:2\nprint(3)'))
        self.assertTrue(res['meta']['range']['green'])
        self.assertEqual(res['search']['runs'],0)
        self.assertEqual(res['picks']['placed'],res['picks']['range'])
        audit=run('audit',dict(id=2,tests=[['2','6']]),res['picks'])
        self.assertFalse(audit['outcomes']['placed']['blind'])

    def test_no_example(self):
        task=dict(id=3,source='def f():\n    return 0\n',entry='f',examples='')
        res=run('select',task,dict(range='2:2\nreturn 2'))
        self.assertFalse(res['meta']['range']['green'])
        self.assertEqual(res['search']['runs'],0)


if __name__=='__main__':
    unittest.main()
