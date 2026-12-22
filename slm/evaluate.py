"""Report held-out next-token loss and perplexity for the trained Wanderly SLM."""
import json, math
from pathlib import Path
import numpy as np
import torch
from tokenizers import Tokenizer
from .config import ModelConfig
from .model import WanderlySLM
from .train import get_batch

ROOT=Path(__file__).resolve().parent
ARTIFACTS=ROOT/"artifacts"

@torch.no_grad()
def main():
    checkpoint_path=ARTIFACTS/"checkpoint.pt"
    if not checkpoint_path.exists(): raise FileNotFoundError("No trained checkpoint found.")
    device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint=torch.load(checkpoint_path,map_location=device,weights_only=False)
    config=ModelConfig(**checkpoint["config"])
    model=WanderlySLM(config).to(device);model.load_state_dict(checkpoint["model_state"]);model.eval()
    val=np.fromfile(ARTIFACTS/"val.bin",dtype=np.uint16)
    losses=[]
    for _ in range(50):
        x,y=get_batch(val,8,config.block_size,device)
        _,loss=model(x,y);losses.append(float(loss.item()))
    loss=sum(losses)/len(losses)
    report={"checkpoint_step":checkpoint["step"],"parameters":model.parameter_count(),
            "validation_loss":loss,"validation_perplexity":math.exp(min(loss,20)),
            "warning":"Perplexity measures next-token prediction, not factual correctness or booking safety."}
    (ARTIFACTS/"evaluation.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))

if __name__=="__main__": main()
