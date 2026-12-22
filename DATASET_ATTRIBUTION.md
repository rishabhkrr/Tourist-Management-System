# Dataset attribution

## IndicVault Hindi and Hinglish QA data

- Dataset: [IndicVault](https://huggingface.co/datasets/maya-research/IndicVault)
- Publisher: Maya Research
- Files used by the Colab pilot: `Hindi100k.json` and `Hinglish100k.json`
- Pinned dataset revision: `f2fc12890cf4fdd199b3417574a771c2ce0ac330`
- File schema documented by the dataset card: `question`, `response`
- Licence declared on the Hugging Face dataset card: MIT
- Downloaded file sizes listed on the dataset repository: 576 MB (Hindi) and 355 MB (Hinglish); these can change with new revisions.
- Processing: whitespace normalization, exact question/response deduplication, conversion to chat-style JSONL, deterministic train/validation split, and custom tokenizer training.
- Scope: broad everyday Hindi/Hinglish conversations across multiple topics, including travel. This is not a travel-only dataset.
- Source: https://huggingface.co/datasets/maya-research/IndicVault

Retain this attribution with derived artifacts. Re-check the upstream dataset card, file revisions, terms, and provenance before redistributing dataset-derived material or using it commercially.
