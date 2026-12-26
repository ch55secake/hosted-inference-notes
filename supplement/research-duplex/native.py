"""Build the optional, local CPython extension into the specified directory."""

import argparse
import subprocess
import sys
import sysconfig
from pathlib import Path


def build(out, compiler):
    name = "gutter_native" + sysconfig.get_config_var("EXT_SUFFIX")
    out.mkdir(parents=True, exist_ok=True)
    options = ["-std=c11", "-Wall", "-Wextra", "-Werror", "-O3", "-fPIC"]
    if sys.platform == "darwin":
        options += ["-bundle", "-undefined", "dynamic_lookup"]
    else:
        options += ["-shared"]
    here = Path(__file__).resolve().parent
    subprocess.run(
        [
            compiler,
            *options,
            "-I",
            sysconfig.get_path("include"),
            str(here / "gutter_native.c"),
            "-o",
            str(out / name),
        ],
        check=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--cc", default="cc")
    args = p.parse_args()
    build(args.directory, args.cc)
