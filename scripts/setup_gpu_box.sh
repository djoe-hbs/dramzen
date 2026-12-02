#!/usr/bin/env bash
# Dramzen GPU box — one-shot setup. Run this ON the GPU machine (Vast.ai / any CUDA Linux box).
#
#   export HF_TOKEN=hf_xxx            # needed once, FLUX.1-Kontext-dev is a gated model
#   bash scripts/setup_gpu_box.sh     # run from the repo root (or anywhere; it finds the repo)
#
# What it does, in order:
#   1. preflight (GPU, python, disk)         5. downloads all 3 model weights
#   2. installs ffmpeg/git/libgl (apt)       6. (re)starts the API server in the background
#   3. python venv + requirements            7. waits for /health and verifies auth
#   4. writes $WORKSPACE/dramzen-gpu.env (API key etc.) 8. prints the two lines to paste into the app server
#
# Safe to re-run: keeps the existing API key, skips finished downloads, restarts the server.
#
# Options (env vars):
#   WORKSPACE=/workspace   persistent volume (HF cache, outputs, venv, logs, .env)
#   PORT=8000              port the server listens on INSIDE this box (map it publicly in your host UI)
#   API_KEY=...            use a specific key instead of a generated one
#   HF_TOKEN=...           Hugging Face token (read once, stored in $WORKSPACE/.env, mode 600)
#   FLUX_QUANTIZE_INT8 / WAN_CPU_OFFLOAD   default to false on GPUs with >=60 GB VRAM (faster), true below that
# Flags:
#   --skip-models          don't download weights (already cached)
#   --no-start             set everything up but don't start the server
set -euo pipefail

SKIP_MODELS=0
NO_START=0
for arg in "$@"; do
  case "$arg" in
    --skip-models) SKIP_MODELS=1 ;;
    --no-start) NO_START=1 ;;
    -h|--help) sed -n '2,22p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

log()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33mWARN: %s\033[0m\n' "$*" >&2; }
die()  { printf '\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GPU_DIR="$REPO_DIR/gpu_server"
[ -f "$GPU_DIR/app.py" ] || die "gpu_server/app.py not found under $REPO_DIR (run this script from a full repo checkout)"

WORKSPACE="${WORKSPACE:-/workspace}"
PORT="${PORT:-8000}"
ENV_FILE="$WORKSPACE/dramzen-gpu.env"   # separate from any existing $WORKSPACE/.env (never overwritten)
VENV_DIR="$WORKSPACE/venv"
PID_FILE="$WORKSPACE/server.pid"
LOG_FILE="$WORKSPACE/server.log"

# --- 1. preflight -----------------------------------------------------------
log "1/8 Preflight"
command -v nvidia-smi >/dev/null 2>&1 || die "nvidia-smi not found — this must run on a machine with an NVIDIA GPU and driver"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader | sed 's/^/   GPU: /'
VRAM_MB="$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -1 | tr -d ' ')"
[ "${VRAM_MB:-0}" -ge 23000 ] || warn "GPU has <24 GB VRAM (${VRAM_MB} MB); Wan/FLUX may run out of memory"

# Prefer the image's own environment (Vast base images keep CUDA-matched torch in /venv/main).
if [ -x /venv/main/bin/python ]; then BASE_PY=/venv/main/bin/python; else BASE_PY="$(command -v python3 || true)"; fi
[ -n "$BASE_PY" ] || die "python3 not found"
"$BASE_PY" - <<'PY' || die "Python >= 3.10 is required"
import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)
PY
echo "   Python: $("$BASE_PY" --version) ($BASE_PY)"

mkdir -p "$WORKSPACE"
FREE_GB="$(df -Pk "$WORKSPACE" | awk 'NR==2 {print int($4/1024/1024)}')"
echo "   Free disk at $WORKSPACE: ${FREE_GB} GB"
[ "$FREE_GB" -ge 200 ] || warn "Less than 200 GB free; the three models take ~175 GB (Qwen ~65, Wan ~57, FLUX ~54)"

# --- 2. system packages -----------------------------------------------------
log "2/8 System packages (ffmpeg, git, libgl1)"
need_pkgs=()
command -v ffmpeg >/dev/null 2>&1 || need_pkgs+=(ffmpeg)
command -v git    >/dev/null 2>&1 || need_pkgs+=(git)
if [ "${#need_pkgs[@]}" -eq 0 ]; then
  echo "   already installed"
elif command -v apt-get >/dev/null 2>&1; then
  SUDO=""; [ "$(id -u)" -eq 0 ] || SUDO="sudo"
  $SUDO apt-get update -y
  $SUDO apt-get install -y --no-install-recommends "${need_pkgs[@]}" libgl1
else
  warn "apt-get not available; install manually: ${need_pkgs[*]}"
fi

# --- 3. python environment --------------------------------------------------
log "3/8 Python environment ($VENV_DIR)"
# --system-site-packages reuses torch already installed in the base interpreter; otherwise pip installs it.
if [ ! -x "$VENV_DIR/bin/python" ]; then
  "$BASE_PY" -m venv --system-site-packages "$VENV_DIR" \
    || die "could not create venv (try: apt-get install python3-venv)"
fi
PY="$VENV_DIR/bin/python"
"$PY" -m pip install --upgrade pip wheel >/dev/null
"$PY" -m pip install -r "$GPU_DIR/requirements.txt"
"$PY" - <<'PY'
import torch
print(f"   torch {torch.__version__}  cuda_available={torch.cuda.is_available()}")
assert torch.cuda.is_available(), "torch cannot see the GPU — check the CUDA build of torch / driver"
PY

# --- 4. config (.env) -------------------------------------------------------
log "4/8 Config ($ENV_FILE)"
get_env_val() { [ -f "$ENV_FILE" ] && grep -E "^$1=" "$ENV_FILE" | tail -1 | cut -d= -f2- || true; }

EXISTING_KEY="$(get_env_val API_KEY)"
EXISTING_HF="$(get_env_val HF_TOKEN)"
# Reuse values from a pre-existing $WORKSPACE/.env (read-only) so a box that was set up by hand keeps its key.
LEGACY_ENV="$WORKSPACE/.env"
if [ -f "$LEGACY_ENV" ]; then
  [ -n "$EXISTING_KEY" ] || EXISTING_KEY="$(grep -E '^(DRAMZEN_API_KEY|API_KEY)=' "$LEGACY_ENV" | tail -1 | cut -d= -f2- || true)"
  [ -n "$EXISTING_HF" ]  || EXISTING_HF="$(grep -E '^HF_TOKEN=' "$LEGACY_ENV" | tail -1 | cut -d= -f2- || true)"
fi
if [ -z "${API_KEY:-}" ]; then
  if [ -n "$EXISTING_KEY" ]; then
    API_KEY="$EXISTING_KEY"; echo "   keeping existing API key"
  else
    API_KEY="$("$BASE_PY" -c 'import secrets; print(secrets.token_urlsafe(32))')"; echo "   generated a new API key"
  fi
fi
strip_q() { local v="$1" sq="'" dq='"'; v="${v%"$dq"}"; v="${v#"$dq"}"; v="${v%"$sq"}"; v="${v#"$sq"}"; printf '%s' "$v"; }
EXISTING_KEY="$(strip_q "$EXISTING_KEY")"; EXISTING_HF="$(strip_q "$EXISTING_HF")"
HF_TOKEN="${HF_TOKEN:-$EXISTING_HF}"
if [ -z "$HF_TOKEN" ] && [ "$SKIP_MODELS" -eq 0 ]; then
  if [ -t 0 ]; then
    read -r -s -p "   Hugging Face token (hf_..., needed for gated FLUX.1-Kontext-dev): " HF_TOKEN; echo
  fi
  [ -n "$HF_TOKEN" ] || die "HF_TOKEN is required to download FLUX.1-Kontext-dev (accept its license on huggingface.co first), or pass --skip-models if weights are already cached"
fi

# Big GPUs (A100/H100 80 GB) keep everything resident; 24-48 GB cards need INT8 + CPU offload.
if [ "${VRAM_MB:-0}" -ge 60000 ]; then MEM_SAVER=false; else MEM_SAVER=true; fi
echo "   memory saver defaults: FLUX_QUANTIZE_INT8/WAN_CPU_OFFLOAD=$MEM_SAVER (VRAM ${VRAM_MB} MB)"

umask 077
cat > "$ENV_FILE" <<EOF
API_KEY=$API_KEY
PORT=$PORT
HF_HOME=$WORKSPACE/hf_cache
OUTPUT_DIR=$WORKSPACE/outputs
HF_TOKEN=$HF_TOKEN
FLUX_QUANTIZE_INT8=${FLUX_QUANTIZE_INT8:-$MEM_SAVER}
WAN_CPU_OFFLOAD=${WAN_CPU_OFFLOAD:-$MEM_SAVER}
EOF
chmod 600 "$ENV_FILE"
umask 022   # only the config file needs to be private
mkdir -p "$WORKSPACE/hf_cache" "$WORKSPACE/outputs"
set -a; . "$ENV_FILE"; set +a
export HF_HUB_ENABLE_HF_TRANSFER=0

# --- 5. model weights -------------------------------------------------------
if [ "$SKIP_MODELS" -eq 1 ]; then
  log "5/8 Model weights — skipped (--skip-models)"
else
  log "5/8 Model weights (Qwen3-32B, FLUX.1-Kontext-dev, Wan2.2-I2V-A14B) — first run takes a while"
  PATH="$VENV_DIR/bin:$PATH" bash "$GPU_DIR/setup.sh"
fi

if [ "$NO_START" -eq 1 ]; then
  log "Done (--no-start). Start later with: bash $0 --skip-models"
  exit 0
fi

# --- 6. (re)start the server ------------------------------------------------
log "6/8 Starting server on port $PORT"
if command -v supervisorctl >/dev/null 2>&1 && supervisorctl status dramzen-gpu >/dev/null 2>&1; then
  die "a supervisor program 'dramzen-gpu' already manages the server here. Restart it with: supervisorctl restart dramzen-gpu  (this script wrote its config to $ENV_FILE; use --no-start if you only wanted setup)"
fi
if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
  echo "   stopping previous server (pid $(cat "$PID_FILE"))"
  kill "$(cat "$PID_FILE")" || true
  for _ in $(seq 1 20); do kill -0 "$(cat "$PID_FILE")" 2>/dev/null || break; sleep 1; done
fi
if (command -v ss >/dev/null 2>&1 && ss -ltn "sport = :$PORT" 2>/dev/null | grep -q LISTEN)    && ! { [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; }; then
  die "port $PORT is already in use by another process; set PORT=<free port> and re-run"
fi
cd "$GPU_DIR"
# keep-alive 75s: avoids "Remote end closed connection" on idle pooled connections from the client.
nohup "$VENV_DIR/bin/python" -m uvicorn app:app --host 0.0.0.0 --port "$PORT" --timeout-keep-alive 75 \
  >> "$LOG_FILE" 2>&1 &
echo $! > "$PID_FILE"
echo "   pid $(cat "$PID_FILE"), log: $LOG_FILE"

# --- 7. verify --------------------------------------------------------------
log "7/8 Verifying"
ok=0
for _ in $(seq 1 60); do
  if curl -fsS -m 3 "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then ok=1; break; fi
  kill -0 "$(cat "$PID_FILE")" 2>/dev/null || { tail -30 "$LOG_FILE"; die "server exited during startup (see log above)"; }
  sleep 2
done
[ "$ok" -eq 1 ] || { tail -30 "$LOG_FILE"; die "server did not become healthy in 120s"; }
echo "   /health: $(curl -fsS -m 5 "http://127.0.0.1:$PORT/health")"
code="$(curl -s -o /dev/null -w '%{http_code}' -m 5 -H "Authorization: Bearer $API_KEY" "http://127.0.0.1:$PORT/jobs/setup-probe")"
[ "$code" = "404" ] && echo "   auth check: OK (valid key accepted)" || die "auth check failed (HTTP $code, expected 404)"
code="$(curl -s -o /dev/null -w '%{http_code}' -m 5 -H "Authorization: Bearer wrong" "http://127.0.0.1:$PORT/jobs/setup-probe")"
[ "$code" = "401" ] && echo "   auth check: OK (wrong key rejected)" || warn "wrong-key check returned HTTP $code (expected 401)"

# --- 8. hand-off ------------------------------------------------------------
log "8/8 Done"
PUB_HOST="${PUBLIC_IPADDR:-<this-box-public-ip>}"
PUB_PORT_VAR="VAST_TCP_PORT_$PORT"
PUB_PORT="${!PUB_PORT_VAR:-<public-port-mapped-to-$PORT: PORT must be an open port of this instance>}"
cat <<EOF

Paste these into the app server (scripts/setup_app_server.ps1 asks for them):

   GPU_SERVER_URL=http://$PUB_HOST:$PUB_PORT
   GPU_API_KEY=$API_KEY

Notes:
 - The key is also stored in $ENV_FILE (mode 600). Treat it like a password.
 - Plain HTTP: put a tunnel/HTTPS proxy in front if this is exposed beyond a trusted network.
 - Logs: tail -f $LOG_FILE      Stop: kill \$(cat $PID_FILE)      Re-run this script to restart.
 - Started with nohup: it does not survive a container recycle/reboot. For auto-restart on Vast, run it
   as a supervisor program (/etc/supervisor/conf.d) that executes: cd gpu_server && python app.py
 - PORT must be an open port of this instance (Vast fixes them at creation), otherwise it is unreachable
   from outside even though /health works locally.
 - Jobs are held in memory — restarting the server drops in-flight jobs.
 - The first request after switching models is slow (weights swap in VRAM).
EOF
