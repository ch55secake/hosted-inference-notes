"""Deterministic independent endpoint oracle over generated multi-file responses."""
import unittest
import echo_render as er


def counts(text, counter):
    return (len(text.encode('utf-8')), len(text.encode('utf-16-be')) // 2, len(text), counter(text))


def synthetic_counter(text):
    # Deliberately non-monotone across neighboring possible output endpoints.
    return (len(text.encode()) // 5 + 21 * text.count('🌸')
            + 120 * int('END-SENTINEL' in text and 'RESUME' not in text))


def generate():
    body = er.SECTION + '\n'
    rows, sources = [], {}
    for i, (path, language) in enumerate((('a/one.py','python'),('b/one.js','javascript'),
                                          ('c/one.rs','rust'),('d/one.go','go'))):
        body += '**`' + path + '`**\n\n```' + language + '\n'
        lines = ('first', 'Δ', '🌸', '', 'END-SENTINEL', 'RESUME', '  ', 'a\tb', 'end')
        sources[path] = ''
        for n, line in enumerate(lines, 1):
            ending = '\r' if (i+n) % 2 else ''
            sources[path] += line + ending + '\n'
            body += str(n) + '\t' + line + ending
            rows.append((len(body), len(body)-len(ending), (path, n)))
            body += '\n'
        body += '```\n\n'
    return body, rows, sources


class BoundaryReplay(unittest.TestCase):
    def test_independent_candidate_enumeration(self):
        body, rows, sources = generate()
        outcomes = {True:0, False:0}
        for j, (stop, visible, _) in enumerate(rows):
            for cutoff in (max(0, visible-1), visible, stop+1):
                tiny = j % 4 == 0
                query = 'tiny' if tiny else ('Inspect these functions in the project. ' * 4).rstrip()
                heading = '**Exploration: ' + query + '**\n\n'
                missing = 9000 - counts(heading + body[:cutoff],len)[1]
                metadata = 'm' * missing
                full = heading + metadata + body
                prefix = heading + metadata + body[:cutoff]
                outer = ' \u2007' + er.OPENING
                trailer = er.TRAILER + '\n\t'
                raw = outer + prefix + trailer
                old = {key for _, boundary, key in rows if boundary <= cutoff}
                limits = [counts(t,synthetic_counter) for t in (raw,raw.strip())]
                expected, known = raw, old
                # Enumerate in increasing order. Keep the last feasible endpoint.
                for end,_,_ in rows:
                    if end <= cutoff or end > cutoff + len(query):
                        continue
                    found = {key for pos,_,key in rows if pos <= end}
                    if not old < found:
                        continue
                    candidate = outer + '**Exploration: **\n\n' + metadata + body[:end] + trailer
                    budgets = [counts(t,synthetic_counter) for t in (candidate,candidate.strip())]
                    if all(x<=y for a,b in zip(budgets,limits) for x,y in zip(a,b)):
                        expected, known = candidate, found
                got = er.render(query,full,raw,sources,synthetic_counter)
                outcomes[got.changed] += 1
                with self.subTest(row=j, cutoff=cutoff):
                    self.assertEqual(got.text, expected)
                    self.assertEqual(got.before_rows, tuple(sorted(old)))
                    self.assertEqual(got.after_rows, tuple(sorted(known)))
                    self.assertEqual(got.changed, expected!=raw)
        self.assertEqual(sum(outcomes.values()),108)
        self.assertTrue(all(outcomes.values()))


if __name__ == '__main__':
    unittest.main()
