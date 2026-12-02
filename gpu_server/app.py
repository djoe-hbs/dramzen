import base64
import io
import logging
import os
import secrets
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from PIL import Image
from pydantic import BaseModel, Field

from model_manager import SingleModelManager

OUTPUT_DIR = Path(os.environ.get("OUTPUT_DIR", "./outputs")).resolve()
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

API_KEY = os.environ.get("API_KEY", "").strip()
security = HTTPBearer(auto_error=False)


def verify_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> None:
    if not API_KEY:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server API_KEY environment variable is not configured.",
        )
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not secrets.compare_digest(credentials.credentials, API_KEY)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing Bearer token.",
        )


app = FastAPI(title="Dramzen GPU Server", version="1.0.0")
manager = SingleModelManager()

# Single-worker executor guarantees jobs execute sequentially on the 1 GPU
executor = ThreadPoolExecutor(max_workers=1)
JOBS: dict[str, dict[str, Any]] = {}
FILES: dict[str, Path] = {}


class LLMGenerateRequest(BaseModel):
    prompt: str
    system_prompt: str = ""
    max_new_tokens: int = 2048
    temperature: float = 0.7


class ReferenceImageInput(BaseModel):
    name: str
    image_b64: str


class KeyframeRequest(BaseModel):
    prompt: str
    reference_images: list[ReferenceImageInput] = Field(default_factory=list)
    width: int = 1280
    height: int = 704
    guidance_scale: float = 2.5
    num_inference_steps: int = 28


class VideoClipRequest(BaseModel):
    prompt: str
    start_image_b64: str
    width: int = 1280
    height: int = 704
    num_frames: int = 81
    fps: int = 16
    guidance_scale: float = 5.0
    num_inference_steps: int = 30


def _decode_b64_image(b64_str: str) -> Image.Image:
    raw = base64.b64decode(b64_str)
    return Image.open(io.BytesIO(raw)).convert("RGB")


logger = logging.getLogger("dramzen.gpu")


def _submit_job(fn, *args, **kwargs) -> dict[str, str]:
    job_id = uuid.uuid4().hex
    JOBS[job_id] = {"job_id": job_id, "status": "queued", "result": None, "error": None}

    def runner():
        JOBS[job_id]["status"] = "running"
        try:
            res = fn(*args, **kwargs)
            JOBS[job_id]["status"] = "completed"
            JOBS[job_id]["result"] = res
        except Exception as exc:
            logger.exception("Job %s (%s) failed", job_id, getattr(fn, "__name__", "task"))
            JOBS[job_id]["status"] = "failed"
            JOBS[job_id]["error"] = str(exc)

    executor.submit(runner)
    return {"job_id": job_id, "status": "queued"}


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", **manager.health()}


@app.post("/llm/generate", status_code=status.HTTP_202_ACCEPTED)
def llm_generate(
    payload: LLMGenerateRequest, _: None = Depends(verify_auth)
) -> dict[str, str]:
    def task():
        text = manager.run_llm(
            prompt=payload.prompt,
            system_prompt=payload.system_prompt,
            max_new_tokens=payload.max_new_tokens,
            temperature=payload.temperature,
        )
        return {"text": text}

    return _submit_job(task)


@app.post("/image/keyframe", status_code=status.HTTP_202_ACCEPTED)
def image_keyframe(
    payload: KeyframeRequest, _: None = Depends(verify_auth)
) -> dict[str, str]:
    refs = [(r.name, _decode_b64_image(r.image_b64)) for r in payload.reference_images]

    def task():
        file_id = f"{uuid.uuid4().hex}.png"
        out_path = OUTPUT_DIR / file_id
        manager.run_image(
            prompt=payload.prompt,
            reference_images=refs,
            output_path=out_path,
            width=payload.width,
            height=payload.height,
            guidance_scale=payload.guidance_scale,
            num_inference_steps=payload.num_inference_steps,
        )
        FILES[file_id] = out_path
        return {"file_id": file_id, "filename": file_id}

    return _submit_job(task)


@app.post("/video/clip", status_code=status.HTTP_202_ACCEPTED)
def video_clip(
    payload: VideoClipRequest, _: None = Depends(verify_auth)
) -> dict[str, str]:
    start_img = _decode_b64_image(payload.start_image_b64)

    def task():
        file_id = f"{uuid.uuid4().hex}.mp4"
        out_path = OUTPUT_DIR / file_id
        manager.run_video(
            prompt=payload.prompt,
            start_image=start_img,
            output_path=out_path,
            width=payload.width,
            height=payload.height,
            num_frames=payload.num_frames,
            fps=payload.fps,
            guidance_scale=payload.guidance_scale,
            num_inference_steps=payload.num_inference_steps,
        )
        FILES[file_id] = out_path
        return {"file_id": file_id, "filename": file_id}

    return _submit_job(task)


@app.get("/jobs/{job_id}")
def get_job(job_id: str, _: None = Depends(verify_auth)) -> dict[str, Any]:
    job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/files/{file_id}")
def download_file(file_id: str, _: None = Depends(verify_auth)):
    safe_name = Path(file_id).name
    path = FILES.get(safe_name) or (OUTPUT_DIR / safe_name)
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    media_type = "video/mp4" if path.suffix.lower() == ".mp4" else "image/png"
    return FileResponse(path, media_type=media_type, filename=safe_name)


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=False)
