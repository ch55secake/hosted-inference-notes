"""Prepare only the private study directory on a disposable Colab GPU runtime."""

import os
import platform
import shutil
import subprocess
import sys

from runner import BASE, HERE, check_inputs


def run(args, env=None):
    subprocess.run([str(s) for s in args], cwd=BASE, env=env, check=True)


def main():
    print("Verified input", check_inputs(), flush=True)
    card = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,compute_cap",
            "--format=csv,noheader",
        ],
        text=True,
    ).strip()
    print("GPU", card, "libc", platform.libc_ver(), flush=True)
    _name, driver, capability = card.split(", ")
    glibc = tuple(int(n) for n in platform.libc_ver()[1].split("."))
    if glibc < (2, 39) or float(capability) < 7.5 or int(driver.split(".")[0]) < 550:
        raise RuntimeError("Check the MLX CUDA wheel requirements")
    uv = shutil.which("uv")
    if not uv:
        target = BASE / "tools"
        run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--quiet",
                "--disable-pip-version-check",
                "--no-deps",
                "--only-binary=:all:",
                "--target",
                target,
                "uv==0.12.5",
            ]
        )
        uv = target / "bin/uv"
    venv = BASE / "env"
    py = venv / "bin/python"
    if not py.is_file():
        run([uv, "venv", "--python", "3.13.15", venv])
    cuda = "cuda13" if int(driver.split(".")[0]) >= 580 else "cuda12"
    print("Provision", cuda, flush=True)
    run(
        [
            uv,
            "pip",
            "install",
            "--python",
            py,
            "--only-binary",
            ":all:",
            "--require-hashes",
            "--no-progress",
            "-r",
            HERE / (cuda + ".txt"),
        ]
    )
    run([py, "-B", HERE / "runner.py", "hardware"])
    fetch = BASE / "research-address"
    for model, script in (
        ("model", "fetch_model.py"),
        ("model2", "fetch_replication.py"),
    ):
        print("Checking pinned weights", model, flush=True)
        run(
            [py, "-B", "-u", fetch / script, BASE / model],
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )


if __name__ == "__main__":
    main()
