"""Exact local vector index. Encode the whole description, splitting only long texts."""

import json
import os
import time
from contextlib import closing

import numpy as np

from corpus14 import CACHE, catalog, connect

MODEL = "intfloat/multilingual-e5-small"
REV = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
WIDTH = 384


def embed():
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    import torch
    from transformers import AutoModel, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.set_num_threads(4)
    tokenizer = AutoTokenizer.from_pretrained(
        MODEL, revision=REV, local_files_only=True
    )
    model = (
        AutoModel.from_pretrained(MODEL, revision=REV, local_files_only=True)
        .to(device)
        .eval()
    )
    if device == "cuda":
        model.half()
    with closing(connect()) as db:
        rows = catalog(db)
    print(len(rows), device, flush=True)
    prefix = tokenizer("passage: ", add_special_tokens=False)["input_ids"]
    values = []
    meta = []
    for start in range(0, len(rows), 1024):
        batch = rows[start : start + 1024]
        texts = tokenizer(
            [r[-1] for r in batch],
            add_special_tokens=False,
            truncation=False,
            verbose=False,
        )["input_ids"]
        for row, ids in zip(batch, texts, strict=True):
            if not ids:
                raise ValueError(row[0])
            for offset in range(0, len(ids), WIDTH):
                ids2 = (
                    [tokenizer.cls_token_id]
                    + prefix
                    + ids[offset : offset + WIDTH]
                    + [tokenizer.sep_token_id]
                )
                values.append(ids2)
                meta.append([*row[:4], offset, min(offset + WIDTH, len(ids))])
    order = sorted(range(len(values)), key=lambda i: len(values[i]))
    tmp = CACHE / "passages.tmp.npy"
    output = np.lib.format.open_memmap(
        tmp, mode="w+", dtype=np.float32, shape=(len(values), model.config.hidden_size)
    )
    start = time.monotonic()
    size = 128 if device == "cuda" else 32
    print(len(values), "chunks", flush=True)
    with torch.inference_mode():
        for j in range(0, len(order), size):
            keys = order[j : j + size]
            tokens = tokenizer.pad(
                {"input_ids": [values[i] for i in keys]},
                padding=True,
                pad_to_multiple_of=8,
                return_tensors="pt",
            )
            tokens = tokens.to(device)
            mask = tokens["attention_mask"].unsqueeze(-1)
            hidden = model(**tokens).last_hidden_state
            pooled = (hidden * mask).sum(1, dtype=torch.float32) / mask.sum(1)
            matrix = torch.nn.functional.normalize(pooled).cpu().numpy()
            if not np.isfinite(matrix).all():
                raise ValueError("Non-finite embeddings")
            output[keys] = matrix
            if j % 4096 == 0:
                print(j, round(time.monotonic() - start, 1), flush=True)
    output.flush()
    del output
    tmp.replace(CACHE / "passages.npy")
    (CACHE / "metadata.json").write_text(json.dumps(meta), encoding="utf8")
    print("complete", len(meta), flush=True)


if __name__ == "__main__":
    embed()
