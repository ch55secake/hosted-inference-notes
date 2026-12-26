"""In-memory examples for six CPython library repairs. Doctest examples are data."""

import functools
import types


def _twice(value):
    """Double a value.
    >>> _twice(5)
    10
    """
    return value * 2


def _alias_example(m, i):
    options, prefixes, kwargs = [
        (("-d", "-dry-run"), "-", {}),
        (("-d", "--dry-run"), "-", {}),
        (("-output", "-o"), "-", {}),
        (("-a", "-b", "-batch-size"), "-", {}),
        (("-x", "-extra", "--expanded-name"), "-", {}),
        (("-n", "-name", "-nickname"), "-", {}),
        (("-s", "-size", "--scale", "--span"), "-", {}),
        (("-a", "-b"), "-", {}),
        (("-m", "-max-width"), "-", {"dest": "cols"}),
        (("+b", "+background"), "+", {}),
        (("/l", "/log-level", "++verbose"), "/+", {}),
        (("-v", "-verbose"), "-", {"action": "store_true"}),
    ][i]
    parser = m.ArgumentParser(
        prog="tool", add_help=False, color=False, prefix_chars=prefixes,
        formatter_class=lambda prog: m.HelpFormatter(prog, width=80),
    )
    return lambda: parser.add_argument(*options, **kwargs).dest


def _wrap_example(m, i):
    green = "\x1b[32m"
    bold = "\x1b[1m"
    reset = "\x1b[0m"
    text, width = [
        (f"set {green}green{reset} flag", 14),
        (f"set {green}green{reset} flag", 25),
        (f"set {green}green{reset} flag", 9),
        (f"{bold}mode{reset} is {green}bright{reset} green", 10),
        ("one   two\tthree\nfour", 9),
        (f"{green}spring rain{reset} today", 8),
        (f"run {green}{reset} now", 7),
        (f"{green}{reset}", 6),
        (f"{green}alphabetical{reset} order", 6),
        (f"move {bold}blue-green{reset} up", 10),
        (f" {green}on{reset} \t  and   {bold}off{reset} ", 6),
        (f"one {bold}two{reset} three four five", 12),
    ][i]
    formatter = m.HelpFormatter("paint", width=80)
    # Provide the color-aware formatter behavior without requiring a terminal.
    formatter._cached_decolor = m._colorize.decolor
    return lambda: formatter._split_lines(text, width)


def _tail_example(m, i):
    expected, actual = [
        ([1, 4], [1, 4, 8, 8]),
        ([1, 4], [1, 4, 8]),
        ([2, 2, 3, 3, 5], []),
        ([], ["a", "a", "b", "c", "c"]),
        ([], []),
        ([0, 0, 1, 2, 2, 3, 3], [0, 1]),
        ([1, 1, 3], [1, 2, 2, 3, 4, 4, 9, 9]),
        ([1, 2, 2, 3], [1, 1, 2, 3, 3]),
        ([-4, -4, -1], [0, 0, 7, 7]),
        (["a", "b", "b", "c"], ["b", "b", "d"]),
        ([[1], [2], [2], [3], [3]], [[1]]),
        ([1, 3, 3, 5, 6, 6], [2, 2, 4, 4]),
    ][i]
    return lambda: m.sorted_list_difference(expected, actual)


def _counts_example(m, i):
    n = float("nan")
    other = float("nan")
    actual, expected = [
        ([[], n], [[]]),
        ([[], 7], [[]]),
        ([[]], [n, [], n]),
        ([n, n, []], [[], n, n]),
        ([n, []], [other, []]),
        ([n, n, n, {}], [n, {}]),
        ([[], n], [n, [], n]),
        ([n, [2], other, n], [other, [2], n]),
        ([n, [4], 8, 8], [[4], 8, other]),
        ([[1], [1], [2]], [[2], [1]]),
        ([{}, "red", n], [n, "red", {}]),
        ([[], 0, False, n], [[], 0, 0, n, other, other]),
    ][i]
    return lambda: m._count_diff_all_purpose(actual, expected)


def _strings_example(m, i):
    body = "\n>>> 4 + 5\n9\n"
    text, leading, previous = [
        (body, 2, ""),
        (body, None, ""),
        ("\n\n\n>>> 7\n7\n", 4, ""),
        ("Addition.\n>>> 6 + 3\n9\n", 1, ""),
        ("\n  \n  >>> 3 + 2\n  5\n", 0, ""),
        ("\n>>> 4 + 5\n9\n\n", 1, "\n>>> 4 + 5\n10\n\n"),
        ("\nDemo\n>>> 8\n8\n", 3, "\nDemo\n>>> 7\n7\n"),
        ("\n>>> 3\n3\n>>> 5\n5\n", 2, "\n>>> 3\n3\n>>> 6\n6\n"),
        ("Short example.", 1, ""),
        ("\n  \n\n", 3, ""),
        ("\n>>> 6 * 4\n24\n", 6, ""),
        ("\nFirst line\n\n>>> 42\n42\n", 1, "\nFirst line\n\n>>> 0\n0\n"),
    ][i]
    source = None
    if leading is not None:
        prefix = "# notes\n" * leading
        if previous:
            prefix += 'earlier = """' + previous + '"""\n'
        source = (prefix + '__test__ = {"sum": """' + text + '"""}\n').splitlines(True)
    finder = m.DocTestFinder()
    return lambda: finder._get_test(text, "sheet.__test__.sum", None, {}, source).lineno


def _cached_example(m, i):
    # A synthetic module places the definition at its real source offset.
    # Supply source explicitly so the finder never consults the filesystem.
    first = _twice.__code__.co_firstlineno
    gap = [0, 0, 1, 3, 2, 1, 4, 0, 0, 5, 3, 2][i]
    source = ["\n"] * (first - 1) + ["def _twice(value):\n"] + ["\n"] * gap + [
        '    """Double a value.\n',
        "    >>> _twice(5)\n",
        "    10\n",
        '    """\n',
        "    return value * 2\n",
    ]
    cached = functools.cache(_twice)
    bounded = functools.lru_cache(maxsize=4)(_twice)
    obj, lines = [
        (cached, source),
        (_twice, source),
        (bounded, source),
        (functools.cached_property(_twice), source),
        (property(_twice), source),
        (property(cached), source),
        (types.MethodType(bounded, object()), source),
        (cached, None),
        (functools.cached_property(_twice), None),
        (functools.cached_property(bounded), source),
        (types.MethodType(_twice, object()), source),
        (functools.cache(bounded), source),
    ][i]
    finder = m.DocTestFinder()
    return lambda: finder._get_test(obj, "sheet.twice", None, {}, lines).lineno


def example(key, m, i):
    factories = {
        "c_alias": _alias_example,
        "c_wrap": _wrap_example,
        "c_tail": _tail_example,
        "c_counts": _counts_example,
        "c_strings": _strings_example,
        "c_cached": _cached_example,
    }
    return factories[key](m, i)
