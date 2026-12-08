import re
import subprocess
from pathlib import Path

from flask import current_app

URL_RE = re.compile(r"https?://\S+")

FORMATS = {"audio": "bestaudio[ext=m4a]/bestaudio", "video": "best[ext=mp4]/best"}


def is_supported_url(text: str) -> bool:
    return bool(URL_RE.search(text or ""))


def download(url: str, mode: str = "video") -> Path | None:
    if mode not in FORMATS:
        raise ValueError(f"Mode inconnu: {mode}")
    out_dir = Path(current_app.config["DOWNLOAD_DIR"])
    out_dir.mkdir(parents=True, exist_ok=True)
    output_template = str(out_dir / "%(id)s.%(ext)s")

    cmd = [
        "yt-dlp",
        "-f",
        FORMATS[mode],
        "--max-filesize",
        f"{current_app.config['MAX_FILE_MB']}M",
        "--no-playlist",
        "-o",
        output_template,
        url,
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=300)
    except (subprocess.SubprocessError, OSError):
        current_app.logger.exception("yt-dlp failed for %s", url)
        return None

    candidates = sorted(out_dir.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None
