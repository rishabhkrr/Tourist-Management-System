"""Prepare a public Hindi/Hinglish conversational corpus for Wanderly SLM.

Uses the public MIT-licensed IndicVault dataset (Hindi + Hinglish), adds
Wanderly's own travel-domain seed corpus, performs deterministic split/dedup,
trains a new tokenizer, clears stale token caches, and reports token counts.
This is a broad Indian-language base corpus, NOT a travel-only corpus.
It does NOT train the Transformer.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

try:
    import ijson
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "ijson>=3.2.0"])
    import ijson

ROOT = Path(__file__).resolve().parents[1]
DATASET_ID = "maya-research/IndicVault"
DATASET_REVISION = "f2fc12890cf4fdd199b3417574a771c2ce0ac330"
RAW_DIR = ROOT / "slm" / "data" / "raw"
OUTPUT_JSONL = RAW_DIR / "indicvault_hindi_hinglish.jsonl"
FILES = ("Hindi100k.json", "Hinglish100k.json")
VOCAB_SIZE = 8192


def iter_json_records(path: Path):
    """Stream JSON arrays/JSONL; support common wrapped JSON layouts."""
    # Most HF exports are JSON arrays. Use streaming parser to avoid loading large files into RAM.
    with path.open("rb") as handle:
        first = handle.read(1)
        while first and first.isspace():
            first = handle.read(1)
        handle.seek(0)
        if first == b"[":
            yield from ijson.items(handle, "item")
            return

    # Detect JSONL by validating the first several non-empty lines before yielding anything.
    sample_lines = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                sample_lines.append(line)
            if len(sample_lines) >= 3:
                break
    is_jsonl = len(sample_lines) >= 2
    for line in sample_lines:
        try:
            parsed = json.loads(line)
            if not isinstance(parsed, dict) or not ({"question", "response"} <= set(parsed.keys())):
                is_jsonl = False
                break
        except json.JSONDecodeError:
            is_jsonl = False
            break
    if len(sample_lines) == 1:
        try:
            parsed = json.loads(sample_lines[0])
            is_jsonl = isinstance(parsed, dict) and {"question", "response"} <= set(parsed.keys())
        except json.JSONDecodeError:
            is_jsonl = False
    if is_jsonl:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)
        return

    # Try common array locations inside a top-level JSON object.
    for prefix in ("data.item", "train.item", "rows.item", "examples.item", "records.item"):
        found = False
        try:
            with path.open("rb") as handle:
                for record in ijson.items(handle, prefix):
                    found = True
                    yield record
        except Exception:
            continue
        if found:
            return

    # Last resort for a single top-level JSON object.
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if isinstance(payload, list):
        yield from payload
    elif isinstance(payload, dict):
        for key in ("data", "train", "rows", "examples", "records"):
            value = payload.get(key)
            if isinstance(value, list):
                yield from value
                return
        if "question" in payload and "response" in payload:
            yield payload
        else:
            raise ValueError(f"Unrecognized JSON structure in {path}")


def download_files() -> list[tuple[str, Path]]:
    downloaded = []
    print(f"Downloading public dataset: {DATASET_ID}", flush=True)
    for filename in FILES:
        print(f"Downloading {filename} ...", flush=True)
        local_path = hf_hub_download(
            repo_id=DATASET_ID,
            repo_type="dataset",
            filename=filename,
            revision=DATASET_REVISION,
        )
        downloaded.append((filename, Path(local_path)))
        print(f"Ready: {filename} ({Path(local_path).stat().st_size / 1024**2:.1f} MB)", flush=True)
    return downloaded


def convert_to_jsonl(downloaded: list[tuple[str, Path]]) -> tuple[int, Counter]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    seen: set[tuple[str, str]] = set()
    counts: Counter = Counter()
    total = 0
    malformed = 0

    with OUTPUT_JSONL.open("w", encoding="utf-8") as output:
        for filename, path in downloaded:
            language = "Hindi" if filename.startswith("Hindi") else "Hinglish"
            file_count = 0
            for row in iter_json_records(path):
                if not isinstance(row, dict):
                    malformed += 1
                    continue
                question = str(row.get("question", "") or "").strip()
                response = str(row.get("response", "") or "").strip()
                question = re.sub(r"\s+", " ", question)
                response = re.sub(r"\s+", " ", response)
                if not (8 <= len(question) <= 3000 and 20 <= len(response) <= 12000):
                    malformed += 1
                    continue
                key = (question.casefold(), response.casefold())
                if key in seen:
                    continue
                seen.add(key)
                record = {
                    "messages": [
                        {"role": "user", "content": question},
                        {"role": "assistant", "content": response},
                    ],
                    "source": f"{DATASET_ID}/{filename}",
                    "language": language,
                }
                output.write(json.dumps(record, ensure_ascii=False) + "\n")
                total += 1
                file_count += 1
            counts[language] += file_count
            print(f"{language}: {file_count:,} accepted rows", flush=True)

    if total < 10000:
        raise RuntimeError(
            f"Only {total:,} records were parsed. Expected a substantially larger "
            "public Hindi/Hinglish corpus. Check the JSON schema before proceeding."
        )

    attribution = ROOT / "DATASET_ATTRIBUTION.md"
    attribution.write_text(
        "# Dataset attribution\n\n"
        f"- Dataset: IndicVault ({DATASET_ID})\n"
        f"- Pinned dataset revision: {DATASET_REVISION}\n"
        "- Publisher: Maya Research\n"
        f"- Source: https://huggingface.co/datasets/{DATASET_ID}\n"
        "- Licence shown on dataset card: MIT\n"
        "- Files used: Hindi100k.json and Hinglish100k.json.\n"
        "- Transformation: whitespace normalization, exact question/response "
        "deduplication, and conversion to chat-style JSONL.\n"
        "- The corpus spans multiple everyday topics, including travel; it is not "
        "exclusively a travel-domain dataset. Wanderly's own travel seed examples "
        "are also included.\n",
        encoding="utf-8",
    )
    print(f"Unique accepted QA records: {total:,}", flush=True)
    print(f"Rows by language: {dict(counts)}", flush=True)
    print(f"Skipped malformed/short rows: {malformed:,}", flush=True)
    print(f"Prepared JSONL: {OUTPUT_JSONL}", flush=True)
    print(f"Prepared JSONL size: {OUTPUT_JSONL.stat().st_size / 1024**2:.1f} MB", flush=True)
    return total, counts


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
    # Remove uint16 caches whenever tokenizer or corpus is regenerated.
    for name in ("train.bin", "val.bin"):
        cached = artifacts / name
        if cached.exists():
            cached.unlink()

    # Use the same memory-efficient encoder as model training. This creates fresh
    # train.bin/val.bin caches and avoids loading the full corpus into Python RAM.
    from slm.train import encode_splits
    encode_splits()
    train_tokens = (artifacts / "train.bin").stat().st_size // 2
    val_tokens = (artifacts / "val.bin").stat().st_size // 2
    tokenizer = Tokenizer.from_file(str(artifacts / "tokenizer.json"))

    report = {
        "dataset": DATASET_ID,
        "dataset_revision": DATASET_REVISION,
        "train_tokens": train_tokens,
        "validation_tokens": val_tokens,
        "total_tokens": train_tokens + val_tokens,
        "vocabulary_size": tokenizer.get_vocab_size(),
        "model_pretraining_started": False,
    }
    (artifacts / "data_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("\n========== WANDERLY DATA REPORT ==========", flush=True)
    print(json.dumps(report, indent=2), flush=True)
    print("==========================================", flush=True)
    return train_tokens, val_tokens


def existing_artifacts_ready() -> bool:
    """Reuse a complete persisted corpus after a Colab reconnect/Run All."""
    artifacts = ROOT / "slm" / "artifacts"
    required = [
        artifacts / "tokenizer.json",
        artifacts / "train.bin",
        artifacts / "val.bin",
        artifacts / "data_report.json",
        artifacts / "data" / "manifest.json",
        artifacts / "data" / "train.txt",
        artifacts / "data" / "val.txt",
    ]
    if not all(path.is_file() for path in required):
        return False
    try:
        report = json.loads((artifacts / "data_report.json").read_text(encoding="utf-8"))
        if report.get("dataset") != DATASET_ID or report.get("dataset_revision") != DATASET_REVISION:
            return False
        train_tokens = (artifacts / "train.bin").stat().st_size // 2
        val_tokens = (artifacts / "val.bin").stat().st_size // 2
        return (
            train_tokens == int(report.get("train_tokens", -1))
            and val_tokens == int(report.get("validation_tokens", -1))
            and train_tokens >= 250_000
            and val_tokens >= 1_000
        )
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return False


def main() -> None:
    if existing_artifacts_ready():
        report_path = ROOT / "slm" / "artifacts" / "data_report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        print("Verified persisted corpus found; skipping dataset download and tokenizer rebuild.")
        print(json.dumps(report, indent=2))
        return

    artifacts = ROOT / "slm" / "artifacts"
    stale_report = artifacts / "data_report.json"
    if stale_report.exists():
        stale_report.unlink()

    # Remove any partial output from the earlier restricted COILD attempt.
    stale_file = RAW_DIR / "coild_tourism_source_reviewed.jsonl"
    if stale_file.exists():
        stale_file.unlink()
    downloaded = download_files()
    total, _ = convert_to_jsonl(downloaded)
    train_tokens, val_tokens = prepare_and_tokenize()
    if train_tokens < 250_000 or val_tokens < 1_000:
        raise RuntimeError(
            "Prepared corpus is below the pilot-training threshold (validation must contain at least 1,000 tokens). "
            f"Train={train_tokens:,}, validation={val_tokens:,}. "
            "Do not start pretraining with such a small corpus."
        )
    print(
        f"DATA PREPARATION COMPLETE: {total:,} QA records, "
        f"{train_tokens + val_tokens:,} tokens. Model pretraining has NOT started.",
        flush=True,
    )


if __name__ == "__main__":
    main()
