"""Package the local corpus separately from the answer key and public sources."""

import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from corpus14 import CACHE, ROOT, SCOPES

FILES = ["catalog.sqlite", "metadata.json", "passages.npy", "names.json"]
for scope in SCOPES:
    FILES.extend([scope + ".npz", scope + "-role.npy"])


def bundle(target: Path):
    manifest = {}
    with ZipFile(target, "w", ZIP_DEFLATED, compresslevel=3) as z:
        for path in [
            *(CACHE / name for name in FILES),
            ROOT / "questions.json",
            ROOT / "snapshot.json",
            ROOT / "TASK.md",
        ]:
            with path.open("rb") as stream:
                manifest[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
            z.write(path, path.name)
        z.writestr("SHA256.json", json.dumps(manifest, indent=2))
    with ZipFile(target) as z:
        if sorted(z.namelist()) != sorted([*manifest, "SHA256.json"]):
            raise ValueError("Unexpected files")
        for name, digest in manifest.items():
            with z.open(name) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError(name)
    print(target.name, target.stat().st_size)


if __name__ == "__main__":
    bundle(CACHE / "exp14-data.zip")
