"""Generate a completion from a locally trained Wanderly SLM checkpoint."""
import argparse
from pathlib import Path
import torch
from tokenizers import Tokenizer
from .model import WanderlySLM
from .config import ModelConfig

ROOT=Path(__file__).resolve().parent
ARTIFACTS=ROOT/"artifacts"

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--prompt",default="<|user|>Hello Wanderly. What can you help me with?<|assistant|>")
    parser.add_argument("--max-new-tokens",type=int,default=160)
    parser.add_argument("--temperature",type=float,default=0.8)
    parser.add_argument("--top-k",type=int,default=40)
    args=parser.parse_args()
    checkpoint_path=ARTIFACTS/"checkpoint.pt"
    if not checkpoint_path.exists(): raise FileNotFoundError("No trained Wanderly checkpoint yet. Run python -m slm.train.")
    device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint=torch.load(checkpoint_path,map_location=device,weights_only=False)
    config=ModelConfig(**checkpoint["config"])
    model=WanderlySLM(config).to(device);model.load_state_dict(checkpoint["model_state"]);model.eval()
    tokenizer=Tokenizer.from_file(str(ARTIFACTS/"tokenizer.json"))
    encoded=tokenizer.encode(args.prompt).ids
    input_ids=torch.tensor([encoded],dtype=torch.long,device=device)
    output=model.generate(input_ids,args.max_new_tokens,args.temperature,args.top_k,tokenizer.token_to_id("<|eos|>"))
    generated=output[0,len(encoded):].tolist()
    print(tokenizer.decode(generated,skip_special_tokens=True))

if __name__=="__main__": main()
