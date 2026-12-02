import subprocess
import tempfile
from pathlib import Path


class MediaProcessingError(RuntimeError):
    """Raised when an ffmpeg media operation fails."""


def _run_ffmpeg(args: list[str], capture_stdout: bool = False) -> bytes:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", *args]
    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE if capture_stdout else subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise MediaProcessingError(f"ffmpeg failed ({proc.returncode}): {err}")
    return proc.stdout if capture_stdout else b""


def extract_last_frame(video_path: str | Path) -> bytes:
    """Extract the last frame of a video clip as PNG bytes using ffmpeg."""
    video_path = str(video_path)
    try:
        data = _run_ffmpeg(
            [
                "-y",
                "-sseof",
                "-0.12",
                "-i",
                video_path,
                "-frames:v",
                "1",
                "-update",
                "1",
                "-f",
                "image2pipe",
                "-vcodec",
                "png",
                "pipe:1",
            ],
            capture_stdout=True,
        )
        if data:
            return data
    except MediaProcessingError:
        pass

    # Fallback for ultra-short clips: grab first available frame
    data = _run_ffmpeg(
        [
            "-y",
            "-i",
            video_path,
            "-frames:v",
            "1",
            "-update",
            "1",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "pipe:1",
        ],
        capture_stdout=True,
    )
    if not data:
        raise MediaProcessingError(f"Could not extract frame from {video_path}")
    return data


def stitch_clips(clip_paths: list[str | Path], output_path: str | Path) -> Path:
    """Concatenate ordered MP4 shot clips into one MP4 file using ffmpeg."""
    if not clip_paths:
        raise MediaProcessingError("No clips provided for stitching.")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        list_file = Path(tmpdir) / "concat.txt"
        lines = []
        for p in clip_paths:
            escaped = str(Path(p).resolve()).replace("'", "'\\''")
            lines.append(f"file '{escaped}'")
        list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

        _run_ffmpeg(
            [
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_file),
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(out),
            ]
        )
    return out


def create_placeholder_clip(
    start_image_bytes: bytes,
    duration: float = 2.0,
    width: int = 1280,
    height: int = 704,
) -> bytes:
    """Generate a real H.264 MP4 placeholder clip from a PNG start image via ffmpeg."""
    dur = max(0.5, float(duration))
    with tempfile.TemporaryDirectory() as tmpdir:
        img_path = Path(tmpdir) / "start.png"
        out_path = Path(tmpdir) / "clip.mp4"
        img_path.write_bytes(start_image_bytes)

        # Animated progress bar using built-in drawbox filter (no external font deps)
        vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
            f"drawbox=x=0:y=ih-10:w='iw*min(1,t/{dur:.3f})':h=10:color=0x38bdf8@0.95:t=fill"
        )
        _run_ffmpeg(
            [
                "-y",
                "-loop",
                "1",
                "-i",
                str(img_path),
                "-t",
                f"{dur:.2f}",
                "-vf",
                vf,
                "-r",
                "16",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(out_path),
            ]
        )
        return out_path.read_bytes()
