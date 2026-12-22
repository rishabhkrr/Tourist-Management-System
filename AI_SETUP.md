# Wanderly AI, ML and from-scratch SLM

Wanderly has a customer-facing travel assistant, persistent chat sessions, catalogue-grounded package recommendations, and an admin AI workspace. The language model is **our own model trained from random initialization**. It does not use pretrained Qwen, Llama, Gemma, GPT or Gemini weights, and the chat backend does not call an external hosted LLM API.

## The in-house SLM

Source code and training guide are in the slm/ folder. The starter v1 is a compact decoder-only Transformer implemented in PyTorch:

- 6 decoder blocks, width 384, 6 query heads / 2 KV heads, 512-token context.
- RMSNorm, rotary position embeddings, grouped-query causal attention and SwiGLU.
- New byte-level BPE tokenizer trained on our approved corpus (up to an 8,192-token vocabulary).
- Random weight initialization, next-token training, validation, checkpointing and local generation.

The app only marks the model as connected when both a trained checkpoint and tokenizer are installed and the local PyTorch runtime is available. Until then, the chatbot uses the safe live-catalogue recommendation fallback. There is no API key to add for the SLM.

## Train your own model

The recommended setup is the maintained Google Colab notebook:

- [Open Wanderly SLM Colab training notebook](https://colab.research.google.com/github/rishabhkrr/Tourist-Management-System/blob/modernization/react-python/notebooks/Wanderly_SLM_Colab_Training.ipynb)
- Select a T4 GPU runtime and run all cells.
- The notebook uses public Hindi/Hinglish IndicVault QA data (MIT licence), combines Wanderly's original travel seed examples, and writes tokenizer, token files, report and checkpoints to `MyDrive/WanderlySLM/artifacts`.
- It reuses a verified saved corpus after a Colab reconnect and resumes from `latest_checkpoint.pt` when the tokenizer fingerprint matches.
- The current 3,000-step run is a limited research pilot, not a production-ready travel assistant. Dedicated India travel-domain data and human evaluation are still required.

Use a GPU workstation, Colab/Kaggle GPU runtime or a dedicated training machine. Do not train on the low-memory Render website instance.

1. Install dependencies: pip install -r slm/requirements.txt
2. Prepare corpus: python -m slm.prepare_data
3. Train tokenizer: python -m slm.train_tokenizer
4. Train from random weights: python -m slm.train --steps 10000 --batch-size 16
5. Generate a sample: python -m slm.generate --prompt "<|user|>Plan a 3-day family trip under ₹25000.<|assistant|>"
6. Evaluate held-out loss: python -m slm.evaluate

Add approved text files, JSONL or CSV records to slm/data/raw/. The included seed corpus is only a tiny pipeline smoke-test set; it cannot train a useful chat model. A serious domain SLM needs a much larger, carefully cleaned corpus. Keep a separate validation set, retain source/licence metadata, deduplicate records, and do not include customer PII, private booking histories, passwords, OTPs or payment data.

A second supervised chat-training run can initialize from our own base checkpoint using --init-checkpoint after preparing a curated role-tagged chat corpus with the same tokenizer and architecture. This is still our model: all weights originate from random initialization and only continue training on approved Wanderly data.

## Datasets to review (optional)

- Bitext travel chatbot dataset provides English travel conversations; its dataset card lists CDLA-Sharing-1.0. Review sharing obligations before commercial training.
- VISAI tourism QA lists 10,000 Thailand tourism QA pairs and suggests CC BY 4.0; access requires accepting its terms. It is not a substitute for Indian destination coverage.
- TravelPlanner is a 1,225-query travel-planning benchmark under CC BY 4.0; use mainly for held-out evaluation, not as the sole pretraining dataset.

These are data sources, not models. Download/import only after reviewing current dataset cards, provenance and usage terms. Include India-specific facts from sources you are authorised to use.

## App integration and private inference

A separate authenticated inference API is provided in slm/server.py and slm/Dockerfile. Train the checkpoint on a GPU machine, mount checkpoint.pt and tokenizer.json at /model in that service, and set:

- Inference service: WANDERLY_SLM_DIR=/model
- Inference service: WANDERLY_SLM_INTERNAL_TOKEN=<long random secret>
- Wanderly web service: WANDERLY_SLM_URL=<private inference service URL>
- Wanderly web service: WANDERLY_SLM_INTERNAL_TOKEN=<same secret>

The website backend calls only this private Wanderly-owned inference service. The service verifies the shared bearer token and runs our own checkpoint. The web backend can also load the model locally when PyTorch and artifacts are installed in the same container, but a separate GPU inference service is recommended for the Render preview.

The current preview doesn't contain trained weights and the Render free web instance isn't a suitable GPU training environment. The custom model must be trained first and then installed on a suitable inference machine. Don't commit large weight files to Git. No third-party model API key is required.

## Current ML features

- TF-IDF content-based recommendation with budget/category preferences.
- Booking demand trend projection from live database records (not a learned forecasting model).
- Popular package/destination and cancellation metrics.
- Assistant sessions and message feedback.

The SLM composes language; the live database remains the source of truth for current package prices, active status and a signed-in traveller's bookings. It cannot independently confirm a reservation, issue a refund or update booking data.
