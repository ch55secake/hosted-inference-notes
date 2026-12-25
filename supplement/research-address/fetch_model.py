"""Download the pinned MLX snapshot into a study-specific, empty directory."""
from hashlib import file_digest
from pathlib import Path
import sys
from urllib.request import urlopen

MODEL = 'mlx-community/Qwen2.5-Coder-7B-Instruct-4bit'
REV = '019cc73c45c770444708a6dd8690c66243cc5c80'
MANIFEST = Path(__file__).with_name('model.sha256')


def check(path, expected):
    with path.open('rb') as f:
        if file_digest(f, 'sha256').hexdigest()!=expected:
            raise ValueError(f'Unexpected checksum for {path.name}')


def main(dest):
    dest.mkdir(parents=True,exist_ok=True)
    pairs = [line.split() for line in MANIFEST.read_text().splitlines()]
    if {p.name for p in dest.iterdir()} - {name for _,name in pairs}:
        raise ValueError('Use a separate directory with only the listed files')
    for digest, name in pairs:
        path=dest/name
        if not path.exists():
            temp=dest/(name+'.part')
            try:
                with urlopen(f'https://huggingface.co/{MODEL}/resolve/{REV}/{name}',timeout=120) as response:
                    with temp.open('xb') as f:
                        while part:=response.read(1024*1024):
                            f.write(part)
                check(temp,digest)
                temp.rename(path)
            finally:
                temp.unlink(missing_ok=True)
        else:
            check(path,digest)
        print('verified',name,flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]))
