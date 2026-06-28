"""
本地音视频转写适配层。

默认不接外部 API、不强制安装转写依赖。若未配置本地命令，返回
not_configured，调用方仍可保存原文件并给用户可读降级提示。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


TranscriptionStatus = Literal["completed", "failed", "not_configured"]

SUPPORTED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
SUPPORTED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi"}
SUPPORTED_MEDIA_EXTENSIONS = SUPPORTED_AUDIO_EXTENSIONS | SUPPORTED_VIDEO_EXTENSIONS
MAX_MEDIA_FILE_SIZE_BYTES = 100 * 1024 * 1024


@dataclass(slots=True)
class TranscriptionResult:
    status: TranscriptionStatus
    text: str = ""
    error: str = ""

    @property
    def message(self) -> str:
        if self.status == "completed":
            return "转写完成，文字已整理进资料库。"
        if self.status == "not_configured":
            return self.error or "已保存原文件，当前电脑还没有配置本地转写工具。"
        return self.error or "转写失败，可重新上传或先上传字幕/文字稿。"


def media_source_type(filename: str) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext in SUPPORTED_AUDIO_EXTENSIONS:
        return "audio"
    if ext in SUPPORTED_VIDEO_EXTENSIONS:
        return "video"
    return "media"


def validate_media_extension(filename: str) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext not in SUPPORTED_MEDIA_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_MEDIA_EXTENSIONS))
        raise ValueError(f"不支持的音视频文件类型：{ext or '无扩展名'}。支持：{supported}")
    return ext


def _sidecar_transcript(path: Path) -> str:
    candidates = [
        path.with_suffix(path.suffix + ".txt"),
        path.with_suffix(".txt"),
    ]
    for candidate in candidates:
        if not candidate.exists() or not candidate.is_file():
            continue
        text = candidate.read_text(encoding="utf-8").strip()
        if text:
            return text
    return ""


def _configured_command() -> str:
    return (os.getenv("GUGA_LOCAL_TRANSCRIBE_CMD") or "").strip()


def _auto_detected_hint() -> str:
    for name in ("whisper", "whisper-cli", "whisper-cpp", "faster-whisper"):
        if shutil.which(name):
            return (
                f"检测到本地命令 {name}，但未配置 GUGA_LOCAL_TRANSCRIBE_CMD。"
                "请配置转写命令模板后再自动转写。"
            )
    return "已保存原文件，当前电脑还没有配置本地转写工具。"


def transcribe_media_file(path: str | Path) -> TranscriptionResult:
    """
    尝试用本地工具转写音视频。

    支持一个安全的命令模板环境变量：
      GUGA_LOCAL_TRANSCRIBE_CMD="whisper-cli -f {input} -otxt -of {output_stem}"

    模板可使用 {input}、{output}、{output_stem}。命令在临时目录执行，
    期望 stdout 或 output 文件产生转写文本。
    """
    media_path = Path(path).resolve()
    if not media_path.exists():
        return TranscriptionResult(status="failed", error="媒体文件不存在，无法转写。")

    try:
        sidecar_text = _sidecar_transcript(media_path)
    except OSError as exc:
        return TranscriptionResult(status="failed", error=f"读取旁路转写稿失败：{str(exc)[:160]}")
    if sidecar_text:
        return TranscriptionResult(status="completed", text=sidecar_text)

    command_template = _configured_command()
    if not command_template:
        return TranscriptionResult(status="not_configured", error=_auto_detected_hint())

    with tempfile.TemporaryDirectory(prefix="guga_transcribe_") as temp_dir_name:
        temp_dir = Path(temp_dir_name)
        output_path = temp_dir / "transcript.txt"
        output_stem = temp_dir / "transcript"
        command = command_template.format(
            input=str(media_path),
            output=str(output_path),
            output_stem=str(output_stem),
        )
        try:
            completed = subprocess.run(
                command,
                shell=True,
                cwd=str(temp_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=600,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return TranscriptionResult(status="failed", error="本地转写超时。")
        except OSError as exc:
            return TranscriptionResult(status="failed", error=f"本地转写命令执行失败：{str(exc)[:160]}")

        text = ""
        if output_path.exists():
            text = output_path.read_text(encoding="utf-8", errors="replace").strip()
        if not text:
            text = (completed.stdout or "").strip()
        if completed.returncode == 0 and text:
            return TranscriptionResult(status="completed", text=text)

        error = (completed.stderr or completed.stdout or "本地转写工具未返回文字。").strip()
        return TranscriptionResult(status="failed", error=error[:300])
