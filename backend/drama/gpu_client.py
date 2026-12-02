import base64
import hashlib
import io
import json
import re
import textwrap
import time
from abc import ABC, abstractmethod
from typing import Any

import requests
from django.conf import settings
from PIL import Image, ImageDraw, ImageFont

from .media_utils import create_placeholder_clip


class GPUClientError(RuntimeError):
    """Raised when communication or generation on the GPU server fails."""


class BaseGPUClient(ABC):
    @abstractmethod
    def generate_script(self, story_bible: dict[str, Any]) -> dict[str, Any]:
        """Return {'title', 'script', 'shots': [...], 'new_characters': [...]}."""

    @abstractmethod
    def generate_character_reference(
        self, name: str, look_description: str, premise: str = ""
    ) -> bytes:
        """Return PNG bytes for a character reference portrait."""

    @abstractmethod
    def generate_keyframe(
        self,
        prompt: str,
        reference_images: list[dict[str, Any]],
        width: int = 1280,
        height: int = 704,
    ) -> bytes:
        """Return PNG bytes for a shot keyframe."""

    @abstractmethod
    def generate_clip(
        self,
        prompt: str,
        start_image: bytes,
        duration_seconds: float = 5.0,
    ) -> bytes:
        """Return MP4 bytes for an animated shot clip."""

    @abstractmethod
    def update_memory(
        self,
        story_bible: dict[str, Any],
        episode_script: str,
        episode_number: int,
    ) -> dict[str, Any]:
        """Return {'summary', 'open_threads', 'new_characters'}."""


def _extract_json_block(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        brace_start = cleaned.find("{")
        brace_end = cleaned.rfind("}")
        if brace_start != -1 and brace_end > brace_start:
            cleaned = cleaned[brace_start : brace_end + 1]
    return json.loads(cleaned)


class GPUClient(BaseGPUClient):
    """HTTP client for the remote Vast.ai FastAPI GPU server."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        poll_interval: float = 2.0,
        timeout: float = 900.0,
        clip_width: int = 1280,
        clip_height: int = 704,
        clip_steps: int = 30,
        clip_frames: int = 0,
    ) -> None:
        self.clip_width = clip_width
        self.clip_height = clip_height
        self.clip_steps = clip_steps
        self.clip_frames = clip_frames
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.poll_interval = poll_interval
        self.timeout = timeout
        self.session = requests.Session()
        if api_key:
            self.session.headers.update({"Authorization": f"Bearer {api_key}"})

    def _submit_and_poll(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}{endpoint}"
        resp = self.session.post(url, json=payload, timeout=30)
        if not resp.ok:
            raise GPUClientError(
                f"GPU server error {resp.status_code} on {endpoint}: {resp.text}"
            )
        job_id = resp.json().get("job_id")
        if not job_id:
            raise GPUClientError(f"Missing job_id in response from {endpoint}")

        deadline = time.monotonic() + self.timeout
        job_url = f"{self.base_url}/jobs/{job_id}"
        transient_failures = 0
        while time.monotonic() < deadline:
            try:
                poll_resp = self.session.get(job_url, timeout=30)
            except (requests.ConnectionError, requests.Timeout) as exc:
                # A brief network blip must not discard a long-running GPU job.
                transient_failures += 1
                if transient_failures > 10:
                    raise GPUClientError(
                        f"Lost connection to GPU server while polling job {job_id}: {exc}"
                    ) from exc
                time.sleep(min(5.0 * transient_failures, 30.0))
                continue
            transient_failures = 0
            if not poll_resp.ok:
                raise GPUClientError(
                    f"Failed polling job {job_id}: {poll_resp.status_code} {poll_resp.text}"
                )
            data = poll_resp.json()
            status = data.get("status")
            if status == "completed":
                return data.get("result") or {}
            if status == "failed":
                raise GPUClientError(data.get("error") or f"GPU job {job_id} failed")
            time.sleep(self.poll_interval)

        raise GPUClientError(f"Timed out waiting for GPU job {job_id} after {self.timeout}s")

    def _download_file(self, file_id: str) -> bytes:
        resp = self.session.get(f"{self.base_url}/files/{file_id}", timeout=120)
        if not resp.ok:
            raise GPUClientError(
                f"Failed downloading file {file_id}: {resp.status_code} {resp.text}"
            )
        return resp.content

    def _llm_json(self, system_prompt: str, user_prompt: str, max_tokens: int = 2048) -> dict[str, Any]:
        result = self._submit_and_poll(
            "/llm/generate",
            {
                "system_prompt": system_prompt,
                "prompt": user_prompt,
                "max_new_tokens": max_tokens,
                "temperature": 0.7,
            },
        )
        raw_text = result.get("text", "")
        try:
            return _extract_json_block(raw_text)
        except Exception as exc:
            raise GPUClientError(f"LLM did not return valid JSON: {exc}\nRaw: {raw_text[:400]}") from exc

    def generate_script(self, story_bible: dict[str, Any]) -> dict[str, Any]:
        system_prompt = (
            "You are a showrunner and cinematographer for Dramzen, a serialized AI micro-drama studio. "
            "Write concise, high-tension vertical/cinematic micro-drama episodes and output STRICT JSON only."
        )
        user_prompt = (
            f"Story Bible:\n{json.dumps(story_bible, indent=2)}\n\n"
            "Write the next episode. Return a JSON object with keys:\n"
            '- "title": string (episode title)\n'
            '- "script": string (formatted screenplay with scene headings and dialogue)\n'
            '- "shots": list of 8 to 15 shot objects, each with:\n'
            '    - "order": integer starting at 1\n'
            '    - "scene_id": string (e.g. "S1", "S2", consecutive shots in same scene share scene_id)\n'
            '    - "prompt": string (detailed visual shot prompt for image/video generation)\n'
            '    - "characters": list of character name strings present in the shot\n'
            '- "new_characters": optional list of {"name": string, "look_description": string} for any new characters introduced.\n'
        )
        data = self._llm_json(system_prompt, user_prompt, max_tokens=2500)
        shots = data.get("shots") or []
        if len(shots) < 8 or len(shots) > 15:
            shots = shots[:15]
        return {
            "title": data.get("title") or f"Episode {story_bible.get('episode_number', 1)}",
            "script": data.get("script") or "",
            "shots": shots,
            "new_characters": data.get("new_characters") or [],
        }

    def generate_character_reference(
        self, name: str, look_description: str, premise: str = ""
    ) -> bytes:
        prompt = (
            f"Cinematic character reference portrait of {name}, {look_description}. "
            f"Neutral studio backdrop, sharp facial details, consistent lighting. {premise}"
        ).strip()
        result = self._submit_and_poll(
            "/image/keyframe",
            {
                "prompt": prompt,
                "reference_images": [],
                "width": 768,
                "height": 768,
            },
        )
        return self._download_file(result["file_id"])

    def generate_keyframe(
        self,
        prompt: str,
        reference_images: list[dict[str, Any]],
        width: int = 1280,
        height: int = 704,
    ) -> bytes:
        encoded_refs = [
            {
                "name": ref["name"],
                "image_b64": base64.b64encode(ref["image_bytes"]).decode("ascii"),
            }
            for ref in reference_images
            if ref.get("image_bytes")
        ]
        result = self._submit_and_poll(
            "/image/keyframe",
            {
                "prompt": prompt,
                "reference_images": encoded_refs,
                "width": width,
                "height": height,
            },
        )
        return self._download_file(result["file_id"])

    def generate_clip(
        self,
        prompt: str,
        start_image: bytes,
        duration_seconds: float = 5.0,
    ) -> bytes:
        num_frames = self.clip_frames or (81 if duration_seconds >= 4.5 else 49)
        result = self._submit_and_poll(
            "/video/clip",
            {
                "prompt": prompt,
                "start_image_b64": base64.b64encode(start_image).decode("ascii"),
                "num_frames": num_frames,
                "fps": 16,
                "width": self.clip_width,
                "height": self.clip_height,
                "num_inference_steps": self.clip_steps,
            },
        )
        return self._download_file(result["file_id"])

    def update_memory(
        self,
        story_bible: dict[str, Any],
        episode_script: str,
        episode_number: int,
    ) -> dict[str, Any]:
        system_prompt = (
            "You are the continuity editor for Dramzen. Update the series story bible after an episode "
            "and output STRICT JSON only."
        )
        user_prompt = (
            f"Previous Story Bible:\n{json.dumps(story_bible, indent=2)}\n\n"
            f"Episode {episode_number} Script:\n{episode_script}\n\n"
            "Return JSON with:\n"
            '- "summary": updated concise running summary incorporating Episode events\n'
            '- "open_threads": list of active unresolved plot thread strings\n'
            '- "new_characters": list of {"name": string, "look_description": string} for characters '
            "who appeared in this episode and are not yet in the existing characters list.\n"
        )
        data = self._llm_json(system_prompt, user_prompt, max_tokens=1500)
        return {
            "summary": data.get("summary") or story_bible.get("summary", ""),
            "open_threads": data.get("open_threads") or [],
            "new_characters": data.get("new_characters") or [],
        }


class MockGPUClient(BaseGPUClient):
    """Deterministic, GPU-free mock implementation using Pillow + ffmpeg."""

    SCENE_PALETTES = [
        ((15, 23, 42), (30, 64, 175), (56, 189, 248)),
        ((30, 27, 75), (109, 40, 217), (244, 114, 182)),
        ((20, 35, 30), (15, 118, 110), (52, 211, 153)),
        ((45, 20, 20), (153, 27, 27), (251, 146, 60)),
    ]

    def __init__(self, clip_duration: float = 2.0, wait_seconds: float = 0.05) -> None:
        self.clip_duration = clip_duration
        self.wait_seconds = wait_seconds

    def _pause(self) -> None:
        if self.wait_seconds > 0:
            time.sleep(self.wait_seconds)

    def _palette_for(self, key: str) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
        digest = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16)
        return self.SCENE_PALETTES[digest % len(self.SCENE_PALETTES)]

    def _render_png(
        self,
        width: int,
        height: int,
        badge: str,
        headline: str,
        body: str,
        footer: str,
        palette_key: str,
    ) -> bytes:
        bg_top, bg_bot, accent = self._palette_for(palette_key)
        img = Image.new("RGB", (width, height), bg_top)
        draw = ImageDraw.Draw(img)

        # Vertical gradient background
        for y in range(height):
            t = y / max(1, height - 1)
            r = int(bg_top[0] * (1 - t) + bg_bot[0] * t)
            g = int(bg_top[1] * (1 - t) + bg_bot[1] * t)
            b = int(bg_top[2] * (1 - t) + bg_bot[2] * t)
            draw.line([(0, y), (width, y)], fill=(r, g, b))

        # Cinematic framing border
        draw.rectangle([20, 20, width - 20, height - 20], outline=accent, width=3)

        font_lg = ImageFont.load_default(size=max(20, width // 36))
        font_md = ImageFont.load_default(size=max(16, width // 52))
        font_sm = ImageFont.load_default(size=max(13, width // 68))

        # Badge pill
        draw.rounded_rectangle([42, 42, 340, 88], radius=10, fill=accent)
        draw.text((58, 54), badge[:26], fill=(10, 15, 30), font=font_md)

        # Headline
        draw.text((44, 114), headline[:64], fill=(248, 250, 252), font=font_lg)

        # Wrapped body prompt
        wrapped = textwrap.wrap(body, width=max(32, width // 18))[:7]
        y_cursor = 175
        for line in wrapped:
            draw.text((44, y_cursor), line, fill=(226, 232, 240), font=font_md)
            y_cursor += max(24, width // 38)

        # Footer metadata
        draw.text((44, height - 64), footer[:90], fill=accent, font=font_sm)

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def generate_script(self, story_bible: dict[str, Any]) -> dict[str, Any]:
        self._pause()
        ep_num = int(story_bible.get("episode_number", 1))
        title_base = story_bible.get("series_title", "Untitled Series")
        premise = story_bible.get("premise", "A tense thriller unfolds.")
        chars = [c["name"] for c in story_bible.get("characters", []) if c.get("name")]
        lead = chars[0] if len(chars) >= 1 else "Elena"
        foil = chars[1] if len(chars) >= 2 else "Marcus"

        # Introduce a new character on Episode 1 or Episode 2 if not already present
        recurring_new = "Detective Vale" if ep_num == 1 else "Dr. Evelyn Cross"
        new_characters = []
        if recurring_new not in chars:
            new_characters.append(
                {
                    "name": recurring_new,
                    "look_description": (
                        "Sharp-eyed investigator in a tailored charcoal trench coat, silver watch, "
                        "rain-slicked hair, moody neon rim lighting"
                    ),
                }
            )
            guest = recurring_new
        else:
            guest = chars[-1]

        ep_titles = {
            1: "The Encrypted Key",
            2: "Signal in the Static",
            3: "Point of No Return",
        }
        ep_title = ep_titles.get(ep_num, f"Chapter {ep_num}: Escalation")

        shots = [
            {
                "order": 1,
                "scene_id": f"E{ep_num}_S1",
                "prompt": f"Wide establishing shot at dusk: neon-lit skyline reflecting on wet asphalt as {lead} arrives outside the archive.",
                "characters": [lead],
            },
            {
                "order": 2,
                "scene_id": f"E{ep_num}_S1",
                "prompt": f"Medium close-up of {lead} checking an encrypted glass tablet, jaw clenched in the rain.",
                "characters": [lead],
            },
            {
                "order": 3,
                "scene_id": f"E{ep_num}_S1",
                "prompt": f"Over-the-shoulder shot as {foil} steps out from the shadows holding a folded dossier.",
                "characters": [lead, foil],
            },
            {
                "order": 4,
                "scene_id": f"E{ep_num}_S2",
                "prompt": f"Interior high-tech command loft: {lead} and {foil} argue across a holographic map glowing amber.",
                "characters": [lead, foil],
            },
            {
                "order": 5,
                "scene_id": f"E{ep_num}_S2",
                "prompt": f"Tight reaction shot on {foil}, eyes narrowing as alarms pulse softly across the glass wall.",
                "characters": [foil],
            },
            {
                "order": 6,
                "scene_id": f"E{ep_num}_S2",
                "prompt": f"Dramatic entrance into the loft: {guest} places a metallic drive onto the console table.",
                "characters": [lead, guest],
            },
            {
                "order": 7,
                "scene_id": f"E{ep_num}_S3",
                "prompt": f"Low-angle hallway tracking shot: {lead} and {guest} hurry down a flickering corridor.",
                "characters": [lead, guest],
            },
            {
                "order": 8,
                "scene_id": f"E{ep_num}_S3",
                "prompt": f"Close-up of the vault lock disengaging with a burst of cool cyan steam.",
                "characters": [],
            },
            {
                "order": 9,
                "scene_id": f"E{ep_num}_S4",
                "prompt": f"Confrontation on the rooftop helipad: wind whips {foil}'s coat as spotlights sweep overhead.",
                "characters": [lead, foil, guest],
            },
            {
                "order": 10,
                "scene_id": f"E{ep_num}_S4",
                "prompt": f"Final cliffhanger close-up on {lead} watching a red signal beacon ignite across the city.",
                "characters": [lead],
            },
        ]

        script = (
            f"# {title_base} — Episode {ep_num}: {ep_title}\n\n"
            f"Premise Context: {premise}\n\n"
            f"SCENE E{ep_num}_S1 — EXT. ARCHIVE ALLEY - NIGHT\n"
            f"{lead.upper()} arrives beneath humming neon signs. {foil.upper()} intercepts with a sealed dossier.\n"
            f'{foil.upper()}: "You were told not to decrypt that drive."\n'
            f'{lead.upper()}: "Someone already knew we were coming."\n\n'
            f"SCENE E{ep_num}_S2 — INT. COMMAND LOFT - CONTINUOUS\n"
            f"Alarms flicker. {guest.upper()} enters with critical evidence that shifts the balance.\n"
            f'{guest.upper()}: "If the vault opens before midnight, none of us walk away clean."\n\n'
            f"SCENE E{ep_num}_S3 — INT. SUBLEVEL CORRIDOR - NIGHT\n"
            f"{lead.upper()} and {guest.upper()} breach the vault lock as the clock ticks down.\n\n"
            f"SCENE E{ep_num}_S4 — EXT. ROOFTOP HELIPAD - NIGHT\n"
            f"A tense three-way standoff ends with a crimson beacon igniting across the skyline.\n"
        )

        return {
            "title": ep_title,
            "script": script,
            "shots": shots,
            "new_characters": new_characters,
        }

    def generate_character_reference(
        self, name: str, look_description: str, premise: str = ""
    ) -> bytes:
        self._pause()
        return self._render_png(
            width=640,
            height=640,
            badge="CHARACTER REF",
            headline=name,
            body=look_description or "Lead character portrait",
            footer="Dramzen Mock Studio • Character Bible",
            palette_key=f"char:{name}",
        )

    def generate_keyframe(
        self,
        prompt: str,
        reference_images: list[dict[str, Any]],
        width: int = 1280,
        height: int = 704,
    ) -> bytes:
        self._pause()
        ref_names = ", ".join(r["name"] for r in reference_images) or "Environment Shot"
        return self._render_png(
            width=width,
            height=height,
            badge=f"CAST: {ref_names[:18]}",
            headline="KEYFRAME PREVIEW",
            body=prompt,
            footer=f"Refs attached: {len(reference_images)} ({ref_names})",
            palette_key=prompt[:24],
        )

    def generate_clip(
        self,
        prompt: str,
        start_image: bytes,
        duration_seconds: float = 5.0,
    ) -> bytes:
        self._pause()
        return create_placeholder_clip(
            start_image_bytes=start_image,
            duration=self.clip_duration,
        )

    def update_memory(
        self,
        story_bible: dict[str, Any],
        episode_script: str,
        episode_number: int,
    ) -> dict[str, Any]:
        self._pause()
        prev_summary = (story_bible.get("summary") or "").strip()
        chars = [c["name"] for c in story_bible.get("characters", []) if c.get("name")]
        lead = chars[0] if chars else "Elena"

        addition = (
            f"Episode {episode_number}: {lead} uncovered a deeper layer of the conspiracy inside the vault, "
            f"triggering a rooftop standoff and a citywide beacon."
        )
        summary = f"{prev_summary}\n{addition}".strip() if prev_summary else addition

        open_threads = [
            f"Who triggered the crimson beacon at the end of Episode {episode_number}?",
            "What truth is hidden on the decrypted vault drive?",
            "Can the uneasy alliance survive the next 24 hours?",
        ]

        # Introduce an extra character if Episode 2/3 hasn't added one yet
        candidate_name = f"Agent Kai (Ep{episode_number})"
        new_characters = []
        if episode_number >= 2 and candidate_name not in chars:
            new_characters.append(
                {
                    "name": candidate_name,
                    "look_description": (
                        "Tactical cyber-operative wearing a matte obsidian jacket and amber visor glasses"
                    ),
                }
            )

        return {
            "summary": summary,
            "open_threads": open_threads,
            "new_characters": new_characters,
        }


def get_gpu_client() -> BaseGPUClient:
    """Return GPUClient when GPU_SERVER_URL is configured, else MockGPUClient."""
    url = getattr(settings, "GPU_SERVER_URL", "").strip()
    if url:
        return GPUClient(
            base_url=url,
            api_key=getattr(settings, "GPU_API_KEY", ""),
            poll_interval=getattr(settings, "GPU_POLL_INTERVAL", 2.0),
            timeout=getattr(settings, "GPU_JOB_TIMEOUT", 900.0),
            clip_width=getattr(settings, "GPU_CLIP_WIDTH", 1280),
            clip_height=getattr(settings, "GPU_CLIP_HEIGHT", 704),
            clip_steps=getattr(settings, "GPU_CLIP_STEPS", 30),
            clip_frames=getattr(settings, "GPU_CLIP_FRAMES", 0),
        )
    return MockGPUClient(
        clip_duration=getattr(settings, "MOCK_CLIP_DURATION", 2.0),
        wait_seconds=getattr(settings, "MOCK_WAIT_SECONDS", 0.05),
    )
