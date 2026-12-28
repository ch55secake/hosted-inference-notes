"""Order-only advisory for an uninstrumented client. One instance per stretch.

The caller identifies successful patches, pending checks and final notices.
Use unique, nonempty job keys. Reset on a report, a missed event, or any other
boundary where the association is no longer known. No exit code is changed.
"""


class Pending:
    def __init__(self):
        self.reset()

    def reset(self):
        self._launch = {}
        self._known = set()
        self._generation = 0

    def started(self, key):
        if type(key) is not str or not key or key in self._known:
            raise ValueError("missing or repeated job key")
        self._known.add(key)
        self._launch[key] = self._generation

    def changed(self):
        self._generation += 1

    def finished(self, key):
        if type(key) is not str or key not in self._launch:
            return "unlinked"
        then = self._launch.pop(key)
        return "intervening edit" if then != self._generation else "no edit observed"
