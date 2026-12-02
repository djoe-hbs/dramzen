#!/usr/bin/env bash
set -euo pipefail

# Persistent HuggingFace cache directory (mount /workspace on Vast.ai)
export HF_HOME="${HF_HOME:-/workspace/hf_cache}"
mkdir -p "$HF_HOME" "${OUTPUT_DIR:-/workspace/outputs}"

LLM_MODEL_ID="${LLM_MODEL_ID:-Qwen/Qwen3-32B}"
IMAGE_MODEL_ID="${IMAGE_MODEL_ID:-black-forest-labs/FLUX.1-Kontext-dev}"
VIDEO_MODEL_ID="${VIDEO_MODEL_ID:-Wan-AI/Wan2.2-I2V-A14B-Diffusers}"

echo "=== Dramzen GPU Server Weight Downloader ==="
echo "HF_HOME=$HF_HOME"
echo "LLM_MODEL_ID=$LLM_MODEL_ID"
echo "IMAGE_MODEL_ID=$IMAGE_MODEL_ID"
echo "VIDEO_MODEL_ID=$VIDEO_MODEL_ID"

if [ -n "${HF_TOKEN:-}" ]; then
  echo "Logging into Hugging Face Hub with HF_TOKEN..."
  python -c "import os; from huggingface_hub import login; login(token=os.environ['HF_TOKEN'])"
else
  echo "WARNING: HF_TOKEN is not set. Gated models (e.g. black-forest-labs/FLUX.1-Kontext-dev) require HF_TOKEN."
fi

python - <<PY
import os
from huggingface_hub import snapshot_download

models = [
    os.environ.get("LLM_MODEL_ID", "Qwen/Qwen3-32B"),
    os.environ.get("IMAGE_MODEL_ID", "black-forest-labs/FLUX.1-Kontext-dev"),
    os.environ.get("VIDEO_MODEL_ID", "Wan-AI/Wan2.2-I2V-A14B-Diffusers"),
]

for model_id in models:
    print(f"Downloading {model_id}...")
    snapshot_download(repo_id=model_id)
    print(f"Done: {model_id}")
PY

echo "=== All model weights cached in $HF_HOME ==="
