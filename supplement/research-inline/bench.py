"""Local fixture-only measurements with persistent socket pairs and real file opens.

Accepts no archive inputs. All files are generated under a fresh private
directory beside this script. The worker can access only its fixed map.
"""

import json
import select
import socket
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from time import perf_counter_ns, sleep

from vectors import CAP, Read, decode, groups, render, select_rows, serve, wire

HERE = Path(__file__).resolve().parent
MODES = (
    "direct",
    "resident",
    "serial",
    "parallel",
    "pipeline",
    "whole",
    "path",
    "vector",
    "shared",
    "fanout",
)
CONDITIONS = ("small", "slices", "mixed", "large", "last_slow", "all_slow")
N = 48
WARM = 4
SEED = 261238
LANES = 4


def fixture(root, condition):
    assert condition in CONDITIONS
    files = {}
    delays = {}
    ops = []
    for idx in range(8):
        sliced = condition == "slices" or (condition == "mixed" and idx >= 4)
        path = "/fixture/shared" if sliced else f"/fixture/item{idx}"
        k = Read(
            f"item{idx}",
            path,
            1 + idx * 1024 if sliced else None,
            64 if sliced else None,
        )
        ops.append(k)
        if path in files:
            continue
        rows = 8192 if sliced else 512 if condition == "large" else 16
        width = 96 if condition == "large" else 64
        data = (
            "\n".join(f"{idx}-{row:05d}".ljust(width - 1, "x") for row in range(rows))
            + "\n"
        )
        ref = root / f"slot{idx}"
        ref.write_bytes(data.encode())
        files[path] = ref
        if condition == "last_slow" and idx == 7:
            delays[path] = 0.002
        if condition == "all_slow":
            delays[path] = 0.001
    return ops, files, delays


class Service:
    def __init__(self, files, delays, pool):
        self.files = files
        self.delays = delays
        self.stats = Counter()
        self.pool = pool
        self.lock = Lock()

    def reset(self):
        self.stats.clear()

    def check(self, r):
        self.stats["checks"] += 1
        return r.path in self.files

    def load(self, path):
        with self.lock:
            self.stats["loads"] += 1
        if path in self.delays:
            sleep(self.delays[path])
        return self.files[path].read_bytes().decode()

    def get(self, frame):
        self.stats["calls"] += 1
        flag, reads = json.loads(frame)
        ops = [Read(*item) for item in reads]
        answer = serve(
            ops,
            self.check,
            self.load,
            flag != 0,
            encoded=True,
            map_load=self.pool.map if flag == 2 else map,
        )
        self.stats["bytes"] += len(frame) + len(answer) + 1
        return answer + b"\n"

    def run(self, conn):
        with conn, conn.makefile("rb") as stream:
            while frame := stream.readline(CAP + 1):
                conn.sendall(self.get(frame))


class Lanes:
    def __init__(self, files, delays):
        self.clients = []
        self.readers = {}
        self.workers = []
        self.threads = []
        self.pool = ThreadPoolExecutor(max_workers=LANES)
        for _ in range(LANES):
            client, other = socket.socketpair()
            self.clients.append(client)
            self.readers[client] = client.makefile("rb")
            service = Service(files, delays, self.pool)
            self.workers.append(service)
            thread = Thread(target=service.run, args=(other,), daemon=True)
            thread.start()
            self.threads.append(thread)

    def close(self):
        for client in self.clients:
            self.readers[client].close()
            client.close()
        for thread in self.threads:
            thread.join(timeout=2)
            assert not thread.is_alive()
        self.pool.shutdown()

    def run(self, ops, mode):
        assert mode in MODES and ops
        for worker in self.workers:
            worker.reset()
        receipts = {}
        times = []

        def consume(group, data):
            values = decode(group, data, whole_only=mode in ("whole", "path"))
            for r in group:
                receipts[r.key] = render(r, *values[r.key])
                times.append((r.key, perf_counter_ns() - start))

        start = perf_counter_ns()
        if mode in ("direct", "resident"):
            s = self.workers[0]
            cache = {}
            for r in ops:
                if not s.check(r):
                    raise PermissionError
                if r.path in cache:
                    lines = cache[r.path]
                else:
                    lines = s.load(r.path).split("\n")
                    if mode == "resident":
                        cache[r.path] = lines
                _, n, body = select_rows(r, lines)
                receipts[r.key] = render(r, n, body)
                times.append((r.key, perf_counter_ns() - start))
        else:
            policy = mode if mode in ("whole", "path", "shared", "vector") else "single"
            if mode == "fanout":
                policy = "shared"
            packets = groups(ops, policy)
            queue = deque()
            for group in packets:
                flag = 2 if mode == "fanout" else int(policy in ("shared", "path"))
                payload = wire([flag, [r.request for r in group]]) + b"\n"
                queue.append((group, payload))
            if mode == "pipeline":
                # Eight independently framed logical operations in one client write.
                client = self.clients[0]
                client.sendall(b"".join(frame for _, frame in queue))
                for group, _ in queue:
                    consume(group, self.readers[client].readline(CAP + 2)[:-1])
            elif mode == "serial" or len(queue) == 1:
                client = self.clients[0]
                for group, frame in queue:
                    client.sendall(frame)
                    consume(group, self.readers[client].readline(CAP + 2)[:-1])
            else:
                current = {}
                idle = list(self.clients)
                while current or queue:
                    while idle and queue:
                        client = idle.pop()
                        group, frame = queue.popleft()
                        client.sendall(frame)
                        current[client] = group
                    ready, _, _ = select.select(list(current), [], [], 10)
                    if not ready:
                        raise TimeoutError("fixture stalled")
                    for client in ready:
                        consume(
                            current.pop(client),
                            self.readers[client].readline(CAP + 2)[:-1],
                        )
                        idle.append(client)
        ordered = [receipts[r.key] for r in ops]
        end = perf_counter_ns() - start
        stats = sum((s.stats for s in self.workers), Counter())
        assert stats["checks"] == len(ops)
        assert len(receipts) == len(ops)
        return ordered, [
            times[0][1],
            dict(times)[ops[0].key],
            end,
            stats["calls"],
            stats["loads"],
            stats["bytes"],
        ]


def sample(n=N, warm=WARM):
    rng = Random(SEED)
    out = {}
    for condition in CONDITIONS:
        with TemporaryDirectory(dir=HERE) as folder:
            ops, files, delays = fixture(Path(folder), condition)
            host = Lanes(files, delays)
            try:
                expected, _ = host.run(ops, "direct")
                obs = []
                for block in range(-warm, n):
                    order = list(MODES)
                    rng.shuffle(order)
                    record = {}
                    for mode in order:
                        actual, stats = host.run(ops, mode)
                        assert expected == actual
                        record[mode] = stats
                    if block >= 0:
                        obs.append(
                            [list(map(MODES.index, order)), [record[k] for k in MODES]]
                        )
                out[condition] = obs
            finally:
                host.close()
    return out


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Use assertions")
    print(json.dumps(sample(), separators=(",", ":")))
