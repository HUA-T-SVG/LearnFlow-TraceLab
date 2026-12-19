"""DeepSeek ASR。只发送本地重编码的单声道 PCM，时间轴取自实际采样点。"""
import io
import os
import re
import struct
import tempfile
import uuid
import wave
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import BinaryIO

from .ai.config import AIConfig
from .vision import RecognitionError, _post

RATE = 16000
_PLAYBACK_LOCKS = (Lock(), Lock())
BYTES_MS = RATE * 2 // 1000
MAX_MS = 120 * 60 * 1000
FORMATS = {".wav": "wav", ".webm": "matroska", ".ogg": "ogg", ".mp3": "mp3",
           ".m4a": "mov", ".mp4": "mov", ".aac": "aac", ".3gp": "mov", ".amr": "amr"}


@dataclass(frozen=True)
class Settings:
    enabled: bool
    minutes: int
    reason: str


def settings(cfg: AIConfig | None = None) -> Settings:
    value = os.getenv("TRACELAB_ASR_MINUTES", "120").strip()
    if not re.fullmatch(r"[1-9][0-9]{0,3}", value) or int(value) > 1440:
        return Settings(False, 0, "请检查后端录音时长上限")
    if os.getenv("TRACELAB_ASR_ENABLED") != "1":
        return Settings(False, int(value), "录音转写未开启，可直接播放原音")
    cfg = cfg or AIConfig.from_env()
    if not cfg.available or cfg.provider != "deepseek" or cfg.base_url != "https://api.deepseek.com/v1":
        return Settings(False, int(value), "请在后端配置 DeepSeek 官方接口与密钥")
    return Settings(True, int(value), "")


def current_key() -> str:
    cfg = AIConfig.from_env()
    key = cfg.get_api_key()
    if not settings(cfg).enabled or not key:
        raise RecognitionError("转写配置已更改，请重新确认")
    return key


def _aac_timeline(stream, fmt: str) -> tuple[int, int] | None:
    """仅信任从零开始的 MP4 系音轨时间表。裸 AAC 的时长通常是估算值。"""
    codec = stream.codec_context
    if (fmt != "mov" or codec.name != "aac" or stream.start_time != 0
            or not stream.duration or not stream.time_base or not codec.sample_rate):
        return None
    duration_ms = round(stream.duration * stream.time_base * 1000)
    frame_ms = min(128, (1000 * (codec.frame_size or 1024) + codec.sample_rate - 1) // codec.sample_rate)
    return duration_ms, frame_ms


def decode(path: Path, pcm: BinaryIO) -> int:
    """先完整验证，限制解码体积。限定容器并禁用外部协议，禁止跟随播放列表。"""
    import av
    fmt = FORMATS.get(path.suffix.lower())
    if not fmt:
        raise RecognitionError("无法读取该音频格式")
    offset = pcm.tell()
    try:
        with path.open("rb") as source, av.open(source, format=fmt, options={
            "protocol_whitelist": "none", "enable_drefs": "0", "use_absolute_path": "0",
        }) as container:
            if len(container.streams.audio) != 1:
                raise RecognitionError("请上传只有一条音轨的录音")
            timeline = _aac_timeline(container.streams.audio[0], fmt)
            resampler = av.AudioResampler(format="s16", layout="mono", rate=RATE)

            def append(frame):
                for block in resampler.resample(frame):
                    if pcm.tell() - offset + block.samples * 2 > MAX_MS * BYTES_MS:
                        raise RecognitionError("单条录音超过 120 分钟，请拆分后上传")
                    pcm.write(bytes(block.planes[0])[:block.samples * 2])

            for frame in container.decode(audio=0):
                frame.pts = None
                append(frame)
            append(None)
    except (OSError, ValueError, OverflowError, av.error.FFmpegError):
        raise RecognitionError("无法解码录音，请检查文件或转为 WAV 后上传") from None
    length = (pcm.tell() - offset) // BYTES_MS
    # 仅移除一个编码帧内的尾部填充。保留首段及所有中间片段的原始采样位置。
    if timeline and 0 < length - timeline[0] <= timeline[1]:
        length = timeline[0]
        pcm.seek(offset + length * BYTES_MS)
        pcm.truncate()
    if length < 100:
        raise RecognitionError("录音过短，请检查原音")
    return length


def playback_wav(source: Path) -> Path:
    """Immutable uploads share a local, seekable PCM copy. Never publish a partial WAV."""
    target = source.with_suffix(".playback.wav")
    with _PLAYBACK_LOCKS[hash(source) % len(_PLAYBACK_LOCKS)]:
        if target.is_symlink():
            raise FileNotFoundError()
        if target.is_file():
            return target
        # Reserve a standard PCM header and stream directly to disk, even for long recordings.
        header = struct.Struct("<4sI4s4sIHHIIHH4sI")
        temp = tempfile.NamedTemporaryFile(dir=source.parent, suffix=".part", delete=False)
        staging = Path(temp.name)
        try:
            with temp as out:
                out.seek(header.size)
                size = decode(source, out) * BYTES_MS
                out.truncate(header.size + size)
                out.seek(0)
                out.write(header.pack(b"RIFF", size + header.size - 8, b"WAVE", b"fmt ",
                                      16, 1, 1, RATE, RATE * 2, 2, 16, b"data", size))
            staging.replace(target)
        finally:
            staging.unlink(missing_ok=True)
        return target


def chunks(pcm: BinaryIO, duration_ms: int, start_ms: int = 0):
    """约 25 秒一段，在末尾 5 秒优先选低能量停顿，不丢弃静音或重叠采样。"""
    while start_ms < duration_ms:
        pcm.seek(start_ms * BYTES_MS)
        end = min(start_ms + 25000, duration_ms)
        if duration_ms - end < 3000:
            end = duration_ms
        data = pcm.read((end - start_ms) * BYTES_MS)
        if len(data) != (end - start_ms) * BYTES_MS:
            raise RecognitionError("录音分段不完整")
        if end != duration_ms:
            # 比较 100 ms 的平均绝对振幅。无明显停顿时保留 25 秒边界。
            samples = memoryview(data).cast("h")
            cut, best = 25000, 450
            for ms in range(24900, 19999, -100):
                window = samples[(ms-50)*16:(ms+50)*16]
                energy = sum(map(abs, window)) / len(window)
                if energy < best:
                    cut, best = ms, energy
            end = start_ms + cut
            data = data[:cut * BYTES_MS]
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            wav.writeframes(data)
        yield start_ms, end, buf.getvalue()
        start_ms = end


def transcribe(wav: bytes, expected_ms: int, key: str) -> str:
    boundary = uuid.uuid4().hex
    header = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
              'filename="clip.wav"\r\nContent-Type: audio/wav\r\n\r\n')
    body = header.encode() + wav + f"\r\n--{boundary}--\r\n".encode()
    if current_key() != key:
        raise RecognitionError("密钥已更新，已停止发送后续片段")
    data = _post("/v1/tools/asr", body, f"multipart/form-data; boundary={boundary}", key)
    text, duration = data.get("text"), data.get("duration_ms")
    if ("error" in data or not isinstance(text, str) or len(text) > 5000
            or type(duration) is not int or duration <= 0 or abs(duration - expected_ms) > 250):
        raise RecognitionError("语音服务返回的文字或时长异常，已停止后续转写")
    return text.strip()
