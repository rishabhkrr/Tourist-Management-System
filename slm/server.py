"""Private inference API for the self-trained Wanderly SLM.

Deploy this service only after placing our trained checkpoint.pt and tokenizer.json
in WANDERLY_SLM_DIR. Requests require a shared internal bearer token.
"""
import hmac
import os
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from .runtime import generate_chat, model_status

app=FastAPI(title="Wanderly SLM Inference",version="1.0.0")
INTERNAL_TOKEN=os.getenv("WANDERLY_SLM_INTERNAL_TOKEN","")

class GenerateRequest(BaseModel):
    system_prompt:str=Field(default="",max_length=8000)
    history:list[dict[str,str]]=Field(default_factory=list,max_length=12)
    max_new_tokens:int=Field(default=120,ge=8,le=180)

def authorize(authorization:str|None):
    if not INTERNAL_TOKEN:
        raise HTTPException(503,"SLM internal token is not configured on the inference service.")
    supplied=(authorization or "").removeprefix("Bearer ").strip()
    if not supplied or not hmac.compare_digest(supplied,INTERNAL_TOKEN):
        raise HTTPException(401,"Unauthorized SLM service request.")

@app.get("/health")
def health(authorization:str|None=Header(default=None)):
    authorize(authorization)
    status=model_status()
    return {"service":"Wanderly SLM","model":status["model"],"provider":"self_hosted",
            "configured":status["configured"],"checkpoint_present":status["checkpoint_present"],
            "tokenizer_present":status["tokenizer_present"],"weights_origin":"random_initialization"}

@app.post("/generate")
def generate(data:GenerateRequest,authorization:str|None=Header(default=None)):
    authorize(authorization)
    status=model_status()
    if not status["configured"]:
        raise HTTPException(503,"Wanderly SLM checkpoint/tokenizer are not installed.")
    try:
        reply=generate_chat(data.system_prompt,data.history,data.max_new_tokens)
        return {"reply":reply,"model":"Wanderly-SLM-v1","provider":"self_hosted"}
    except Exception as exc:
        raise HTTPException(502,f"Local SLM inference failed: {str(exc)[:300]}")
