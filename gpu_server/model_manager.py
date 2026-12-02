import gc
import logging
import os
import threading
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

logger = logging.getLogger(__name__)


def _cuda_memory_info() -> dict[str, Any]:
    try:
        import torch

        if not torch.cuda.is_available():
            return {"cuda_available": False, "free_vram_mb": 0, "total_vram_mb": 0}
        free_bytes, total_bytes = torch.cuda.mem_get_info()
        return {
            "cuda_available": True,
            "free_vram_mb": round(free_bytes / (1024 * 1024), 1),
            "total_vram_mb": round(total_bytes / (1024 * 1024), 1),
        }
    except Exception:
        return {"cuda_available": False, "free_vram_mb": 0, "total_vram_mb": 0}


def build_reference_canvas(
    images: list[tuple[str, Image.Image]], target_size: tuple[int, int] = (1024, 512)
) -> Image.Image:
    """Stitch multiple character reference images into a single PIL canvas for FluxKontextPipeline."""
    if len(images) == 1:
        return images[0][1].convert("RGB")

    canvas_w, canvas_h = target_size
    canvas = Image.new("RGB", (canvas_w, canvas_h), (18, 22, 32))
    draw = ImageDraw.Draw(canvas)
    cols = len(images)
    cell_w = canvas_w // cols

    for idx, (name, img) in enumerate(images):
        rgb = img.convert("RGB")
        rgb.thumbnail((cell_w - 16, canvas_h - 44), Image.Resampling.LANCZOS)
        x0 = idx * cell_w + (cell_w - rgb.width) // 2
        y0 = (canvas_h - 32 - rgb.height) // 2
        canvas.paste(rgb, (x0, max(8, y0)))
        draw.text((idx * cell_w + 12, canvas_h - 26), name[:24], fill=(235, 240, 250))

    return canvas


class SingleModelManager:
    """
    Loads ONE heavy model at a time behind a lock and explicitly frees VRAM
    before switching to another model (designed for a single 24 GB GPU).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.loaded_kind: str | None = None
        self.loaded_obj: Any = None

        self.llm_model_id = os.environ.get("LLM_MODEL_ID", "Qwen/Qwen3-32B")
        self.image_model_id = os.environ.get(
            "IMAGE_MODEL_ID", "black-forest-labs/FLUX.1-Kontext-dev"
        )
        self.video_model_id = os.environ.get(
            "VIDEO_MODEL_ID", "Wan-AI/Wan2.2-I2V-A14B-Diffusers"
        )
        self.flux_quantize_int8 = os.environ.get(
            "FLUX_QUANTIZE_INT8", "true"
        ).lower() in ("1", "true", "yes")
        self.wan_cpu_offload = os.environ.get(
            "WAN_CPU_OFFLOAD", "true"
        ).lower() in ("1", "true", "yes")

    def health(self) -> dict[str, Any]:
        info = _cuda_memory_info()
        info["loaded_model"] = self.loaded_kind
        info["configured_models"] = {
            "llm": self.llm_model_id,
            "image": self.image_model_id,
            "video": self.video_model_id,
        }
        return info

    def _unload_current(self) -> None:
        if self.loaded_obj is None:
            self.loaded_kind = None
            return

        logger.info("Unloading model '%s' to free VRAM...", self.loaded_kind)
        try:
            if isinstance(self.loaded_obj, tuple):
                for item in self.loaded_obj:
                    if hasattr(item, "to"):
                        try:
                            item.to("cpu")
                        except Exception:
                            pass
            elif hasattr(self.loaded_obj, "to"):
                try:
                    self.loaded_obj.to("cpu")
                except Exception:
                    pass
        finally:
            self.loaded_obj = None
            self.loaded_kind = None
            gc.collect()
            try:
                import torch

                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    torch.cuda.ipc_collect()
            except Exception:
                pass

    def _load_llm(self):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        logger.info("Loading LLM: %s", self.llm_model_id)
        tokenizer = AutoTokenizer.from_pretrained(self.llm_model_id)
        model = AutoModelForCausalLM.from_pretrained(
            self.llm_model_id,
            torch_dtype=torch.bfloat16 if torch.cuda.is_available() else "auto",
            device_map="auto",
        )
        return (tokenizer, model)

    def _load_image(self):
        import torch
        from diffusers import FluxKontextPipeline, FluxTransformer2DModel

        logger.info("Loading Image model: %s", self.image_model_id)
        dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32

        if self.flux_quantize_int8 and torch.cuda.is_available():
            try:
                from torchao.quantization import int8_weight_only, quantize_

                transformer = FluxTransformer2DModel.from_pretrained(
                    self.image_model_id,
                    subfolder="transformer",
                    torch_dtype=dtype,
                )
                quantize_(transformer, int8_weight_only())
                pipe = FluxKontextPipeline.from_pretrained(
                    self.image_model_id,
                    transformer=transformer,
                    torch_dtype=dtype,
                )
                pipe.enable_model_cpu_offload()
                return pipe
            except Exception as exc:
                logger.warning(
                    "Falling back to standard FluxKontextPipeline load (%s)", exc
                )

        pipe = FluxKontextPipeline.from_pretrained(
            self.image_model_id,
            torch_dtype=dtype,
        )
        if torch.cuda.is_available():
            pipe.enable_model_cpu_offload()
        return pipe

    def _load_video(self):
        import torch
        from diffusers import AutoencoderKLWan, WanImageToVideoPipeline

        logger.info("Loading Video model: %s", self.video_model_id)
        dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
        vae = AutoencoderKLWan.from_pretrained(
            self.video_model_id,
            subfolder="vae",
            torch_dtype=torch.float32,
        )
        pipe = WanImageToVideoPipeline.from_pretrained(
            self.video_model_id,
            vae=vae,
            torch_dtype=dtype,
        )
        if hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_tiling"):
            pipe.vae.enable_tiling()

        if torch.cuda.is_available():
            if self.wan_cpu_offload:
                pipe.enable_model_cpu_offload()
            else:
                pipe.to("cuda")
        return pipe

    def _ensure_model(self, kind: str) -> Any:
        if self.loaded_kind == kind and self.loaded_obj is not None:
            return self.loaded_obj

        self._unload_current()
        if kind == "llm":
            self.loaded_obj = self._load_llm()
        elif kind == "image":
            self.loaded_obj = self._load_image()
        elif kind == "video":
            self.loaded_obj = self._load_video()
        else:
            raise ValueError(f"Unknown model kind: {kind}")

        self.loaded_kind = kind
        return self.loaded_obj

    def run_llm(
        self,
        prompt: str,
        system_prompt: str = "",
        max_new_tokens: int = 2048,
        temperature: float = 0.7,
    ) -> str:
        with self._lock:
            tokenizer, model = self._ensure_model("llm")
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            text = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            inputs = tokenizer([text], return_tensors="pt").to(model.device)
            outputs = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                temperature=temperature,
                do_sample=temperature > 0,
            )
            gen_ids = outputs[0][len(inputs.input_ids[0]) :].tolist()
            return tokenizer.decode(gen_ids, skip_special_tokens=True).strip()

    def run_image(
        self,
        prompt: str,
        reference_images: list[tuple[str, Image.Image]],
        output_path: Path,
        width: int = 1280,
        height: int = 704,
        guidance_scale: float = 2.5,
        num_inference_steps: int = 28,
    ) -> Path:
        with self._lock:
            pipe = self._ensure_model("image")
            kwargs: dict[str, Any] = {
                "prompt": prompt,
                "width": width,
                "height": height,
                "guidance_scale": guidance_scale,
                "num_inference_steps": num_inference_steps,
            }
            if reference_images:
                names = ", ".join(n for n, _ in reference_images)
                kwargs["image"] = build_reference_canvas(reference_images)
                kwargs["prompt"] = (
                    f"Keep the exact facial identity and outfit of [{names}] from the reference image. "
                    f"{prompt}"
                )

            result = pipe(**kwargs).images[0]
            output_path.parent.mkdir(parents=True, exist_ok=True)
            result.save(output_path, format="PNG")
            return output_path

    def run_video(
        self,
        prompt: str,
        start_image: Image.Image,
        output_path: Path,
        width: int = 1280,
        height: int = 704,
        num_frames: int = 81,
        fps: int = 16,
        guidance_scale: float = 5.0,
        num_inference_steps: int = 30,
    ) -> Path:
        from diffusers.utils import export_to_video

        with self._lock:
            pipe = self._ensure_model("video")
            rgb_image = start_image.convert("RGB").resize(
                (width, height), Image.Resampling.LANCZOS
            )
            negative_prompt = (
                "low quality, blurry, distorted anatomy, deformed face, static frame, "
                "watermark, text overlay, jpeg artifacts"
            )
            kwargs: dict[str, Any] = {
                "image": rgb_image,
                "prompt": prompt,
                "negative_prompt": negative_prompt,
                "height": height,
                "width": width,
                "num_frames": num_frames,
                "num_inference_steps": num_inference_steps,
                "guidance_scale": guidance_scale,
            }
            # Wan2.2 A14B is a two-expert MoE (high-noise + low-noise transformer):
            # it takes a second guidance scale and is tuned for ~3.5 (5.0 oversaturates).
            if getattr(pipe, "transformer_2", None) is not None:
                kwargs["guidance_scale"] = min(guidance_scale, 3.5)
                kwargs["guidance_scale_2"] = kwargs["guidance_scale"]
            frames = pipe(**kwargs).frames[0]

            output_path.parent.mkdir(parents=True, exist_ok=True)
            export_to_video(frames, str(output_path), fps=fps)
            return output_path
