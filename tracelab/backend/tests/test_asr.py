"""离线语音协议与真实编解码测试。不得联网。"""
import io
import os
import tempfile
import unittest
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import av

from app.services import asr

KEY = "local-only-placeholder"
ENV = dict(TRACELAB_AI_PROVIDER="deepseek", TRACELAB_AI_MODEL_NAME="deepseek-flash",
           TRACELAB_AI_API_KEY=KEY, TRACELAB_ASR_ENABLED="1")


class AudioTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, ENV, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_opt_in_and_separate_from_ocr(self):
        self.assertTrue(asr.settings().enabled)
        for k, v in [("ASR_ENABLED", "0"), ("ASR_ENABLED", "true"), ("AI_API_KEY", ""),
                     ("AI_PROVIDER", "openai"), ("AI_BASE_URL", "https://example.org"),
                     ("ASR_MINUTES", "0"), ("ASR_MINUTES", "1441"), ("ASR_MINUTES", "-1")]:
            with self.subTest(k=k), patch.dict(os.environ, {"TRACELAB_"+k: v, "TRACELAB_VISION_AUTO": "1"}):
                self.assertFalse(asr.settings().enabled)
                with self.assertRaises(asr.RecognitionError):
                    asr.current_key()

    def test_chunk_boundaries_are_contiguous(self):
        sound = b"\x00\x10" * 16000
        pcm = sound * 22 + bytes(32000) + sound * 30
        parts = list(asr.chunks(io.BytesIO(pcm), 53000))
        self.assertEqual(parts[0][0], 0)
        self.assertTrue(22000 < parts[0][1] < 23000)
        self.assertEqual(parts[-1][1], 53000)
        recovered = bytearray()
        for start, end, chunk in parts:
            self.assertEqual(start*32, len(recovered))
            self.assertLessEqual(end-start, 28000)
            with wave.open(io.BytesIO(chunk)) as f:
                self.assertEqual((f.getnchannels(), f.getsampwidth(), f.getframerate()), (1, 2, 16000))
                self.assertEqual(f.getnframes(), (end-start)*16)
                recovered.extend(f.readframes(f.getnframes()))
        self.assertEqual(pcm, recovered)
        self.assertEqual(list(asr.chunks(io.BytesIO(pcm), 53000, parts[0][1])), parts[1:])

    def test_source_wav(self):
        pcm = io.BytesIO()
        path = Path(__file__).resolve().parents[2] / "tests/fixtures/sample_lecture.wav"
        self.assertEqual(asr.decode(path, pcm), 2000)
        self.assertEqual(pcm.tell(), 64000)

    def test_browser_webm_opus(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "clip.webm"
            with av.open(str(path), "w") as f:
                stream = f.add_stream("libopus", rate=48000)
                stream.layout = "mono"
                for _ in range(50):
                    frame = av.AudioFrame("s16", "mono", 960)
                    frame.sample_rate = 48000
                    frame.planes[0].update(bytes(1920))
                    f.mux(stream.encode(frame))
                f.mux(stream.encode())
            self.assertAlmostEqual(asr.decode(path, io.BytesIO()), 1000, delta=20)

    def test_concurrent_aac_preview_uses_one_complete_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "clip.aac"
            with av.open(str(path), "w", format="adts") as out:
                stream = out.add_stream("aac", rate=16000)
                stream.layout = "mono"
                frame = av.AudioFrame("s16", "mono", 16000)
                frame.sample_rate = 16000
                frame.planes[0].update(bytes(32000))
                out.mux(stream.encode(frame))
                out.mux(stream.encode())
            pcm = io.BytesIO()
            duration = asr.decode(path, pcm)
            def read_copy(_):
                with wave.open(str(asr.playback_wav(path))) as wav:
                    return wav.readframes(wav.getnframes())
            with (patch.object(asr, "decode", wraps=asr.decode) as decode,
                  ThreadPoolExecutor(max_workers=8) as pool):
                copies = list(pool.map(read_copy, range(8)))
            self.assertEqual(decode.call_count, 1)
            self.assertEqual(copies, [pcm.getvalue()[:duration * asr.BYTES_MS]] * 8)
            self.assertFalse(list(path.parent.glob("*.part")))

    def test_corrupt_aac_preview_leaves_only_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "invalid.aac"
            source.write_bytes(b"broken recording")
            with self.assertRaises(asr.RecognitionError):
                asr.playback_wav(source)
            self.assertEqual(list(source.parent.iterdir()), [source])
            self.assertEqual(source.read_bytes(), b"broken recording")

    def test_aac_container_padding(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ext, fmt in [("m4a", "mp4"), ("mp4", "mp4"), ("3gp", "3gp")]:
                with self.subTest(ext=ext):
                    path = Path(tmp) / ("lecture." + ext)
                    with av.open(str(path), "w", format=fmt) as out:
                        stream = out.add_stream("aac", rate=16000)
                        stream.layout = "mono"
                        for _ in range(20):
                            frame = av.AudioFrame("s16", "mono", 1600)
                            frame.sample_rate = 16000
                            frame.planes[0].update(bytes(3200))
                            out.mux(stream.encode(frame))
                        out.mux(stream.encode())
                    with av.open(str(path)) as container:
                        track = container.streams.audio[0]
                        expected = round(track.time_base * track.duration * 1000)
                    pcm = io.BytesIO()
                    self.assertEqual(asr.decode(path, pcm), expected)
                    self.assertEqual(len(pcm.getvalue()), expected*asr.BYTES_MS)
                    self.assertEqual(list(asr.chunks(pcm, expected))[-1][1], expected)

    def test_reject_invalid_audio_and_overflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "clip.wav"
            path.write_bytes(b"not a wave file")
            with self.assertRaises(asr.RecognitionError):
                asr.decode(path, io.BytesIO())
            with wave.open(str(path), "wb") as f:
                f.setparams((1, 2, 16000, 0, "NONE", "test"))
                f.writeframes(bytes(32000))
            with patch.object(asr, "MAX_MS", 200), self.assertRaises(asr.RecognitionError):
                asr.decode(path, io.BytesIO())

    def test_only_sends_wav(self):
        with patch.object(asr, "_post", return_value={"text": " 课堂 ", "duration_ms": 2010}) as post:
            self.assertEqual(asr.transcribe(b"RIFF", 2000, KEY), "课堂")
        post.assert_called_once()
        path, data, mime, key = post.call_args.args
        self.assertEqual(path, "/v1/tools/asr")
        self.assertEqual(key, KEY)
        self.assertEqual(data.count(b"Content-Disposition: "), 1)
        self.assertIn(b'name="file"; filename="clip.wav"', data)
        self.assertIn(b"audio/wav\r\n\r\nRIFF\r\n", data)
        self.assertIn("multipart/form-data", mime)

    def test_reject_malformed_timing_and_error_envelope(self):
        for item in [dict(duration_ms=True, text="ok"), dict(duration_ms=5000, text="ok"),
                     dict(text="ok"), dict(duration_ms=2000, text="ok", error={}),
                     dict(text=1, duration_ms=2000), dict(text="x"*5001, duration_ms=2000)]:
            with patch.object(asr, "_post", return_value=item), self.assertRaises(asr.RecognitionError):
                asr.transcribe(b"WAV", 2000, KEY)

    def test_never_retries_and_stops_on_config_change(self):
        with patch.object(asr, "_post", side_effect=asr.RecognitionError("超时")) as post:
            with self.assertRaises(asr.RecognitionError):
                asr.transcribe(b"WAV", 2000, KEY)
            post.assert_called_once()
        for change in [dict(TRACELAB_AI_API_KEY="changed"), dict(TRACELAB_ASR_ENABLED="0")]:
            with patch.dict(os.environ, change), patch.object(asr, "_post") as post:
                with self.assertRaises(asr.RecognitionError):
                    asr.transcribe(b"WAV", 2000, KEY)
                post.assert_not_called()
