"""Prepare the reviewed COILD tourism translation corpus for Wanderly SLM.

Downloads only Hindi-source, source-reviewed TSVs, converts them into the
repository's JSONL format, prepares deterministic train/validation splits,
re-trains the custom tokenizer, and reports token counts. It does NOT train
the language model.
"""
from __future__ import annotations

import csv
import json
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


def normalized_path(path: Path) -> str:
    return str(path).lower().replace("-", "_").replace(" ", "_")


def download_dataset() -> list[Path]:
    print(f"Downloading dataset: {DATASET_ID}", flush=True)
    snapshot_download(
        repo_id=DATASET_ID,
        repo_type="dataset",
        local_dir=str(DOWNLOAD_DIR),
        allow_patterns=["*.tsv", "**/*.tsv", "README.md", "**/README.md"],
    )
    files = sorted(DOWNLOAD_DIR.rglob("*.tsv"))
    reviewed = [p for p in files if "source_reviewed" in normalized_path(p)]
    hindi_source = [
        p for p in reviewed
        if re.search(r"hin[_/]?([a-z]{2,3})(?:[_/]|$)", normalized_path(p))
        or "hin_" in normalized_path(p)
        or "hin/" in normalized_path(p)
    ]
    if not hindi_source:
        hindi_source = [
            p for p in reviewed
            if "hin" in normalized_path(p) and "tam_" not in normalized_path(p)
        ]
    if not hindi_source:
        examples = [str(p.relative_to(DOWNLOAD_DIR)) for p in files[:25]]
        raise RuntimeError(
            "No Hindi-source source_reviewed TSV files were found. "
            f"TSV count={len(files)}. Example paths={examples}"
        )
    print(f"TSV files downloaded: {len(files)}", flush=True)
    print(f"Hindi source-reviewed TSV files selected: {len(hindi_source)}", flush=True)
    return hindi_source


def read_pairs(files: list[Path]) -> tuple[list[dict[str, str]], Counter]:
    records: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    language_counts: Counter = Counter()

    for path in files:
        path_label = normalized_path(path)
        match = re.search(r"hin[_/]?([a-z]{2,3})", path_label)
        language_code = match.group(1).upper() if match else "INDIAN_LANGUAGE"
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, delimiter="\t")
            for row in reader:
                if len(row) < 3:
                    continue
                first = [cell.strip().lower() for cell in row[:3]]
                if "src_hi" in first or "tgt_" in " ".join(first):
                    continue
                source = re.sub(r"\s+", " ", row[1]).strip()
                target = re.sub(r"\s+", " ", row[2]).strip()
                if not (8 <= len(source) <= 5000 and 8 <= len(target) <= 5000):
                    continue
                key = (source.casefold(), target.casefold())
                if key in seen:
                    continue
                seen.add(key)
                records.append({
                    "text": (
                        f"Hindi tourism text: {source}\n"
                        f"Indian language ({language_code}) tourism translation: {target}"
                    )
                })
                language_counts[language_code] += 1

    return records, language_counts


def write_corpus(records: list[dict[str, str]]) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_JSONL.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    attribution = ROOT / "DATASET_ATTRIBUTION.md"
    attribution.write_text(
        "# Dataset attribution\n\n"
        f"- Dataset: {DATASET_ID} — Hindi to Indian Languages Tourism Translation Dataset\n"
        "- Publisher: Centre of Indian Language Data (COILD / AIKosh)\n"
        "- Source: https://huggingface.co/datasets/coild-aikosh/Tourism\n"
        "- Licence shown on dataset card: CC BY 4.0\n"
        "- Selection: Hindi-source source_reviewed TSV files only.\n"
        "- Transformation: whitespace normalization, exact pair deduplication, "
        "and conversion to JSONL training text.\n"
        "- Retain attribution and review the dataset card/licence before "
        "redistributing adapted material.\n",
        encoding="utf-8",
    )
    print(f"JSONL written: {OUTPUT_JSONL}", flush=True)
    print(f"JSONL size MB: {OUTPUT_JSONL.stat().st_size / 1024**2:.2f}", flush=True)


def prepare_and_tokenize() -> None:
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

    tokenizer = Tokenizer.from_file(str(ROOT / "slm" / "artifacts" / "tokenizer.json"))
    train_text = (ROOT / "slm" / "artifacts" / "data" / "train.txt").read_text(encoding="utf-8")
    val_text = (ROOT / "slm" / "artifacts" / "data" / "val.txt").read_text(encoding="utf-8")
    train_tokens = len(tokenizer.encode(train_text).ids)
    val_tokens = len(tokenizer.encode(val_text).ids)

    print("\n========== WANDERLY DATA REPORT ==========", flush=True)
    print(f"Training tokens: {train_tokens:,}", flush=True)
    print(f"Validation tokens: {val_tokens:,}", flush=True)
    print(f"Total tokens: {train_tokens + val_tokens:,}", flush=True)
    print(f"Tokenizer vocabulary: {tokenizer.get_vocab_size():,}", flush=True)
    print("Model pretraining started: NO", flush=True)
    print("==========================================", flush=True)


def main() -> None:
    files = download_dataset()
    records, language_counts = read_pairs(files)
    if len(records) < 10:
        raise RuntimeError(
            f"Only {len(records)} clean pairs found in reviewed files; "
            "refusing to replace the corpus with such a small dataset."
        )
    print(f"Clean unique translation pairs: {len(records):,}", flush=True)
    print("Pairs by target language:", dict(language_counts), flush=True)
    write_corpus(records)
    prepare_and_tokenize()


if __name__ == "__main__":
    main()
