"""Prepare source copies from the local trusted interpreter. Only needed at acquisition."""
import json
from pathlib import Path
import sys
import sysconfig
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from shared import ROOT, PRIOR, get, save, text_sha


def collect():
    if sys.version_info[:3] != (3,15,3):
        raise RuntimeError("Use original CPython 3.15.3 release")
    files = {v["file"] for g in "abc" for v in get(f"cases_{g}.json").values()}
    lib = Path(sysconfig.get_path("stdlib")).resolve()
    hashes = {}
    with ZipFile(ROOT / "modules.zip","w") as z:
        for name in sorted(files | {"LICENSE.txt"}):
            path = (lib / name).resolve()
            assert path.is_relative_to(lib)
            assert path.suffix == ".py" or name == "LICENSE.txt"
            hashes[name] = text_sha(path)
            z.writestr(ZipInfo(name,(2026,12,8,0,0,0)),path.read_bytes(),compress_type=ZIP_DEFLATED)
    save("modules.json",hashes)
    assert hashes["LICENSE.txt"] == text_sha(PRIOR/"PSF-LICENSE.txt")


if __name__ == "__main__":
    collect()
