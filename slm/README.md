# Wanderly SLM — from-scratch language model

This project trains a new Wanderly-owned small language model from **random initialization**. It does not load Qwen, Llama, Gemma, GPT, Gemini or any other pretrained model weights.

## What is ours

- A custom byte-level BPE tokenizer trained on the Wanderly corpus.
- A decoder-only Transformer implemented in PyTorch (RMSNorm, RoPE, grouped-query causal attention, SwiGLU, tied embeddings).
- Randomly initialized model weights.
- Corpus cleaning/splitting, training, validation, checkpoints, sampling and local inference scripts.
- A domain-focused chat format using `<|system|>`, `<|user|>`, `<|assistant|>` and `<|eos|>` tokens.

## Starter architecture

The v1 research configuration is a small baseline (6 decoder blocks, width 384, 6 query heads / 2 KV heads, 512-token context, up to 8,192 BPE vocabulary entries). Parameter count is printed by the scripts because the final BPE vocabulary and hidden dimensions affect the exact count. This is a first trainable prototype, not a claim of ChatGPT-level capability.

## Install (GPU machine recommended)

Use Python 3.11 and a PyTorch build appropriate for the training machine. For an NVIDIA GPU, install the CUDA-enabled PyTorch wheel matching its driver from https://pytorch.org/get-started/locally/ . Then:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r slm/requirements.txt
```

## Data preparation

Put UTF-8 source files under `slm/data/raw/`:

- `.txt`: original travel articles, policy pages, FAQs and approved internal content.
- `.jsonl`: one JSON record per line. Supported forms: `{"text":"..."}`, `{"question":"...","answer":"..."}`, or `{"messages":[{"role":"user","content":"..."},{"role":"assistant","content":"..."}]}`.
- `.csv`: question/answer or input/output columns.

The included seed corpus is only a smoke-test starter. It is nowhere near enough to create a competent language model. Use content you own or have permission to use, record its source/licence, remove duplicate/low-quality text, and never train on customer PII, passwords, payment details or private booking histories.

```bash
python -m slm.prepare_data
python -m slm.train_tokenizer
python -m slm.train --steps 10000 --batch-size 16
python -m slm.generate --prompt "<|user|>Plan a 3-day family holiday in India under ₹25000.<|assistant|>"
python -m slm.evaluate
```

Training can resume from the latest saved optimizer/model state with `--resume-latest`; the trainer verifies a tokenizer fingerprint before resuming. The best validation checkpoint is saved separately as `checkpoint.pt`, while `latest_checkpoint.pt` is used only for continuation. Start with a short smoke test to validate the training loop, then train on a much larger corpus. A few thousand examples may prove the pipeline works but will not produce robust general-purpose chat.

## Training stages

1. **Tokenizer training:** learns a new vocabulary/merge table from the training split.
2. **Language-model pretraining:** predicts the next token over approved tourism text and chat examples. All model weights start random.
3. **Instruction/chat training:** once the base model is useful, prepare a separate curated chat set and continue training from the Wanderly checkpoint only. This is our own checkpoint, not an imported model.
4. **Evaluation:** use held-out prompts that never appear in training, score loss/perplexity and manually review factuality, helpfulness, language quality and unsafe hallucinations.

## Deployment

Do not train on the Render web service. The existing preview is a small CPU web instance and is not a suitable training GPU. Train on a GPU workstation/Colab/Kaggle or a dedicated training machine, then copy the resulting `checkpoint.pt` and `tokenizer.json` to a private model-artifact store or the SLM inference service. Do not commit large trained weights to Git.

The app must continue to use deterministic catalogue/booking APIs for live package prices, availability and booking actions. The SLM should compose language and suggestions; it must never invent or directly change a booking status.

## Dataset used in the Colab pilot

The Colab pilot uses [IndicVault](https://huggingface.co/datasets/maya-research/IndicVault), a public Hindi/Hinglish question-answer dataset whose Hugging Face dataset card declares the MIT licence. The notebook downloads `Hindi100k.json` and `Hinglish100k.json`, normalizes and deduplicates the question/response pairs, and combines them with Wanderly's small original travel seed corpus.

IndicVault spans several everyday topics and is **not a travel-only corpus**. It is intended to provide an Indian-language conversational foundation. Before production, build and evaluate a separate, larger travel-domain corpus, retain attribution/provenance, and confirm the licence and file version at the time of use.

The notebook stores prepared text, tokenizer, token caches, report and checkpoints in Google Drive. The data-preparation step skips downloading/rebuilding when it detects a complete verified corpus. Training supports `--resume-latest`; a tokenizer fingerprint prevents accidentally resuming with a different vocabulary.

## Other dataset starting points (review terms before using)

- [Bitext travel chatbot dataset](https://huggingface.co/datasets/bitext/Bitext-travel-llm-chatbot-training-dataset): English travel dialogues/QA; dataset card lists CDLA-Sharing-1.0, so review sharing obligations before commercial use.
- [VISAI tourism QA](https://huggingface.co/datasets/VISAI-AI/tourism_QA_english_complete): 10k Thailand tourism QA pairs; access requires accepting terms, and the card suggests CC BY 4.0. It is useful for retrieval/evaluation, but its geography is not Wanderly's India catalogue.
- [TravelPlanner](https://huggingface.co/datasets/osunlp/TravelPlanner): 1,225 planning benchmark queries, CC BY 4.0; use primarily for planning evaluation, not as the sole pretraining corpus.

These datasets are optional sources, not pretrained models. Download/import only after reviewing the dataset card, source provenance, licences and fit for Indian travel. Keep evaluation records out of the training set.


## Private inference service

A standalone authenticated API is included in server.py and Dockerfile. It runs only our own checkpoint; it does not proxy to a third-party LLM.

1. Train the model and tokenizer on a GPU machine using the steps above.
2. Copy checkpoint.pt and tokenizer.json to a private model directory (for the container below, mount this directory at /model).
3. Deploy the slm/Dockerfile as a separate web service with the repository root as the build context.
4. Set WANDERLY_SLM_DIR=/model and WANDERLY_SLM_INTERNAL_TOKEN to a long random secret on the inference service.
5. On the Wanderly website service, set WANDERLY_SLM_URL to the private inference service URL and set the same WANDERLY_SLM_INTERNAL_TOKEN.
6. Keep the inference endpoint private/restricted at the network layer where possible; the shared token is an additional control, not a substitute for network restrictions.

The inference service exposes authenticated GET /health and POST /generate. The main Wanderly backend calls these internal routes when WANDERLY_SLM_URL and the token are configured. Without the remote service, the app can load the model locally when PyTorch and the model artifacts are installed in the web container.

This image uses a generic Python base. For GPU inference, select a GPU-capable host and install a PyTorch wheel that matches its CUDA driver; the included requirements are a starting point, not a guarantee that every GPU host uses the same wheel. The service cannot answer generative chat until checkpoint.pt and tokenizer.json have been trained and mounted.


## Architecture smoke test

Before a long training run, execute python -m slm.smoke_test. It verifies forward pass, finite loss, gradient flow and autoregressive token generation on a tiny random configuration. This test checks code wiring only; it does not measure language quality.

For a quick pipeline-only run against the included tiny seed corpus, use a short context and a handful of steps: python -m slm.train --steps 20 --batch-size 4 --block-size 64 --eval-interval 10 --eval-batches 2. This deliberately overfits a tiny smoke-test corpus and is not a production training recipe.
