"""Check upstream Python wheel bytes and Git sources without importing either."""

import hashlib
import io
import json
import urllib.request
from zipfile import ZipFile

SDK = "https://raw.githubusercontent.com/OpenHands/software-agent-sdk/72acd635ccd02dbec55b1f03aedc106754f13646/"
SWE = "https://raw.githubusercontent.com/SWE-agent/SWE-agent/3ea751c087f32b16e039a2233dd6eefecef325d5/tools/edit_anthropic/bin/str_replace_editor"
WHEELS = {
    ("openhands-tools", "1.73.1"): (
        "387ee827b212b399158e1b1c6a2dd4f4d155f8d3b4c8f4e146118cf05c165619",
        {
            "openhands/tools/file_editor/editor.py": "a1d735d4406ebc9984f4ea002d994b629ecdd85719878df401dfbb18e22cc833",
            "openhands/tools/file_editor/definition.py": "da48687fd40e93c943a1634d6326bcf95e624e3bde7ff8e66be693a6035dbf4a",
            "openhands/tools/file_editor/utils/constants.py": "a5b3f2bfd5bde9d792be138735c8fad8bf6461219135ce98c06f7e20c7507f33",
        },
    ),
    ("openhands-sdk", "1.73.1"): (
        "dc43ab9a7669d01c5356a050505f2c764e5d48e6b9a0e6f48dc6befba3862eb7",
        {
            "openhands/sdk/utils/truncate.py": "f513dfd3c3e004275684dfbe82ccd5d5c8a4ac65db65a4f55d39bab25d8aa3de"
        },
    ),
    ("openhands-aci", "0.3.1"): (
        "d1d9d5379388bc0119c6722b8dacf63f7c747788ac5b6c26263601b2001d11c3",
        {
            "openhands_aci/editor/editor.py": "f742f9bcb5ea78baacf0b5eb5abe6c70bce61338046db951172d0a8e686b44fa",
            "openhands_aci/editor/results.py": "ceb453f892c888a70477e30eab4e6643fb93564ba3150a9bdfac6940f8ce130b",
        },
    ),
}


def download(url):
    with urllib.request.urlopen(url, timeout=45) as r:
        return r.read()


def verify():
    for (name, version), (wheel, files) in WHEELS.items():
        info = json.loads(download(f"https://pypi.org/pypi/{name}/{version}/json"))
        record = next(o for o in info["urls"] if o["digests"]["sha256"] == wheel)
        assert record["url"].startswith("https://files.pythonhosted.org/")
        data = download(record["url"])
        assert hashlib.sha256(data).hexdigest() == wheel
        with ZipFile(io.BytesIO(data)) as archive:
            for path, digest in files.items():
                source = archive.read(path)
                assert hashlib.sha256(source).hexdigest() == digest
                if version == "1.73.1":
                    assert download(SDK + name + "/" + path) == source
                print(name, version, path, digest)
    assert (
        hashlib.sha256(download(SWE)).hexdigest()
        == "bb36c0d244c820b31d92ed46ced6ba2588a52b482058a71321175dfaba1b0ff3"
    )
    print("Pinned SWE-agent editor matches.")


if __name__ == "__main__":
    verify()
