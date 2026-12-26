"""Use the file service adapter with a tiny, immutable set of synthetic text files."""

from types import MappingProxyType

from vectors import Read, dispatch, serve


def run(policy):
    files = MappingProxyType({"/a": "first\nsecond", "/b": "third"})
    ops = [Read("x", "/a", 1, 1), Read("y", "/a", 2, 1), Read("z", "/b")]
    sent, checked, loaded = [], [], []

    def authorize(r):
        checked.append(r.key)
        return r.path in files

    def load(path):
        loaded.append(path)
        return files[path]

    def send(group, share):
        sent.append(len(group))
        return serve(group, authorize, load, share, encoded=True)

    results = dispatch(ops, send, policy=policy)
    return results, (len(sent), len(checked), len(loaded))


if __name__ == "__main__":
    baseline, stats = run("single")
    assert stats == (3, 3, 3)
    for name, want in [
        ("path", (2, 3, 2)),
        ("vector", (1, 3, 3)),
        ("shared", (1, 3, 2)),
    ]:
        got, measured = run(name)
        assert got == baseline and measured == want
    print("One service request, three checks, two loads and three matching results.")
