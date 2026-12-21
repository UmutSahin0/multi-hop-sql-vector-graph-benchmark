"""Fetch published metadata only. No package archives are downloaded or executed."""

import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
BASE = "https://deb.debian.org/debian/dists/bookworm/"
FILES = ("main/binary-amd64/Packages.xz", "main/i18n/Translation-en.xz")
LOCK = HERE / "snapshot.json"


def download(relative):
    with urlopen(BASE + relative, timeout=100) as res:
        return res.read()


def fetch():
    CACHE.mkdir(exist_ok=True)
    if LOCK.exists():
        expected = json.loads(LOCK.read_text(encoding="utf8"))
    else:
        release = download("Release").decode()
        checks = release.split("\nSHA256:\n", 1)[1].split("\n")
        expected = {
            line.split()[2]: line.split()[0]
            for line in checks
            if line.startswith(" ")
            and len(line.split()) == 3
            and line.split()[2] in FILES
            and len(line.split()[0]) == 64
        }
    for name in FILES:
        path = CACHE / Path(name).name
        if path.exists():
            data = path.read_bytes()
        else:
            try:
                data = download(name)
            except OSError:
                data = download(
                    name.rsplit("/", 1)[0] + "/by-hash/SHA256/" + expected[name]
                )
            if hashlib.sha256(data).hexdigest() != expected[name]:
                data = download(
                    name.rsplit("/", 1)[0] + "/by-hash/SHA256/" + expected[name]
                )
        if hashlib.sha256(data).hexdigest() != expected[name]:
            raise ValueError(f"Archive checksum mismatch for {name}")
        if not path.exists():
            path.write_bytes(data)
        print(name, len(data), expected[name])
    if not LOCK.exists():
        LOCK.write_text(json.dumps(expected, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    fetch()
