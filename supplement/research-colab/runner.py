"""Verify one CUDA environment and journal the fixed ranking experiment.

This operates in an existing disposable VM. It never creates sessions, sets
a billing project, reads Google account credentials or executes input text.
"""

import argparse
import json
import os
import platform
import subprocess
import sys
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
OUT = BASE / "output"


def check_inputs():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    manifest = (BASE / "input.json").read_bytes()
    for name, expected in json.loads(manifest).items():
        f = BASE / name
        assert f.resolve().is_relative_to(BASE) and not f.is_symlink()
        assert sha256(f.read_bytes()).hexdigest() == expected, name
    return sha256(manifest).hexdigest()


def hardware():
    import mlx.core as mx

    card = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,memory.total,compute_cap",
            "--format=csv,noheader",
        ],
        text=True,
    ).strip()
    assert platform.system() == "Linux" and mx.default_device() == mx.gpu
    x = mx.arange(64, dtype=mx.float32)
    assert mx.sum(x).item() == 2016
    packages = {
        name: version(name) for name in ("mlx", "mlx-lm", "tokenizers", "transformers")
    }
    assert packages["mlx"] == "0.33.0" and packages["mlx-lm"] == "0.32.2"
    return {
        "device": card,
        "default": str(mx.default_device()),
        "packages": packages,
        "python": platform.python_version(),
        "libc": platform.libc_ver(),
    }


def launch(size, resume):
    started = perf_counter()
    index = check_inputs()
    device = hardware()
    print("Checked GPU", json.dumps(device), flush=True)
    sys.path.insert(0, str(BASE))
    from run_identity import digest, record, verify_snapshot

    model = BASE / ("model" if size == "7" else "model2")
    signature = verify_snapshot(model, size)
    OUT.mkdir(exist_ok=True)
    context = {
        "input_sha": index,
        "size": size,
        "snapshot": signature,
        "device": device,
    }
    log = OUT / f"raw-{size}.jsonl"
    extra = OUT / f"environment-{size}.json"
    prefix = OUT / f"active-{size}.json"
    if resume:
        assert json.loads(extra.read_text()) == context
        if log.exists():
            assert log.stat().st_size == 0 or log.read_bytes().endswith(b"\n")
    else:
        assert not log.exists() and not prefix.exists()
        with extra.open("x") as stream:
            print(json.dumps(context, indent=2, sort_keys=True), file=stream)
    params = [
        sys.executable,
        "-u",
        "-B",
        "run.py",
        str(model),
        "../inputs/handles/tasks.jsonl",
        "../inputs/transfer/tasks.jsonl",
        str(log),
    ]
    if resume:
        params.append("--resume")
    env = os.environ.copy()
    env.update(HF_HUB_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
    with subprocess.Popen(
        params,
        cwd=BASE / "research-ranking",
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    ) as job:
        try:
            for line in job.stdout:
                if line.startswith("warmup"):
                    print("Warm-up complete", flush=True)
                elif "of 804 rankings" in line:
                    count = int(line.split()[0])
                    print(
                        size,
                        count,
                        "of 804",
                        round(perf_counter() - started, 1),
                        "s",
                        flush=True,
                    )
                    if not prefix.exists() and count < 804:
                        assert job.poll() is None
                        record("ranking", size, OUT, model)
            if job.wait():
                raise RuntimeError("Ranking process failed")
        except BaseException:
            if job.poll() is None:
                job.terminate()
            raise
    assert log.read_bytes().count(b"\n") == 804
    active = json.loads(prefix.read_text())
    assert active["manifest_sha"] == signature
    print("Closed", size, digest(log), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("task", choices=("audit", "hardware", "7", "4"))
    p.add_argument("--resume", action="store_true")
    a = p.parse_args()
    if a.task == "audit":
        print("Verified input", check_inputs())
    elif a.task == "hardware":
        print(json.dumps(hardware(), sort_keys=True))
    else:
        launch(a.task, a.resume)
