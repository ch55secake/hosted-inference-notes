"""Independent public API probes. Each invocation receives its own module."""

import functools


_FLAGS = {
    "plain member": ("grant", "EDIT"),
    "wide bit": ("grant", "ADMIN"),
    "alias": ("grant", "READ"),
    "unnamed zero": ("grant", 0),
    "named zero": ("named", 0),
    "defined pair": ("named", 3),
    "derived pair": ("grant", 3),
    "three bits": ("grant", (1 << 70) | 3),
    "complement": ("invert", 1),
    "custom value property": ("display", 1),
    "custom value pair": ("display", 3),
    "keep known": ("keep", 1),
    "keep mixed": ("keep", 11),
    "keep unknown": ("keep", 8),
    "keep numeric name": ("keep", "2FA"),
    "conform strips extra bit": ("conform", 13),
    "int member": ("int", 2),
    "int zero": ("int", 0),
    "int known pair": ("int", 5),
    "int with unknown bits": ("int", 25),
    "bound repr": ("bound", 3),
}


def _flags(m, label):
    kind, value = _FLAGS[label]
    if kind == "display":
        class Display(m.Flag):
            __module__ = "company.views"
            LEFT = 1
            RIGHT = 2

            @property
            def value(self):
                return hex(self._value_)

        return m.global_flag_repr(Display(value))
    base = m.IntFlag if kind == "int" else m.Flag
    bits = {"EDIT": 2, "VIEW": 1, "READ": 1, "ADMIN": 1 << 70}
    if kind == "named":
        bits.update(NONE=0, BOTH=3)
    if kind == "keep":
        bits["2FA"] = 4
    if kind in ("int", "conform"):
        bits["AUDIT"] = 4
    boundary = {"keep": m.KEEP, "conform": m.CONFORM}.get(kind)
    module = "rules" if kind == "named" else "company.auth.rules"
    grant = base("Grant", bits, module=module, boundary=boundary)
    member = grant[value] if isinstance(value, str) else grant(value)
    if kind == "invert":
        member = ~member
    if kind == "bound":
        grant.__repr__ = m.global_flag_repr
        return repr(member)
    return m.global_flag_repr(member)


_WRAPPED = (
    "static target", "nested adapters", "inherited adapter", "metaclass adapter",
    "static positional only", "static keyword only", "static no receiver",
    "partial target", "callable target", "ordinary decorator", "class target",
    "outer static", "outer class", "explicit signature", "follow disabled",
    "plain follow disabled", "new wraps static", "new wraps builtin",
    "init wraps builtin", "inherited builtin", "builtin follow disabled",
)


def _wrapped(m, label):
    def initialize(receiver, directory, /, limit=6, *, active=True):
        pass

    def adapt(target):
        @functools.wraps(target)
        def adapter(receiver, *values, trace=False, **options):
            return target(receiver, *values, **options)
        return adapter

    def public(owner, user, *, role="guest"):
        pass

    class Initializer:
        def __call__(self, receiver, user, *, token=None):
            pass

    def adapter_type(init, parent=object):
        class Widget(parent):
            __init__ = init
        return Widget

    method = adapt(staticmethod(initialize))
    follow = not label.endswith("follow disabled")
    if label == "metaclass adapter":
        class Factory(type):
            __call__ = method
        class Widget(metaclass=Factory):
            pass
    elif label == "inherited adapter":
        class Widget(adapter_type(method)):
            pass
    elif label == "new wraps static":
        class Widget:
            __new__ = method
    elif label == "new wraps builtin":
        class Widget:
            __new__ = adapt(object.__new__)
            __init__ = initialize
    elif label == "inherited builtin":
        Widget = adapter_type(adapt(list.__init__), list)
    else:
        if label == "nested adapters":
            method = adapt(method)
        elif label == "static positional only":
            method = adapt(staticmethod(lambda owner, item, /: None))
        elif label == "static keyword only":
            method = adapt(staticmethod(lambda self, *, flag=False: None))
        elif label == "static no receiver":
            method = adapt(staticmethod(lambda: None))
        elif label == "partial target":
            method = adapt(functools.partial(public, role="reader"))
        elif label == "callable target":
            method = adapt(Initializer())
        elif label in ("ordinary decorator", "plain follow disabled"):
            method = adapt(initialize)
        elif label == "class target":
            method = adapt(classmethod(initialize))
        elif label == "outer static":
            method = staticmethod(adapt(initialize))
        elif label == "outer class":
            method = classmethod(adapt(initialize))
        elif label == "explicit signature":
            method.__signature__ = m.signature(public)
        elif label in ("init wraps builtin", "builtin follow disabled"):
            method = adapt(object.__init__)
        Widget = adapter_type(method)
    return str(m.signature(Widget, follow_wrapped=follow))


_EQUALITY = (
    "raising", "false with side effect", "claims equal", "not implemented",
    "inherited call", "static call", "class call", "callable with text signature",
    "partial", "wrapped", "no unwrap", "explicit signature", "bound call",
    "custom metaclass", "metaclass with init", "type", "object", "list",
    "builtin", "method descriptor", "bound builtin", "plain class",
)


def _equality(m, label):
    comparisons = []

    def compare(self, other):
        comparisons.append("type" if other is type else "object" if other is object else "other")
        if label == "false with side effect":
            return False
        if label == "claims equal":
            return True
        if label == "not implemented":
            return NotImplemented
        raise RuntimeError("comparison attempted")

    class Task:
        __eq__ = compare

        def __repr__(self):
            return "Task()"

        def __call__(self, path, /, repeat=3, *, quiet=True):
            pass

    class Derived(Task):
        pass

    class Static(Task):
        @staticmethod
        def __call__(first, /, *more):
            pass

    class ClassCall(Task):
        @classmethod
        def __call__(cls, key, **values):
            pass

    class Meta(type):
        __eq__ = compare

    class WithInit(metaclass=Meta):
        def __init__(self, label, /, value=0):
            pass

    class Factory(Meta):
        def __call__(cls, number, *, debug=False):
            pass

    class Constructed(metaclass=Factory):
        pass

    obj = Task()
    if label == "callable with text signature":
        obj.__text_signature__ = "(entry, /, limit=4)"
    elif label == "partial":
        obj = functools.partial(obj, "root", quiet=False)
    elif label == "wrapped":
        obj = functools.wraps(obj)(lambda *args: None)
    elif label == "no unwrap":
        obj.__wrapped__ = len
    elif label == "explicit signature":
        obj.__signature__ = m.signature(lambda *, tag="ok": None)
    else:
        obj = {
            "inherited call": Derived(), "static call": Static(), "class call": ClassCall(),
            "bound call": obj.__call__, "custom metaclass": Constructed,
            "metaclass with init": WithInit, "type": type, "object": object,
            "list": list, "builtin": len, "method descriptor": list.insert,
            "bound builtin": {}.get, "plain class": Task,
        }.get(label, obj)
    sig = m.signature(obj, follow_wrapped=label != "no unwrap")
    return str(sig), tuple(comparisons)


# Signature, positional inputs and keyword inputs. Also inspect the results
# after defaults are inserted, especially when a name occurs again in **kw.
_BINDING = {
    "required collision": ("basic", (), {"token": 7}),
    "extra before collision": ("basic", (), {"extra": 1, "token": None}),
    "missing without collision": ("basic", (), {"extra": 1}),
    "already supplied": ("basic", (8,), {"token": 7}),
    "required without kwargs": ("fixed", (), {"path": "p"}),
    "default without kwargs": ("fixed_default", (), {"level": 2}),
    "default with kwargs": ("optional", (), {"token": 11}),
    "default and explicit positional": ("optional", (4,), {"token": 5}),
    "omitted default": ("optional", (), {}),
    "first of pair": ("pair", (), {"host": "h", "port": 80}),
    "second of pair": ("pair", ("h",), {"port": 80, "retry": True}),
    "pair both supplied": ("pair", ("h", 80), {"host": "b", "port": 81}),
    "default second of pair": ("optional_port", ("h",), {"port": 80}),
    "two defaults": ("defaults", (), {"host": "b", "port": 80}),
    "required before variadic": ("mixed", (), {"data": 4, "urgent": True}),
    "ordinary duplicate": ("mixed", (2, "ok"), {"label": "x"}),
    "variadic and collision": ("mixed", (2, "x", 4, 5), {"data": 1, "urgent": True}),
    "missing required keyword": ("keyword", (), {"source": "a"}),
    "keyword present": ("keyword", (), {"source": "a", "target": "b"}),
    "partial collision": ("basic", (), {"token": 42}),
    "partial omission": ("basic", (), {"custom": True}),
    "partial default": ("optional", (), {"token": 4}),
    "builtin positional only": ("builtin", (), {"obj": [1]}),
}


def _binding(m, label):
    signatures = {
        "basic": lambda token, /, **kw: None,
        "fixed": lambda path, /, mode="r": None,
        "fixed_default": lambda level=3, /: None,
        "optional": lambda token=None, /, **kw: None,
        "pair": lambda host, port, /, *, retry=False, **kw: None,
        "optional_port": lambda host, port=22, /, **kw: None,
        "defaults": lambda host="", port=22, /, **kw: None,
        "mixed": lambda data, /, label="copy", *items, urgent=False, **kw: None,
        "keyword": lambda source, /, *, target, **kw: None,
        "builtin": len,
    }
    name, args, kw = _BINDING[label]
    signature = m.signature(signatures[name])
    bind = signature.bind_partial if label.startswith("partial ") else signature.bind
    bound = bind(*args, **kw)
    before = bound.arguments.copy()
    bound.apply_defaults()
    return before, bound.arguments, bound.args, bound.kwargs


_TYPE = (
    "classmethod type", "staticmethod type", "class with function", "inherited class",
    "class with None", "self wrapped class", "metaclass property", "chain to property",
    "chain to class", "chain to classmethod", "stop before type", "trace to type",
    "stop at root", "stop at middle", "trace ordinary", "trace class",
    "function chain", "classmethod instance", "staticmethod instance", "plain object",
    "unhashable wrapper", "ordinary cycle", "falsey callback",
)


def _type(m, label):
    def leaf():
        pass

    class Exposed:
        __wrapped__ = leaf

    class Child(Exposed):
        pass

    class Null:
        __wrapped__ = None

    class Self:
        pass
    Self.__wrapped__ = Self

    class Guard(type):
        @property
        def __wrapped__(cls):
            raise RuntimeError("read a type descriptor")

    class Guarded(metaclass=Guard):
        pass

    class Box:
        __hash__ = None

        def __repr__(self):
            return "Box()"

    box = Box()
    box.__wrapped__ = box if label == "ordinary cycle" else leaf

    def middle():
        pass

    def outer():
        pass

    middle.__wrapped__ = {
        "chain to property": Guarded, "chain to class": Child,
        "chain to classmethod": classmethod, "trace to type": Exposed,
        "stop before type": Guarded,
    }.get(label, leaf)
    outer.__wrapped__ = middle
    root = {
        "classmethod type": classmethod, "staticmethod type": staticmethod,
        "class with function": Exposed, "inherited class": Child,
        "class with None": Null, "self wrapped class": Self,
        "metaclass property": Guarded, "trace class": Exposed,
        "classmethod instance": classmethod(leaf), "staticmethod instance": staticmethod(leaf),
        "plain object": 8, "unhashable wrapper": box, "ordinary cycle": box,
    }.get(label, outer)
    visited = []

    def stop(current):
        visited.append(current.__name__)
        if label == "stop at root":
            return current is outer
        return label in ("stop at middle", "stop before type") and current is middle

    callback = stop if label.startswith(("stop ", "trace ")) else None
    if label == "falsey callback":
        class Predicate:
            def __bool__(self):
                return False

            def __call__(self, current):
                visited.append(current.__name__)
                return current is middle

        callback = Predicate()
    result = m.unwrap(root, stop=callback)
    return getattr(result, "__name__", type(result).__name__), tuple(visited)


_DISPATCH = {
    "unbound int": ("Router", "route", 12),
    "bound int": ("router", "route", 12),
    "unbound int subclass": ("Router", "route", False),
    "unbound static registration": ("Router", "route", "x"),
    "bound static registration": ("router", "route", "x"),
    "unbound class registration": ("Router", "route", b"x"),
    "bound class registration": ("router", "route", b"x"),
    "unbound fallback": ("Router", "route", None),
    "bound fallback": ("router", "route", None),
    "inherited class registration": ("Sub", "route", b"y"),
    "inherited instance registration": ("sub", "route", b"y"),
    "inherited int": ("Sub", "route", 17),
    "falsey instance": ("sub", "route", 11),
    "inherited static": ("Sub", "route", "t"),
    "prebound handler": ("Router", "route", 1.5),
    "prebound instance handler": ("router", "route", 1.5),
    "unbound union": ("Router", "route", (2, 5)),
    "bound union": ("router", "route", [3]),
    "class generic via class": ("Sub", "by_class", 6),
    "class generic via instance": ("sub", "by_class", 7),
    "class generic fallback": ("Router", "by_class", None),
    "static generic via class": ("Router", "by_static", 4),
    "static generic via instance": ("router", "by_static", 5),
    "static generic fallback": ("Router", "by_static", "other"),
    "no positional input": ("router", "route", None),
}


def _dispatch(m, label):
    class Handler:
        def handle(self, item, *more, **options):
            return "prebound", type(self).__name__, item, more, options

    class Router:
        def __repr__(self):
            return type(self).__name__ + "()"

        @m.singledispatchmethod
        def route(self, item, *more, **options):
            return "default", type(self).__name__, item, more, options

        @route.register(int)
        def number(self, item, *more, **options):
            return "number", type(self).__name__, item, more, options

        @route.register(str)
        @staticmethod
        def text(item, *more, **options):
            return "text", item, more, options

        @route.register(bytes)
        @classmethod
        def binary(cls, item, *more, **options):
            return "binary", cls.__name__, item, more, options

        @route.register(list | tuple)
        def sequence(self, item, *more, **options):
            return "sequence", type(self).__name__, item, more, options

        @m.singledispatchmethod
        @classmethod
        def by_class(cls, item, *more, **options):
            return "class default", cls.__name__, item, more, options

        @by_class.register(int)
        @classmethod
        def integer(cls, item, *more, **options):
            return "class int", cls.__name__, item, more, options

        @m.singledispatchmethod
        @staticmethod
        def by_static(item, *more, **options):
            return "static default", item, more, options

        @by_static.register(int)
        @staticmethod
        def count(item, *more, **options):
            return "static int", item, more, options

    class Sub(Router):
        def __bool__(self):
            return False

    Router.route.register(float, Handler().handle)
    owner, method, value = _DISPATCH[label]
    access = {"Router": Router, "router": Router(), "Sub": Sub, "sub": Sub()}[owner]
    lookup = getattr(access, method)
    if label == "no positional input":
        return lookup(item=1)
    args = (access(), value) if isinstance(access, type) and method == "route" else (value,)
    if label in ("bound int", "unbound int"):
        return lookup(*args)
    return lookup(*args, "tail", priority=2)


_SUITES = {
    "flags": (_FLAGS, _flags),
    "wrapped": (_WRAPPED, _wrapped),
    "equality": (_EQUALITY, _equality),
    "binding": (_BINDING, _binding),
    "type": (_TYPE, _type),
    "dispatch": (_DISPATCH, _dispatch),
}


def cases(key):
    return list(_SUITES[key][0])


def probe(key, m, param):
    return _SUITES[key][1](m, param)
