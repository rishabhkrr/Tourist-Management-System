FROM python:3.11-slim
WORKDIR /app

# This image serves only the Wanderly-owned model. Train the checkpoint separately
# on a GPU machine and mount checkpoint.pt + tokenizer.json at /model.
COPY slm/requirements.txt /app/slm/requirements.txt
RUN pip install --no-cache-dir -r /app/slm/requirements.txt
COPY slm/ /app/slm/

ENV PYTHONUNBUFFERED=1
ENV WANDERLY_SLM_DIR=/model
EXPOSE 8000
CMD ["uvicorn", "slm.server:app", "--host", "0.0.0.0", "--port", "8000"]
