# Dramzen — AI Micro-Drama Episode Generator

Dramzen is a full-stack monorepo for generating serialized AI micro-drama episodes with character consistency, scene-to-scene visual continuity, a script review gate, and resumable per-shot pipelines. It runs **end-to-end without a GPU in Mock Mode** and switches to real models on a remote **Vast.ai 24 GB+ GPU server** by setting two environment variables.

## Architecture

- `backend/`: Django + Django REST Framework, Celery + Redis, PostgreSQL (SQLite for local dev without Docker)
- `frontend/`: React + TypeScript + Vite, TanStack Query, Tailwind CSS
- `gpu_server/`: Standalone FastAPI inference service for Vast.ai (`Qwen/Qwen3-32B`, `black-forest-labs/FLUX.1-Kontext-dev`, `Wan-AI/Wan2.2-I2V-A14B-Diffusers`)
- `docker-compose.yml`: Runs `db`, `redis`, `backend`, `worker`, and `frontend`

### Episode Pipeline
1. **Script**: LLM reads the story bible (`premise`, `characters`, `summary`, `open_threads`) and writes the next episode script plus 8–15 shots (`order`, `scene_id`, `prompt`, `characters`).
2. **Review Gate**: Pipeline pauses at `review` until the user approves or edits the script and shots.
3. **Keyframes**: Image model generates each shot's first frame using the reference images of all characters present in that shot.
4. **Clips**: Video model animates each shot into a ~5s clip. Consecutive shots sharing the same `scene_id` extract the previous clip's last frame via `ffmpeg` as the start image.
5. **Stitch**: `ffmpeg` concatenates all shot clips into a single downloadable MP4.
6. **Memory Update**: LLM rewrites the series running summary and open plot threads; newly introduced characters get reference images generated and saved.

Every pipeline step updates status and is **resumable per shot** (completed shots are never redone).

---

## One-Command Setup

Two scripts set everything up; each is safe to re-run.

**1. GPU box** (run on the NVIDIA machine, e.g. Vast.ai; needs a Hugging Face token with FLUX.1-Kontext-dev access):
```bash
export HF_TOKEN=hf_xxx
bash scripts/setup_gpu_box.sh        # installs deps, downloads the 3 models, starts the server, verifies auth
```
It prints `GPU_SERVER_URL` / `GPU_API_KEY` at the end. Flags: `--skip-models`, `--no-start`. Env: `WORKSPACE`, `PORT`, `API_KEY`.

**2. App server** (Docker Desktop required; Windows PowerShell):
```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_app_server.ps1 -GpuUrl http://<ip>:<port>
# prompts for the GPU API key (hidden); use -Mock to run without a GPU
```
It writes `.env`, checks the GPU server and key, builds and starts all containers, and waits until the API reports `mode=gpu`. UI: http://localhost:3000.

---

## Mode 1: Mock Mode (No GPU Required)

When `GPU_SERVER_URL` is unset or empty, `get_gpu_client()` uses `MockGPUClient` (canned multi-episode scripts, Pillow placeholder keyframes/portraits, and real `ffmpeg`-generated H.264 placeholder clips).

### Quick Start with Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

- **Frontend UI**: http://localhost:3000
- **Backend API**: http://localhost:8000/api/health/

### Running a 3-Episode Series in Mock Mode
1. Open http://localhost:3000 and create a series (with premise and initial characters).
2. Click **Generate next episode** on the series page.
3. Wait a moment for the script step to finish and pause at the **Review Gate**.
4. Optionally edit the script or any shot prompt, then click **Approve script**.
5. Watch live polling progress through Keyframes → Clips → Stitch → Memory Update, then play or download the final MP4.
6. Repeat for Episode 2 and Episode 3 — notice the running summary, open plot threads, and newly generated characters evolve automatically across episodes.

---

## Mode 2: Real GPU Mode (Vast.ai 24 GB+ GPU)

See [`gpu_server/README.md`](gpu_server/README.md) for complete Vast.ai instructions. Summary:

1. Rent a single **24 GB+ VRAM** instance on Vast.ai (RTX 3090 / RTX 4090 / A5000) with port `8000` exposed and persistent `/workspace` storage.
2. On the GPU box:
   ```bash
   cd gpu_server
   export API_KEY="your-strong-bearer-token"
   export HF_TOKEN="hf_..."   # needed for gated black-forest-labs/FLUX.1-Kontext-dev
   pip install -r requirements.txt
   chmod +x setup.sh && ./setup.sh
   python app.py
   ```
3. In your root `.env` file, point Dramzen to your Vast.ai box:
   ```env
   GPU_SERVER_URL=http://<VAST_PUBLIC_IP>:<MAPPED_PORT>
   GPU_API_KEY=your-strong-bearer-token
   ```
4. Restart the backend and worker:
   ```bash
   docker compose up -d --force-recreate backend worker
   ```
   The header badge in the UI will switch to **GPU Server Connected**.

---

## REST API Reference

| Method & Path | Purpose |
|---|---|
| `GET /api/health/` | Service health and active mode (`mock` / `gpu`) |
| `GET, POST /api/series/` | List or create a series |
| `GET, PATCH, DELETE /api/series/{id}/` | Series detail, story bible, cast, and episodes |
| `GET, POST /api/series/{id}/characters/` | List or add characters |
| `GET, PATCH, DELETE /api/characters/{id}/` | Edit character or upload reference image |
| `POST /api/characters/{id}/regenerate-reference/` | Generate/refresh character portrait |
| `POST /api/series/{id}/episodes/generate/` | Create next episode and start script step |
| `GET, PATCH /api/episodes/{id}/` | Retrieve or edit episode script/title |
| `POST /api/episodes/{id}/approve/` | Approve script at review gate and run full pipeline |
| `POST /api/episodes/{id}/resume/` | Resume failed episode without redoing finished shots |
| `GET /api/episodes/{id}/status/` | Poll live episode + per-shot progress |
| `GET /api/episodes/{id}/download/` | Download final stitched MP4 |
| `PATCH /api/shots/{id}/` | Edit shot prompt / scene / characters |
| `POST /api/shots/{id}/regenerate/` | Regenerate one shot (and re-stitch if complete) |

---

## Running Tests

### Backend Pipeline Tests (inside Docker or local venv with ffmpeg)
```bash
docker compose run --rm backend pytest -v
```

### GPU Server Unit Tests (mocked models)
```bash
cd gpu_server
pytest -v
```

### Frontend Typecheck & Build
```bash
cd frontend
npm install && npm run build
```
