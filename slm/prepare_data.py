"""Prepare an original/licensed raw corpus into train.txt and val.txt."""
from __future__ import annotations
import argparse, csv, json, random, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "data" / "raw"
SEED_FILE = ROOT / "data" / "seed_corpus.jsonl"
OUT_DIR = ROOT / "artifacts" / "data"

def message_record(messages):
    parts=[]
    for msg in messages or []:
        role=str(msg.get("role","user")).lower()
        if role not in {"system","user","assistant"}: continue
        content=str(msg.get("content","")).strip()
        if content: parts.append(f"<|{role}|>\n{content}\n<|eos|>")
    return "\n".join(parts)

def record_to_text(record):
    if isinstance(record,str): return record.strip()
    if not isinstance(record,dict): return ""
    messages=record.get("messages")
    if isinstance(messages,list):
        return message_record(messages)
    text=record.get("text") or record.get("content") or record.get("document")
    if text: return str(text).strip()
    question=record.get("question") or record.get("input") or record.get("user")
    answer=record.get("answer") or record.get("output") or record.get("response")
    if question and answer:
        return f"<|user|>\n{str(question).strip()}\n<|assistant|>\n{str(answer).strip()}\n<|eos|>"
    return ""

def read_jsonl(path):
    rows=[]
    with path.open("r",encoding="utf-8") as handle:
        for line_no,line in enumerate(handle,1):
            if not line.strip(): continue
            try: rows.append(json.loads(line))
            except json.JSONDecodeError as exc: raise ValueError(f"Invalid JSONL in {path}:{line_no}: {exc}") from exc
    return rows

def collect_records():
    records=[]
    if SEED_FILE.exists(): records.extend(read_jsonl(SEED_FILE))
    RAW_DIR.mkdir(parents=True,exist_ok=True)
    for path in sorted(RAW_DIR.rglob("*")):
        if not path.is_file(): continue
        suffix=path.suffix.lower()
        if suffix==".txt":
            text=path.read_text(encoding="utf-8").strip()
            if text: records.append({"text":text,"source":str(path)})
        elif suffix==".jsonl":
            records.extend(read_jsonl(path))
        elif suffix==".csv":
            with path.open("r",encoding="utf-8-sig",newline="") as handle:
                for row in csv.DictReader(handle): records.append(row)
    texts=[]
    seen=set()
    for row in records:
        value=record_to_text(row)
        value=re.sub(r"\s+"," ",value).strip()
        if len(value)<40: continue
        key=re.sub(r"[^\w]+","",value.lower())
        if key in seen: continue
        seen.add(key);texts.append(value)
    return texts

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--val-ratio",type=float,default=0.05)
    parser.add_argument("--seed",type=int,default=42)
    args=parser.parse_args()
    if not 0.01 <= args.val_ratio <= 0.2: raise ValueError("--val-ratio must be between 0.01 and 0.2")
    texts=collect_records()
    if len(texts)<10: raise RuntimeError(f"Only {len(texts)} usable documents found; add more approved text data.")
    random.Random(args.seed).shuffle(texts)
    val_count=max(1,int(len(texts)*args.val_ratio))
    val_texts,texts=texts[:val_count],texts[val_count:]
    OUT_DIR.mkdir(parents=True,exist_ok=True)
    (OUT_DIR/"train.txt").write_text("\n".join(texts)+"\n",encoding="utf-8")
    (OUT_DIR/"val.txt").write_text("\n".join(val_texts)+"\n",encoding="utf-8")
    manifest={"documents":len(texts)+len(val_texts),"train_documents":len(texts),"validation_documents":len(val_texts),
              "train_characters":sum(map(len,texts)),"validation_characters":sum(map(len,val_texts)),
              "sources":["slm/data/seed_corpus.jsonl","slm/data/raw/*"]}
    (OUT_DIR/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(manifest,indent=2,ensure_ascii=False))
    if manifest["train_characters"]<1_000_000:
        print("WARNING: this is only a pipeline smoke-test corpus. Add substantially more licensed text before serious training.")

if __name__=="__main__": main()
