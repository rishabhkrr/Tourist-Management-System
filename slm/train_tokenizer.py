"""Train Wanderly's own ByteLevel BPE tokenizer from the train split."""
import argparse
from pathlib import Path
from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers

ROOT=Path(__file__).resolve().parent
DATA_DIR=ROOT/"artifacts"/"data"
OUT_DIR=ROOT/"artifacts"
SPECIAL_TOKENS=["<|pad|>","<|unk|>","<|bos|>","<|eos|>","<|system|>","<|user|>","<|assistant|>"]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--vocab-size",type=int,default=8192)
    args=parser.parse_args()
    train_path=DATA_DIR/"train.txt"
    if not train_path.exists(): raise FileNotFoundError("Run python -m slm.prepare_data first.")
    OUT_DIR.mkdir(parents=True,exist_ok=True)
    tokenizer=Tokenizer(models.BPE(unk_token="<|unk|>"))
    tokenizer.pre_tokenizer=pre_tokenizers.ByteLevel(add_prefix_space=False)
    tokenizer.decoder=decoders.ByteLevel()
    trainer=trainers.BpeTrainer(vocab_size=args.vocab_size,special_tokens=SPECIAL_TOKENS,
                               initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
                               min_frequency=2,show_progress=True)
    tokenizer.train([str(train_path)],trainer)
    path=OUT_DIR/"tokenizer.json"
    tokenizer.save(str(path))
    print(f"Saved custom tokenizer: {path}")
    print(f"Vocabulary size: {tokenizer.get_vocab_size()}")
    print("Round-trip check:",tokenizer.decode(tokenizer.encode("नमस्ते Wanderly").ids,skip_special_tokens=False))

if __name__=="__main__": main()
