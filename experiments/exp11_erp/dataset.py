"""Build Exp11. No paid API calls. Only the embed action needs model weights."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bundle(path, files):
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        for name, file in sorted(files.items()):
            archive.write(file, name)
        archive.writestr(
            "SHA256SUMS", "".join(f"{digest(file)}  {name}\n" for name, file in sorted(files.items()))
        )
    with ZipFile(path) as z:
        if z.testzip() or any(
            hashlib.sha256(z.read(name)).hexdigest() != digest(file) for name, file in files.items()
        ):
            raise ValueError(path)
    print(path, len(files), digest(path))


def package(folder):
    from validate import check

    check(folder, True)
    questions = json.loads((folder / "questions.json").read_text(encoding="utf8"))
    keys = json.loads((folder / "key.json").read_text(encoding="utf8"))
    labels = folder / "labels.csv"
    with labels.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "split", "hops", "semantic_steps", "question", "answer", "evidence_path"])
        for question in sorted(questions, key=lambda q: (keys[q["id"]]["hops"], q["id"])):
            k = keys[question["id"]]
            answer = k["answer"]
            writer.writerow(
                [
                    question["id"],
                    k["split"],
                    k["hops"],
                    k["semantic_steps"],
                    question["question"],
                    json.dumps(answer) if isinstance(answer, dict) else answer,
                    " | ".join(k["path"]),
                ]
            )
    raw = {name: folder / name for name in ["erp.sqlite", "questions.json"]}
    raw["schema.sql"] = HERE / "schema.sql"
    raw["README.md"] = HERE / "DATA.md"
    for name in (
        "documents.jsonl",
        "edges.jsonl",
        "nodes.jsonl",
        "encoding.json",
        "text.npy",
        "nodes.npy",
    ):
        raw["derived/" + name] = folder / "derived" / name
    raw.update(
        {"pdf/" + p.name: p for p in (folder / "pdf").glob("*.pdf") if p.stem.startswith(("AU-", "AG-"))}
    )
    if len(raw) != 250:
        raise ValueError("Expected exactly 240 exported PDFs")
    bundle(folder / "exp11-data.zip", raw)
    bundle(
        folder / "exp11-evaluation.zip",
        {"labels.csv": labels, "key.json": folder / "key.json", "README.md": HERE / "README.md"},
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["build", "verify", "derive", "embed", "package"], nargs="?")
    p.add_argument("--directory", type=Path, default=HERE / "runs" / "release")
    args = p.parse_args()
    if not args.action:
        p.print_help()
    elif args.action == "build":
        from build import Factory

        factory = Factory()
        factory.generate()
        factory.write(args.directory)
    elif args.action == "verify":
        from validate import check

        check(args.directory, (args.directory / "derived" / "encoding.json").is_file())
    elif args.action == "package":
        package(args.directory)
    else:
        from derive import derive, embed

        (embed if args.action == "embed" else derive)(args.directory)


if __name__ == "__main__":
    main()
