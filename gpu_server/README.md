# Dramzen GPU Server (Vast.ai Deployment)

This standalone FastAPI service runs the real AI models on a single **24 GB+ VRAM GPU** (e.g. RTX 3090, RTX 4090, or A5000). It loads **one model at a time** behind a lock and explicitly unloads the previous model + calls `torch.cuda.empty_cache()` before loading the next.

- **LLM**: `Qwen/Qwen3-32B`
- **Image (Reference-Guided Keyframes)**: `black-forest-labs/FLUX.1-Kontext-dev` (`FluxKontextPipeline`, INT8 weight-only + CPU offload)
- **Video (Image-to-Video Clips)**: `Wan-AI/Wan2.2-I2V-A14B-Diffusers` (`WanImageToVideoPipeline` + `AutoencoderKLWan`)

## Vast.ai Setup Steps

1. **Pick a 24 GB+ GPU instance**
   - On Vast.ai, select a single GPU with at least **24 GB VRAM** (RTX 3090 / RTX 4090 / L4 / A5000) and at least **120 GB disk** on a persistent `/workspace` volume.
   - Choose a PyTorch / CUDA 12.4+ template (or build using the included `Dockerfile`).

2. **Open the port**
   - Expose TCP port **`8000`** (or set `PORT` to an open port mapped by Vast.ai's port forwarding rules, e.g. `-p 8000:8000`).

3. **Set environment variables**
   ```bash
   export API_KEY="your-strong-random-bearer-token"
   export PORT=8000
   export HF_HOME=/workspace/hf_cache
   export OUTPUT_DIR=/workspace/outputs
   export HF_TOKEN="hf_..."   # Required for gated black-forest-labs/FLUX.1-Kontext-dev
   ```

4. **Install dependencies & download model weights**
   ```bash
   cd gpu_server
   pip install -r requirements.txt
   chmod +x setup.sh
   ./setup.sh
   ```

5. **Run the FastAPI server**
   ```bash
   python app.py
   # or: uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}
   ```
   Verify with:
   ```bash
   curl http://localhost:8000/health
   ```

6. **Connect your Dramzen backend**
   Copy the Vast.ai public IP/port (or tunnel URL) and `API_KEY` into the root `.env` file used by `docker-compose.yml` or `backend/`:
   ```env
   GPU_SERVER_URL=http://<VAST_PUBLIC_IP>:<MAPPED_PORT>
   GPU_API_KEY=your-strong-random-bearer-token
   ```
   Restart the backend and Celery worker (`docker compose up -d --force-recreate backend worker`).
