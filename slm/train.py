"""Train the Wanderly decoder-only Transformer from random weights."""
from __future__ import annotations
import argparse, hashlib, json, math, random
from pathlib import Path
import numpy as np
import torch
from tokenizers import Tokenizer
from .config import ModelConfig
from .model import WanderlySLM

ROOT=Path(__file__).resolve().parent
ARTIFACTS=ROOT/"artifacts"

def load_tokens(path):
    if not path.exists(): raise FileNotFoundError(f"Missing {path}. Run prepare_data and train_tokenizer first.")
    tokens=np.fromfile(path,dtype=np.uint16)
    if len(tokens)<1000: raise RuntimeError(f"Dataset {path} has only {len(tokens)} tokens; add more training text.")
    return tokens

def encode_text_streaming(text_path, output_path, tokenizer, chunk_chars=250_000):
    """Encode a large line-oriented text corpus without loading it all into RAM."""
    total_tokens = 0
    buffer = []
    buffered_chars = 0

    def flush(handle):
        nonlocal total_tokens, buffer, buffered_chars
        if not buffer:
            return
        chunk = "".join(buffer)
        ids = tokenizer.encode(chunk).ids
        if ids and max(ids) > 65535:
            raise ValueError("Tokenizer vocabulary is too large for the current uint16 data writer.")
        np.asarray(ids, dtype=np.uint16).tofile(handle)
        total_tokens += len(ids)
        buffer = []
        buffered_chars = 0

    with text_path.open("r", encoding="utf-8") as source, output_path.open("wb") as output:
        for line in source:
            buffer.append(line)
            buffered_chars += len(line)
            if buffered_chars >= chunk_chars:
                flush(output)
        flush(output)

    return total_tokens


def encode_splits():
    tokenizer_path=ARTIFACTS/"tokenizer.json"
    if not tokenizer_path.exists(): raise FileNotFoundError("Run python -m slm.train_tokenizer first.")
    tokenizer=Tokenizer.from_file(str(tokenizer_path))
    for split in ("train","val"):
        txt=ARTIFACTS/"data"/f"{split}.txt"
        if not txt.exists(): raise FileNotFoundError("Run python -m slm.prepare_data first.")
        token_count = encode_text_streaming(txt, ARTIFACTS/f"{split}.bin", tokenizer)
        if token_count < 1000:
            raise RuntimeError(f"{split} contains only {token_count} tokens; add more training data.")
        print(f"{split}: {token_count:,} tokens")
    return tokenizer

def get_batch(data,batch_size,block_size,device):
    max_start=len(data)-block_size-1
    if max_start<=0: raise RuntimeError(f"Need more than {block_size+1} tokens; got {len(data)}.")
    starts=np.random.randint(0,max_start,size=batch_size)
    batch=np.stack([data[s:s+block_size+1].astype(np.int64) for s in starts])
    x=torch.from_numpy(batch[:,:-1]).to(device)
    y=torch.from_numpy(batch[:,1:]).to(device)
    return x,y

@torch.no_grad()
def estimate_loss(model,train_data,val_data,batch_size,block_size,device,batches=20):
    model.eval();result={}
    for name,data in (("train",train_data),("val",val_data)):
        losses=[]
        for _ in range(batches):
            x,y=get_batch(data,batch_size,block_size,device)
            _,loss=model(x,y);losses.append(float(loss.item()))
        result[name]=sum(losses)/len(losses)
    model.train()
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--steps",type=int,default=10000)
    parser.add_argument("--batch-size",type=int,default=16)
    parser.add_argument("--block-size",type=int,default=512)
    parser.add_argument("--learning-rate",type=float,default=3e-4)
    parser.add_argument("--eval-interval",type=int,default=250)
    parser.add_argument("--eval-batches",type=int,default=20)
    parser.add_argument("--resume",type=str,default="")
    parser.add_argument("--resume-latest",action="store_true",help="Resume from slm/artifacts/latest_checkpoint.pt when it exists.")
    parser.add_argument("--init-checkpoint",type=str,default="")
    parser.add_argument("--seed",type=int,default=42)
    args=parser.parse_args()
    random.seed(args.seed);np.random.seed(args.seed);torch.manual_seed(args.seed)
    ARTIFACTS.mkdir(parents=True,exist_ok=True)
    tokenizer_path=ARTIFACTS/"tokenizer.json"
    if not tokenizer_path.exists(): encode_splits()
    tokenizer=Tokenizer.from_file(str(tokenizer_path))
    if not (ARTIFACTS/"train.bin").exists() or not (ARTIFACTS/"val.bin").exists(): encode_splits()
    train_data=load_tokens(ARTIFACTS/"train.bin");val_data=load_tokens(ARTIFACTS/"val.bin")
    if min(len(train_data),len(val_data))<=args.block_size+1:
        raise RuntimeError("Both train and validation splits must exceed block_size + 1 tokens. Add more data or reduce --block-size.")
    config=ModelConfig(vocab_size=tokenizer.get_vocab_size(),block_size=args.block_size)
    tokenizer_fingerprint=hashlib.sha256(tokenizer_path.read_bytes()).hexdigest()
    device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model=WanderlySLM(config).to(device)
    optimizer=torch.optim.AdamW(model.parameters(),lr=args.learning_rate,betas=(0.9,0.95),weight_decay=0.1)
    start_step=0;best_val=float("inf")
    resume_path=args.resume
    latest_path=ARTIFACTS/"latest_checkpoint.pt"
    if args.resume_latest and not resume_path and latest_path.exists():
        resume_path=str(latest_path)
    if resume_path:
        checkpoint=torch.load(resume_path,map_location=device,weights_only=False)
        if checkpoint["config"]!=config.to_dict():
            raise ValueError("Resume config mismatch. Use a fresh output directory or a compatible checkpoint.")
        if checkpoint.get("tokenizer_fingerprint") != tokenizer_fingerprint:
            raise ValueError("Checkpoint tokenizer does not match the current tokenizer. Do not resume with a different vocabulary; start a fresh training run.")
        model.load_state_dict(checkpoint["model_state"]);optimizer.load_state_dict(checkpoint["optimizer_state"])
        start_step=int(checkpoint["step"]);best_val=float(checkpoint.get("best_val_loss",float("inf")))
        print(f"Resumed training from {resume_path} at step {start_step}")
    elif args.init_checkpoint:
        checkpoint=torch.load(args.init_checkpoint,map_location=device,weights_only=False)
        if checkpoint["config"]["vocab_size"]!=config.vocab_size:
            raise ValueError("SFT tokenizer vocabulary must match the base checkpoint.")
        if checkpoint["config"]["n_embd"]!=config.n_embd or checkpoint["config"]["n_layer"]!=config.n_layer:
            raise ValueError("SFT architecture must match the base checkpoint.")
        model.load_state_dict(checkpoint["model_state"])
        print(f"Initialized from Wanderly-owned checkpoint: {args.init_checkpoint}")
    print(f"Device: {device} | parameters: {model.parameter_count():,} | vocab: {config.vocab_size:,}")
    print(f"Training tokens: {len(train_data):,} | validation tokens: {len(val_data):,}")
    if start_step >= args.steps:
        print(f"Training already reached requested step {args.steps}.")
        print(f"Best checkpoint: {ARTIFACTS/'checkpoint.pt'}")
        return
    model.train()
    for step in range(start_step,args.steps):
        if step%args.eval_interval==0 or step==args.steps-1:
            losses=estimate_loss(model,train_data,val_data,args.batch_size,args.block_size,device,args.eval_batches)
            print(f"step {step}: train loss {losses['train']:.4f} | val loss {losses['val']:.4f}", flush=True)
            best_path = ARTIFACTS/"checkpoint.pt"
            improved = losses["val"] < best_val
            if improved or not best_path.exists():
                best_val = losses["val"]
                best_state={"model_state":model.state_dict(),"optimizer_state":optimizer.state_dict(),
                            "config":config.to_dict(),"step":step,"best_val_loss":best_val,
                            "parameter_count":model.parameter_count(),"training_seed":args.seed,
                            "tokenizer_fingerprint":tokenizer_fingerprint}
                torch.save(best_state,best_path)
                print(f"Saved best checkpoint at step {step}.", flush=True)
            # Store the current best validation loss in the resumable checkpoint.
            latest_state={"model_state":model.state_dict(),"optimizer_state":optimizer.state_dict(),
                          "config":config.to_dict(),"step":step,"best_val_loss":best_val,
                          "parameter_count":model.parameter_count(),"training_seed":args.seed,
                          "tokenizer_fingerprint":tokenizer_fingerprint}
            torch.save(latest_state, latest_path)
        x,y=get_batch(train_data,args.batch_size,args.block_size,device)
        optimizer.zero_grad(set_to_none=True)
        _,loss=model(x,y)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.0)
        optimizer.step()

    # Save the final optimizer/model state as the latest resumable state.
    final_state={"model_state":model.state_dict(),"optimizer_state":optimizer.state_dict(),
                 "config":config.to_dict(),"step":args.steps,"best_val_loss":best_val,
                 "parameter_count":model.parameter_count(),"training_seed":args.seed,
                 "tokenizer_fingerprint":tokenizer_fingerprint}
    torch.save(final_state,latest_path)
    print(f"Training complete. Best checkpoint: {ARTIFACTS/'checkpoint.pt'}", flush=True)
    print(f"Latest resumable checkpoint: {latest_path}", flush=True)

if __name__=="__main__": main()
