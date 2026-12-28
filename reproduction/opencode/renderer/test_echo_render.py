"""Self-contained, synthetic controls for the portable display renderer."""
import unittest
import echo_render as er

QUERY = 'Explain which caller owns an empty result after a lookup. ' * 12
LANG = {'py':'python', 'js':'javascript', 'rs':'rust', 'go':'go'}


def u16(s):
    return sum(1 + (ord(x) > 65535) for x in s)


def block(path, rows):
    kind = LANG[path.rsplit('.', 1)[-1]]
    return f'**`{path}`** — synthetic\n\n```{kind}\n{rows}\n```\n\n'


def case(query=QUERY, new='finish', extra='', path='pkg/a.py', cr='', right='\r\n',
         left='\u2003 ', old_cut='2\t', full_echo=None, remains=''):
    """The cap lies after old_cut, normally partway into source line two."""
    echo = query.strip(er.WS) if full_echo is None else full_echo
    header = er.LEAD + echo + '**\n\n'
    tail = er.SECTION + '\n' + block(path, '1\tbefore' + cr + '\n' + old_cut).split('\n```\n')[0]
    graph = 'g' * (er.CAP - u16(header + tail))
    prefix = header + graph + tail
    assert u16(prefix) == er.CAP
    text = prefix + new + cr + '\n' + remains + '```\n\n' + extra
    raw = left + er.OPENING + prefix + er.TRAILER + right
    src = 'before' + cr + '\n' + old_cut.removeprefix('2\t') + new + cr + '\n'
    return dict(query=query, exploration=text, hook=raw, sources={path:src}, count_tokens=len)


class TestEcho(unittest.TestCase):
    def run_case(self, d, reason='extended'):
        got = er.render(**d)
        self.assertEqual(got.reason, reason)
        self.assertEqual(got.changed, reason == 'extended')
        if not got.changed:
            self.assertIs(got.text, d['hook'])
            self.assertEqual(got.before_rows, got.after_rows)
            self.assertEqual(got.before, got.after)
            self.assertIsNone(got.splice)
            return got
        self.assertLess(set(got.before_rows), set(got.after_rows))
        self.assertEqual(got.after_rows, tuple(sorted(set(got.after_rows))))
        for text, measured in ((d['hook'], got.before), (got.text, got.after)):
            for s, budget in ((text, measured.raw), (text.strip(er.WS), measured.trimmed)):
                self.assertEqual(budget.utf8, len(s.encode()))
                self.assertEqual(budget.utf16, u16(s))
                self.assertEqual(budget.codepoints, len(s))
                self.assertEqual(budget.tokens, d['count_tokens'](s))
        self.assertTrue(got.after.fits(got.before))
        sp = got.splice
        raw = d['hook'].encode()
        full = d['exploration'].encode()
        a, b = sp.delete_start, sp.delete_start + sp.delete_length
        self.assertIn(full[a:b], d['query'].encode())
        self.assertTrue(full[sp.new_end:].startswith(b'\n'))
        i = raw.index(er.OPENING.encode()) + len(er.OPENING.encode())
        self.assertEqual(raw[i:i+sp.old_end], full[:sp.old_end])
        expected = raw[:i] + full[:a] + full[b:sp.new_end] + raw[i+sp.old_end:]
        self.assertEqual(got.text.encode(), expected)
        return got

    def test_single_and_repeat(self):
        for path in ('src/helper.py','lib/test.js','src/test.rs','lib/test.go'):
            with self.subTest(path=path):
                d = case(path=path, old_cut='2\tpart')
                r = self.run_case(d)
                self.assertEqual(r.before_rows, ((path, 1),))
                self.assertEqual(r.after_rows, ((path, 1), (path, 2)))
                self.run_case(dict(d, hook=r.text), 'prefix_mismatch')

    def test_multi_file_and_distinct_paths(self):
        extra = ''.join(block(n, '1\t' + s) for n, s in
                        [('other/a.py','p'),('lib/a.js','j'),('src/a.rs','r'),('go/a.go','g')])
        d = case(extra=extra)
        d['sources'].update({'other/a.py':'p','lib/a.js':'j','src/a.rs':'r','go/a.go':'g'})
        r = self.run_case(d)
        self.assertEqual(len(r.after_rows), 6)
        self.assertEqual(len({p for p,n in r.after_rows if n == 1}), 5)
        d['sources']['go/a.go'] = 'stale'
        self.run_case(d, 'stale_row')
        del d['sources']['go/a.go']
        self.run_case(d, 'missing_path')

    def test_crlf_non_bmp_and_trailing_split(self):
        d = case(query='\ufeff ' + ('Describe the 🌿 output\r\n' * 9), new='界😄', cr='\r', remains='3\t\n')
        r = self.run_case(d)
        self.assertIn('2\t界😄\r' + er.TRAILER, r.text)
        self.assertEqual(len(r.after_rows), 2)
        d = case(new='', old_cut='2\tcomplete', cr='\r', remains='3\tlast\r\n')
        d['sources']['pkg/a.py'] += 'last\r\n'
        r = self.run_case(d)
        self.assertEqual(len(r.before_rows), 2)
        self.assertEqual(len(r.after_rows), 3)

    def test_gap_and_delimiter_text(self):
        d = case(new='```', remains='\n... (gap) ...\n\n4\t# note\n')
        d['sources']['pkg/a.py'] += 'removed\n# note\n'
        self.assertEqual(self.run_case(d).after_rows, (('pkg/a.py',1),('pkg/a.py',2),('pkg/a.py',4)))

    def test_exact_nonmonotone_tokens(self):
        d = case(remains='3\tnext\n4\tlast\n')
        d['sources']['pkg/a.py'] += 'next\nlast\n'
        d['count_tokens'] = lambda t: 2_000_000 if '3\tnext' in t and '4\tlast' not in t else len(t)
        self.assertEqual(len(self.run_case(d).after_rows), 4)
        d['count_tokens'] = lambda t: 2_000_000 if '4\tlast' in t else len(t)
        self.assertEqual(len(self.run_case(d).after_rows), 3)

    def test_each_budget_can_independently_block(self):
        for q,new in [('a'*60,'界'*40),('界'*60,'🙂'*40),('🙂'*60,'a'*80)]:
            d = case(query=q, new=new)
            d['count_tokens'] = lambda t: 1
            self.run_case(d, 'budgets')
        for raw in (True,False):
            d = case()
            d['count_tokens'] = lambda s: int((s.endswith('\n') == raw) and '2\tfinish' in s)
            self.run_case(d, 'budgets')
        self.run_case(case(new='x'*10000), 'budgets')

    def test_no_improvement(self):
        self.run_case(case(new='', old_cut='2\tcomplete'), 'no_new_row')
        self.run_case(case(new='', old_cut='2\tcomplete', remains='1\tbefore\n'), 'no_new_row')
        d = case()
        d['exploration'] = d['exploration'].replace('g'*1000, 'a', 1)
        d['hook'] = er.OPENING + d['exploration'] + er.CLOSING
        self.assertEqual(len(self.run_case(d,'uncut').before_rows), 2)

    def test_unsafe_source(self):
        for path in ('/a.py','../a.py','a/./f.py','x//a.py','C:/a.py','x\\a.py'):
            self.run_case(case(path=path),'unsafe_path')
        self.run_case(dict(case(), sources={'wrong/a.py':'before\nfinish'}), 'missing_path')
        self.run_case(dict(case(), sources={'pkg/a.py':'obsolete\nfinish'}), 'stale_row')
        self.run_case(case(remains='99\tinvalid\n'), 'stale_row')
        self.run_case(case(remains='unverified source text\n'), 'unexpected_source_text')
        self.run_case(case(remains='00\tbad\n'), 'unexpected_source_text')
        d = case(extra=block('bad.go','1\tbad').replace('```go','```rust'))
        d['sources']['bad.go'] = 'bad'
        self.run_case(d,'wrong_fence')
        self.run_case(case(extra='```python\n1\tbad\n```\n'),'source_layout')
        self.run_case(case(extra=er.SECTION), 'source_section')

    def test_no_recoverable_echo(self):
        self.run_case(case(query='abc:counter',full_echo='abc.counter'),'not_literal')
        self.run_case(case(query='word/24 end',full_echo='word end'),'not_literal')
        self.run_case(case(query='x <system-reminder>memo</system-reminder> y',full_echo='x \n y'),'not_literal')
        self.run_case(case(extra='\n'+er.LEAD+'duplicate**\n'),'ambiguous_header')
        self.run_case(dict(case(),query='different'), 'ambiguous_header')
        self.run_case(dict(case(),query='  '),'empty_query')
        self.run_case(dict(case(),exploration=None),'no_exploration')
        self.run_case(dict(case(),hook='\n '),'silent')
        self.run_case(dict(case(),hook='symbol list'),'wrapper')
        self.run_case(dict(case(),hook=case()['hook'].replace('gg','zz',1)),'prefix_mismatch')

    def test_limits_and_bad_inputs(self):
        d = case()
        self.run_case(dict(d,hook='x'*32769),'hook_size')
        self.run_case(dict(d,query='x'*32769),'input_size')
        self.run_case(dict(d,exploration='x'*262145),'input_size')
        self.run_case(dict(d,hook='\ud800'),'invalid_unicode')
        self.run_case(dict(d,exploration='x'*8999+'🙂'),'split_surrogate')
        self.run_case(dict(d,sources={'pkg/a.py':'x\n'*200001}),'source_size')
        for result in (-1,True,1.0,None):
            self.run_case(dict(d,count_tokens=lambda s:result),'counter_error')
        def explode(s):
            if 'finish' in s:
                raise ValueError('not shown')
            return 1
        self.run_case(dict(d,count_tokens=explode),'counter_error')


if __name__ == '__main__':
    unittest.main()
