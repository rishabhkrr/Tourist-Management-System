"""Prepare the public COILD Tourism corpus for the from-scratch Wanderly SLM.

Only Hindi-source, source-reviewed tourism files are used. TSV and TSV-formatted
TXT files are supported. This script downloads, filters, deduplicates, converts
to JSONL, splits data, trains Wanderly's own tokenizer, invalidates stale token
caches, and reports usable token counts. It does NOT train the Transformer.
"""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from huggingface_hub import snapshot_download
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[1]
DATASET_ID = "coild-aikosh/Tourism"
DOWNLOAD_DIR = Path("/content/india-tourism-data")
RAW_DIR = ROOT / "slm" / "data" / "raw"
OUTPUT_JSONL = RAW_DIR / "coild_tourism_source_reviewed.jsonl"
VOCAB_SIZE = 8192


def is_hindi_pair(path: Path) -> bool:
    return any(re.match(r"^HIN[-_]", part, flags=re.IGNORECASE) for part in path.parts)


def is_source_reviewed(path: Path) -> bool:
    return any(part.lower().replace("-", "_") == "source_reviewed" for part in path.parts)


def language_code(path: Path) -> str:
    for part in path.parts:
        match = re.match(r"^HIN[-_]([A-Z]{2,4})$", part, flags=re.IGNORECASE)
        if match:
            return match.group(1).upper()
    return "INDIC"


def parse_translation_file(path: Path, lang: str, seen: set[tuple[str, str]]) -> tuple[list[dict[str, str]], int]:
    accepted: list[dict[str, str]] = []
    bad_rows = 0
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, delimiter="\t")
        for row in reader:
            if len(row) < 3:
                bad_rows += 1
                continue
            first_three = " ".join(cell.strip().lower() for cell in row[:3])
            if "src_hi" in first_three or "tgt_" in first_three:
                continue
            source = re.sub(r"\s+", " ", row[1]).strip()
            target = re.sub(r"\s+", " ", row[2]).strip()
            if not (8 <= len(source) <= 5000 and 8 <= len(target) <= 5000):
                bad_rows += 1
                continue
            key = (source.casefold(), target.casefold())
            if key in seen:
                continue
            seen.add(key)
            accepted.append({
                "text": (
                    f"<|user|>Translate this Hindi tourism content into {lang}: {source}"
                    f"<|assistant|>{target}<|eos|>"
                )
            })
    return accepted, bad_rows


def download_reviewed_files() -> list[Path]:
    print(f"Downloading {DATASET_ID} ...", flush=True)
    token = os.environ.get("HF_TOKEN") or None
    try:
        snapshot_download(
            repo_id=DATASET_ID,
            repo_type="dataset",
            local_dir=str(DOWNLOAD_DIR),
            allow_patterns=["*.tsv", "**/*.tsv", "*.txt", "**/*.txt", "README.md", "**/README.md"],
            token=token,
        )
    except Exception as exc:
        message = str(exc)
        if "gated" in message.lower() or "401" in message or "403" in message:
            raise RuntimeError(
                "Hugging Face requires dataset access approval for this account. "
                "Open the dataset page, review/accept its conditions, then set HF_TOKEN "
                "in Colab Secrets and rerun this cell. Do not paste your token into ChatGPT."
            ) from exc
        raise

    candidates = [
        p for p in DOWNLOAD_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in {".tsv", ".txt"}
        and is_source_reviewed(p) and is_hindi_pair(p)
    ]
    if not candidates:
        examples = [str(p.relative_to(DOWNLOAD_DIR)) for p in list(DOWNLOAD_DIR.rglob("*"))[:40]]
        raise RuntimeError(
            "No Hindi source_reviewed TSV/TXT files found. "
            "The dataset folder layout may have changed. First downloaded paths: "
            + ", ".join(examples)
        )
    print(f"Reviewed Hindi-source files selected: {len(candidates)}", flush=True)
    return sorted(candidates)


def create_jsonl(files: list[Path]) -> tuple[int, Counter, int]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    seen: set[tuple[str, str]] = set()
    counts: Counter = Counter()
    bad_rows = 0
    total = 0

    with OUTPUT_JSONL.open("w", encoding="utf-8") as out:
        for path in files:
            lang = language_code(path)
            records, rejected = parse_translation_file(path, lang, seen)
            bad_rows += rejected
            counts[lang] += len(records)
            for record in records:
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                total += 1

    if total < 100:
        raise RuntimeError(
            f"Only {total} unique reviewed translation pairs were parsed. "
            "Refusing to proceed; inspect the downloaded file schema."
        )

    attribution = ROOT / "DATASET_ATTRIBUTION.md"
    attribution.write_text(
        "# Dataset attribution\n\n"
        "- Dataset: Hindi to Indian Languages Tourism Translation Dataset\n"
        "- Publisher: Centre of Indian Language Data (COILD / AIKosh)\n"
        f"- Source: https://huggingface.co/datasets/{DATASET_ID}\n"
        "- Licence shown on dataset card: CC BY 4.0\n"
        "- Selection: Hindi-source, source-reviewed tourism TSV/TXT files.\n"
        "- Transformation: source/target text normalization, exact pair de-duplication, "
        "and conversion to chat-style JSONL.\n"
        "- Keep this attribution with derivative material and verify the current "
        "dataset card before redistribution.\n",
        encoding="utf-8",
    )
    print(f"Unique translation pairs: {total:,}", flush=True)
    print(f"Pairs per target language folder: {dict(counts)}", flush=True)
    print(f"Rejected/short/malformed rows: {bad_rows:,}", flush=True)
    print(f"Prepared JSONL: {OUTPUT_JSONL}", flush=True)
    print(f"JSONL size: {OUTPUT_JSONL.stat().st_size / 1024**2:.2f} MB", flush=True)
    return total, counts, bad_rows


def prepare_and_tokenize() -> tuple[int, int]:
    subprocess.run(
        [sys.executable, "-m", "slm.prepare_data", "--val-ratio", "0.05"],
        cwd=ROOT,
        check=True,
    )
    subprocess.run(
        [sys.executable, "-m", "slm.train_tokenizer", "--vocab-size", str(VOCAB_SIZE)],
        cwd=ROOT,
        check=True,
    )

    artifacts = ROOT / "slm" / "artifacts"
    # train.py caches uint16 token files; invalidate them after every tokenizer rebuild.
    for name in ("train.bin", "val.bin"):
        cached = artifacts / name
        if cached.exists():
            cached.unlink()

    tokenizer = Tokenizer.from_file(str(artifacts / "tokenizer.json"))
    train_text = (artifacts / "data" / "train.txt").read_text(encoding="utf-8")
    val_text = (artifacts / "data" / "val.txt").read_text(encoding="utf-8")
    train_tokens = len(tokenizer.encode(train_text).ids)
    val_tokens = len(tokenizer.encode(val_text).ids)

    report = {
        "train_tokens": train_tokens,
        "validation_tokens": val_tokens,
        "total_tokens": train_tokens + val_tokens,
        "vocabulary_size": tokenizer.get_vocab_size(),
        "model_pretraining_started": False,
    }
    (artifacts / "data_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print("\n========== WANDERLY DATA REPORT ==========", flush=True)
    print(json.dumps(report, indent=2), flush=True)
    print("==========================================", flush=True)
    return train_tokens, val_tokens


def main() -> None:
    files = download_reviewed_files()
    total, _, _ = create_jsonl(files)
    train_tokens, val_tokens = prepare_and_tokenize()
    if train_tokens < 1000 or val_tokens < 258:
        raise RuntimeError(
            "Prepared corpus is too small for the selected 256-token training context. "
            f"Train={train_tokens}, validation={val_tokens}. Do not start pretraining."
        )
    print(
        f"DATA PREPARATION COMPLETE: {total:,} pairs, "
        f"{train_tokens + val_tokens:,} tokens. Training has NOT started.",
        flush=True,
    )


if __name__ == "__main__":
    main()
