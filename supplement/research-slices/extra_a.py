"""Independent, labelled inputs for differential checks on CPython 3.15."""

from collections import OrderedDict
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from math import inf, nan
from sys import float_info
from types import MappingProxyType, SimpleNamespace


_WRAPS = {
    "one blank fills line": ("cat marigolds", 4, {}),
    "multiple blanks fill line": ("a b   amaryllis", 6, {}),
    "interior blanks survive": ("a  b crocuses", 5, {}),
    "leading spaces survive": ("  ivy lavender", 6, {}),
    "spaces only before word": ("    lavender", 4, {}),
    "expanded tab fills line": ("a\tbluebells", 4, dict(tabsize=4)),
    "unexpanded tab fills line": (
        "red\tlavender", 4, dict(expand_tabs=False, replace_whitespace=False)
    ),
    "newline retained as whitespace": ("ash\nhoneysuckle", 4, dict(replace_whitespace=False)),
    "sentence spacing": ("Yes. daffodils", 6, dict(fix_sentence_endings=True)),
    "initial indent": ("oak blackberries", 6, dict(initial_indent="> ")),
    "subsequent indent": ("forest fir evergreens", 6, dict(subsequent_indent="| ")),
    "two line limit": ("thyme nasturtiums", 6, dict(max_lines=2, placeholder="!")),
    "keep spaces": ("tea  peppermints", 5, dict(drop_whitespace=False)),
    "keep long word": ("bee snapdragons", 4, dict(break_long_words=False)),
    "keep both": ("bee snapdragons", 4, dict(drop_whitespace=False, break_long_words=False)),
    "ignore hyphen": ("bee honey-comb", 4, dict(break_on_hyphens=False)),
    "break on hyphen": ("bee honey-comb", 4, {}),
    "one column available": ("tea peppermint", 5, {}),
    "word fits next line": ("tea mint", 4, {}),
    "whitespace only": ("   \t ", 3, {}),
    "one column after indent": ("fern", 3, dict(initial_indent="  ", subsequent_indent="> ")),
}


@dataclass
class Bundle:
    primary_codes: list


_WIDTHS = {
    "list after key": ({"destination": [1, 2, 3, 4]}, 23, {}),
    "escaped key": ({"a'b\nc\t": (10, 20, 30)}, 21, {}),
    "tuple key": ({(1, 2): [10, 20, 30]}, 20, {}),
    "two levels": ({"x": {"medium": [1, 2, 3, 4]}}, 19, dict(indent=2)),
    "zero indent": ({"x": {"medium": [1, 2, 3, 4]}}, 20, dict(indent=0)),
    "siblings": (
        {"head": 0, "some key": [5, 6, 7], "z": [4, 5, 6]}, 19, dict(sort_dicts=False)
    ),
    "prefix does not carry to grandchildren": ({"lots of letters": [[0, 1, 2, 3], [4, 5, 6]]}, 24, {}),
    "exact fit including comma": ({"head": 1, "item": [1, 2, 3]}, 19, {}),
    "one column short": ({"head": 1, "item": [1, 2, 3]}, 18, {}),
    "ordered dict": (OrderedDict([("a", 1), ("b", 2)]), 28, {}),
    "mapping proxy": (MappingProxyType({"a": 1, "b": 2}), 22, {}),
    "namespace": (SimpleNamespace(primary_codes=[1, 2, 3, 4]), 23, {}),
    "dataclass": (Bundle([1, 2, 3, 4]), 23, {}),
    "frozen mapping": (frozendict({"primary_codes": [1, 2, 3]}), 24, {}),
    "digit separators": ({"primary_codes": [15000, 27000]}, 32, dict(underscore_numbers=True)),
    "aligned mapping": ({"destination": [1, 2, 3, 4]}, 23, dict(expand=False)),
    "aligned namespace": (SimpleNamespace(primary_codes=[1, 2, 3]), 30, dict(expand=False)),
    "compact list": ({"name": list(range(10))}, 20, dict(compact=True, expand=False)),
    "short root": ({"code": [1, 2]}, 20, {}),
    "override": ({"description": {"x": 1, "y": 2}}, 23, {}),
    "override skips child": ({"description": [1, 2, 3, 4]}, 20, {}),
}


def _format(m, label):
    obj, width, options = _WIDTHS[label]
    options = {"expand": True, **options}
    if not label.startswith("override"):
        return m.pformat(obj, width=width, **options)

    class Printer(m.PrettyPrinter):
        def _format(self, object, stream, indent, allowance, context, level):
            if label == "override skips child" and object is obj["description"]:
                stream.write("...")
                return
            super()._format(object, stream, indent, allowance, context, level)

    printer = Printer(width=width, **options)
    return printer.pformat(obj), printer.pformat([10, 20, 30])


_PRODUCTS = {
    "small equal factors": (1e-161, 1e-161),
    "two subnormal units": (4e-225, 3e-99),
    "factors reversed": (3e-99, 4e-225),
    "near half a subnormal unit": (2.5e-160, 1e-164),
    "subnormal input": (5e-324, 0.7),
    "unequal decimal factors": (1e-202, 3e-119),
    "subnormal decimal product": (1.23e-158, 4.56e-157),
    "product near 2e-311": (2e-155, 1e-156),
    "upper half of subnormal range": (2.0**-500, 1.3 * 2.0**-523),
    "smallest normal product": (2.0**-511, 2.0**-511),
    # The product is normal but its rounding correction can be subnormal.
    "small normal with correction": (2.0**-510, 1.5 * 2.0**-511),
    "small normal unequal factors": (1.3 * 2.0**-498, 1.5 * 2.0**-524),
    "rescaling boundary": (2.0**-485, 2.0**-485),
    "product rounds to zero": (8e-244, 9e-195),
    "smallest nonzero result": (5e-324, 5e-324),
    "small and large": (float_info.min, float_info.max),
    "overflowing product": (1.5e208, 8.5e135),
    "largest finite result": (float_info.max, float_info.max),
    "zero times large": (0.0, float_info.max),
    "signed zero": (1e-210, -0.0),
    "ordinary irrational": (2.5, 7.0),
}


class Count(int):
    def __repr__(self):
        return f"Count({int(self)})"

    def __str__(self):
        return f"{int(self)} items"


_MEANS = {
    "single negative": (-2,),
    "negative last": (3, 8, -25),
    "first negative wins": (1, -6, -9),
    "negative after zero": (0, 5, -3),
    "negative after nan": (nan, -7),
    "negative infinity": (1.0, -inf),
    "small negative": (-5e-324, 1.0),
    "negative fraction": (Fraction(5, 8), Fraction(-7, 9)),
    "negative decimal": (Decimal("1.25"), Decimal("-8.200")),
    "distinct repr": (Count(2), Count(-4)),
    "generator": (1.0, -0.125, 2.0),
    "empty": (),
    "positive": (4, 9, 6),
    "mixed positive": (Decimal("2.0"), Fraction(1, 2)),
    "zero": (3, 0, 2),
    "negative zero": (-0.0,),
    "infinity and zero": (inf, 0),
    "nan propagates": (3.0, nan),
}


class Reflect:
    def __rpow__(self, base):
        return type(base).__name__, str(base)


class IndexReflect(Reflect):
    def __index__(self):
        return 2


class FloatReflect(Reflect, float):
    pass


class ComplexReflect(Reflect, complex):
    pass


class Decline:
    def __rpow__(self, base):
        return NotImplemented


def _subclass_power(F):
    class Ratio(F):
        def __float__(self):
            raise AssertionError("unexpected float conversion")

    return Ratio(2, 7) ** Reflect()


_POWERS = {
    "reflected exponent": lambda F: F(-7, 6) ** Reflect(),
    "zero reflected": lambda F: pow(F(0), Reflect()),
    "beyond float precision": lambda F: F(2**53 + 1, 2**53) ** Reflect(),
    "index protocol": lambda F: F(4, 9) ** IndexReflect(),
    "fraction subclass": _subclass_power,
    "direct unknown": lambda F: F(3, 7).__pow__(Reflect()),
    "both decline": lambda F: F(2, 11) ** Decline(),
    "unsupported decimal": lambda F: F(9, 4) ** Decimal("0.5"),
    "unsupported text": lambda F: F(2, 3) ** "2",
    "positive integer": lambda F: F(-2, 7) ** 3,
    "negative integer": lambda F: F(-2, 7) ** -3,
    "zero to negative": lambda F: F(0) ** -2,
    "boolean": lambda F: F(8, 3) ** False,
    "integral fraction": lambda F: F(4, 9) ** F(-6, 3),
    "fractional root": lambda F: F(4, 9) ** F(1, 2),
    "negative fractional root": lambda F: F(-4, 9) ** F(1, 2),
    "float": lambda F: F(9, 4) ** 0.5,
    "complex": lambda F: F(2, 5) ** (1 + 2j),
    "float subclass": lambda F: F(1, 3) ** FloatReflect(2),
    "complex subclass": lambda F: F(1, 3) ** ComplexReflect(1j),
    "modulo": lambda F: F(2, 3).__pow__(2, 7),
    "reflected fraction": lambda F: 8 ** F(-1, 3),
}


_OPTIONS = {
    "space precedes equals": ((" ", "="), "color light=blue", {}),
    "later equals listed first": (("=", " "), "color light=blue", dict(allow_no_value=True)),
    "space only": ((" ",), "class first second third", {}),
    "space only optional": ((" ",), "class first second\nbare", dict(allow_no_value=True)),
    "repeated spaces": ((" ", ":"), "server   west zone:2", {}),
    "tab delimiter": (("\t", "="), "job\tnew run=2", {}),
    "tab optional": (("\t",), "task\tnew\tproject", dict(allow_no_value=True)),
    "space inside key before tab": (("\t", ":"), "full name\tJane Doe: PhD", {}),
    "tab inside key before space": ((" ", "="), "full\tname Jane Doe=x", {}),
    "nonbreaking space": (("\u00a0", "="), "mode\u00a0read=all", {}),
    "double space": (("  ", "="), "project name  new phase=3", {}),
    "multi character separator": ((" -> ", "="), "job name -> task=run", dict(allow_no_value=True)),
    "regex punctuation": ((" ", "|"), "a b|c d", {}),
    "punctuation first": ((" ", "="), "server=west zone=2", {}),
    "continuation": ((" ", "="), "host local=one\n    second line", {}),
    "inline comment": ((" ", ":"), "port local:42 # note", dict(inline_comment_prefixes=("#",))),
    "repeated option": ((" ", "="), "Host one=1\nhost two=2", {}),
    "multiword default": (("=", ":"), "Full Name = Alice Smith", {}),
    "multiword custom": (("=>",), "API access token => red green", {}),
    "multiword bare": (("=",), "enabled by default", dict(allow_no_value=True)),
    "missing delimiter": ((" ",), "bare", {}),
    "empty value": (("=", ":"), "version name:", dict(allow_no_value=True)),
}


_INPUTS = {
    "fill": _WRAPS,
    "width": _WIDTHS,
    "tiny": _PRODUCTS,
    "mean": _MEANS,
    "power": _POWERS,
    "delimiter": _OPTIONS,
}


def cases(key):
    return list(_INPUTS[key])


def probe(key, m, param):
    value = _INPUTS[key][param]
    if key == "fill":
        text, width, options = value
        return m.wrap(text, width, **options), m.TextWrapper(width, **options).fill(text)
    if key == "width":
        return _format(m, param)
    if key == "tiny":
        return m._sqrtprod(*value)
    if key == "mean":
        data = (x for x in value) if param == "generator" else value
        return m.geometric_mean(data)
    if key == "power":
        result = value(m.Fraction)
        return type(result).__name__, repr(result)
    if key == "delimiter":
        delimiters, body, options = value
        parser = m.ConfigParser(delimiters=delimiters, **options)
        parser.read_string("[room]\n" + body)
        return parser.items("room")
