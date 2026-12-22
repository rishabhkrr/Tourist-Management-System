"""Offline tests for dataset parsing and streaming token encoding.

These tests use synthetic local fixtures only. They never download a real corpus.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import torch
from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers

from slm.colab_prepare_data import iter_json_records
from slm import train
from slm.config import ModelConfig as BaseModelConfig
from slm.train import encode_text_streaming


def test_json_array_and_jsonl_readers(root: Path) -> None:
    array_path = root / "qa_array.json"
    array_rows = [
        {"question": "भारत में यात्रा के लिए क्या पैक करें?", "response": "मौसम और यात्रा अवधि के अनुसार कपड़े रखें।"},
        {"question": "How to plan a short holiday?", "response": "Choose a reachable destination and leave rest time."},
    ]
    array_path.write_text(json.dumps(array_rows, ensure_ascii=False), encoding="utf-8")
    parsed_array = list(iter_json_records(array_path))
    assert len(parsed_array) == 2
    assert parsed_array[0]["question"] == array_rows[0]["question"]

    jsonl_path = root / "qa_lines.jsonl"
    jsonl_path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in array_rows) + "\n",
        encoding="utf-8",
    )
    parsed_jsonl = list(iter_json_records(jsonl_path))
    assert len(parsed_jsonl) == 2
    assert parsed_jsonl[1]["response"] == array_rows[1]["response"]


def test_streaming_token_encoder(root: Path) -> None:
    source = root / "train.txt"
    corpus = (
        "<|user|>नमस्ते, मुझे भारत में एक परिवारिक यात्रा की योजना चाहिए।\n"
        "<|assistant|>पहले बजट, तारीख और लोगों की संख्या तय करें।<|eos|>\n"
        "<|user|>Plan a short trip to Jaipur.\n"
        "<|assistant|>Check the weather, local transport and opening hours.<|eos|>\n"
    ) * 200
    source.write_text(corpus, encoding="utf-8")

    tokenizer = Tokenizer(models.BPE(unk_token="[UNK]"))
    tokenizer.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tokenizer.decoder = decoders.ByteLevel()
    trainer = trainers.BpeTrainer(
        vocab_size=512,
        special_tokens=["[UNK]", "<|user|>", "<|assistant|>", "<|eos|>"],
        initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
        min_frequency=2,
    )
    tokenizer.train_from_iterator([corpus], trainer)

    output = root / "train.bin"
    count = encode_text_streaming(source, output, tokenizer, chunk_chars=512)
    encoded = np.fromfile(output, dtype=np.uint16)
    assert count == len(encoded)
    assert count > 1000
    assert int(encoded.max()) < tokenizer.get_vocab_size()


def test_tiny_training_and_resume(root: Path) -> None:
    artifacts = root / "artifacts"
    data_dir = artifacts / "data"
    data_dir.mkdir(parents=True)

    corpus = (
        "<|user|>नमस्ते, मुझे भारत में यात्रा की योजना बनानी है।\n"
        "<|assistant|>बजट, तारीख, यात्रा अवधि और यात्रियों की संख्या तय करें।<|eos|>\n"
        "<|user|>Plan a three-day visit to Jaipur.\n"
        "<|assistant|>Check travel time, weather and opening hours before finalizing.<|eos|>\n"
    ) * 500
    (data_dir / "train.txt").write_text(corpus, encoding="utf-8")
    (data_dir / "val.txt").write_text(corpus[: len(corpus) // 5], encoding="utf-8")

    tokenizer = Tokenizer(models.BPE(unk_token="[UNK]"))
    tokenizer.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tokenizer.decoder = decoders.ByteLevel()
    trainer_args = trainers.BpeTrainer(
        vocab_size=512,
        special_tokens=["[UNK]", "<|user|>", "<|assistant|>", "<|eos|>"],
        initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
        min_frequency=2,
    )
    tokenizer.train_from_iterator([corpus], trainer_args)
    tokenizer.save(str(artifacts / "tokenizer.json"))

    original_artifacts = train.ARTIFACTS
    original_config = train.ModelConfig
    original_argv = sys.argv[:]
    train.ARTIFACTS = artifacts
    train.ModelConfig = lambda vocab_size, block_size: BaseModelConfig(
        vocab_size=vocab_size,
        block_size=block_size,
        n_layer=2,
        n_head=4,
        n_kv_head=2,
        n_embd=64,
        dropout=0.0,
    )
    try:
        sys.argv = [
            "slm.train", "--steps", "2", "--batch-size", "1",
            "--block-size", "32", "--eval-interval", "1", "--eval-batches", "1"
        ]
        train.main()
        latest_path = artifacts / "latest_checkpoint.pt"
        best_path = artifacts / "checkpoint.pt"
        assert latest_path.is_file() and best_path.is_file()
        first = torch.load(latest_path, map_location="cpu", weights_only=False)
        assert first["step"] == 2
        assert first.get("tokenizer_fingerprint")

        sys.argv = [
            "slm.train", "--steps", "3", "--batch-size", "1",
            "--block-size", "32", "--eval-interval", "1", "--eval-batches", "1",
            "--resume-latest"
        ]
        train.main()
        resumed = torch.load(latest_path, map_location="cpu", weights_only=False)
        assert resumed["step"] == 3
    finally:
        train.ARTIFACTS = original_artifacts
        train.ModelConfig = original_config
        sys.argv = original_argv


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="wanderly-slm-test-") as tmp:
        root = Path(tmp)
        test_json_array_and_jsonl_readers(root)
        test_streaming_token_encoder(root)
        test_tiny_training_and_resume(root)
    print({"status": "passed", "tests": 3, "network": "not used"})


if __name__ == "__main__":
    main()
