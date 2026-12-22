"""Fast architecture smoke test for the random-init Wanderly SLM."""
import math
import torch
from .config import ModelConfig
from .model import WanderlySLM

def main():
    torch.manual_seed(7)
    config=ModelConfig(vocab_size=300,block_size=32,n_layer=2,n_head=4,n_kv_head=2,n_embd=64,dropout=0.0)
    model=WanderlySLM(config)
    tokens=torch.randint(0,config.vocab_size,(2,16))
    logits,loss=model(tokens,tokens)
    assert logits.shape==(2,16,config.vocab_size),logits.shape
    assert loss is not None and math.isfinite(float(loss.item())),loss
    loss.backward()
    assert all(p.grad is not None for p in model.parameters() if p.requires_grad)
    generated=model.generate(tokens[:1,:5],max_new_tokens=3,temperature=0.0)
    assert generated.shape==(1,8),generated.shape
    print({"status":"passed","parameters":model.parameter_count(),"loss":float(loss.item()),"generated_shape":list(generated.shape)})

if __name__=="__main__": main()
