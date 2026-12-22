"""Local inference runtime for the Wanderly model trained from random initialization."""
from __future__ import annotations
import os
from pathlib import Path
import torch
from tokenizers import Tokenizer
from .config import ModelConfig
from .model import WanderlySLM

ROOT=Path(__file__).resolve().parent
_CACHE={}

def artifact_dir() -> Path:
    return Path(os.getenv("WANDERLY_SLM_DIR",str(ROOT/"artifacts"))).expanduser()

def model_status() -> dict:
    folder=artifact_dir()
    checkpoint=folder/"checkpoint.pt"
    tokenizer=folder/"tokenizer.json"
    return {
        "configured":checkpoint.is_file() and tokenizer.is_file(),
        "model":"Wanderly-SLM-v1",
        "provider":"self_hosted",
        "artifact_dir":str(folder),
        "checkpoint_present":checkpoint.is_file(),
        "tokenizer_present":tokenizer.is_file(),
        "weights_origin":"random_initialization",
    }

def _load():
    folder=artifact_dir()
    checkpoint_path=folder/"checkpoint.pt"
    tokenizer_path=folder/"tokenizer.json"
    if not checkpoint_path.is_file() or not tokenizer_path.is_file():
        raise RuntimeError("WANDERLY_SLM_NOT_TRAINED: add the trained Wanderly checkpoint.pt and tokenizer.json.")
    stamp=(checkpoint_path.stat().st_mtime_ns,tokenizer_path.stat().st_mtime_ns)
    cache_key=str(folder)
    if cache_key in _CACHE and _CACHE[cache_key]["stamp"]==stamp:
        return _CACHE[cache_key]
    device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint=torch.load(checkpoint_path,map_location=device,weights_only=False)
    config=ModelConfig(**checkpoint["config"])
    model=WanderlySLM(config).to(device)
    model.load_state_dict(checkpoint["model_state"])
    model.eval()
    tokenizer=Tokenizer.from_file(str(tokenizer_path))
    _CACHE[cache_key]={"stamp":stamp,"device":device,"model":model,"tokenizer":tokenizer,"checkpoint":checkpoint}
    return _CACHE[cache_key]

@torch.inference_mode()
def generate_chat(system_prompt: str, history: list[dict[str,str]], max_new_tokens: int=120) -> str:
    loaded=_load()
    model=loaded["model"];tokenizer=loaded["tokenizer"];device=loaded["device"]
    # Keep prompt size bounded. Dynamic catalogue/booking context is inserted by
    # the app; live prices and actions still come from the database APIs.
    prompt_parts=[f"<|system|>\n{system_prompt[:900]}\n"]
    selected=history[-6:]
    for item in selected:
        role=item.get("role","user")
        if role not in {"user","assistant"}: continue
        content=str(item.get("content",""))[:550]
        prompt_parts.append(f"<|{role}|>\n{content}\n<|eos|>\n")
    prompt_parts.append("<|assistant|>\n")
    encoded=tokenizer.encode("".join(prompt_parts)).ids
    reserve=min(max_new_tokens,160)
    encoded=encoded[-max(8,model.config.block_size-reserve):]
    input_ids=torch.tensor([encoded],dtype=torch.long,device=device)
    eos_id=tokenizer.token_to_id("<|eos|>")
    output=model.generate(input_ids,max_new_tokens=reserve,temperature=0.75,top_k=40,eos_id=eos_id)[0]
    generated=output[len(encoded):].tolist()
    # Do not allow the model to start a new chat turn in the visible answer.
    stop_ids={tokenizer.token_to_id("<|system|>"),tokenizer.token_to_id("<|user|>"),tokenizer.token_to_id("<|assistant|>")}
    for index,token_id in enumerate(generated):
        if token_id in stop_ids:
            generated=generated[:index]
            break
    reply=tokenizer.decode(generated,skip_special_tokens=True).strip()
    if not reply:
        raise RuntimeError("The trained Wanderly SLM generated an empty response.")
    return reply[:3000]
