"""Offline regression tests for conflicting duplicate states and shared send slots."""
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from threading import Barrier, Event, Lock
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import BackgroundTasks
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import AudioTranscription as Job, Project, StudyAsset
from app.services import asr, transcription


class DuplicateTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.db = Session(engine, expire_on_commit=False)
        self.addCleanup(self.db.close)
        self.db.add(Project(id="p", title="test"))
        self.bg = BackgroundTasks()

    def asset(self, name, state, end=0, age=0):
        row = StudyAsset(id=name, project_id="p", asset_type="audio_clip",
                         device_source="phone", file_path="uploads/p/"+name)
        if state:
            parts = [dict(start_ms=0, end_ms=end, text="原文")] if end else []
            row.transcription = Job(project_id="p", asset_id=name, state=state, digest="hash",
                                    updated_at=datetime.now()-timedelta(seconds=age),
                                    ticket=name, segments=json.dumps(parts), duration_ms=3000,
                                    charged_seconds=1)
        self.db.add(row)
        self.db.flush()
        return row

    def reserve(self, row):
        with patch.object(asr, "settings", return_value=asr.Settings(True, 2, "")):
            transcription.reserve(self.db, row, "hash", row.id if row.transcription else "", self.bg)
        self.db.flush()
        return sum(t.func is transcription.process for t in self.bg.tasks)

    def test_ready_wins_over_newer_failure_and_preserves_edits(self):
        ready = self.asset("ready", "ready", 3000, age=20)
        ready.raw_content = "用户校订"
        retry = self.asset("failed", "failed", 1000)
        for row in (retry, self.asset("fresh", None)):
            self.assertEqual(self.reserve(row), 0)
            self.assertEqual((row.transcription.state, row.raw_content), ("ready", "原文"))
        self.assertEqual((ready.raw_content, ready.transcription.ticket), ("用户校订", "ready"))
        self.assertEqual(retry.transcription.charged_seconds, 1)

    def test_retry_joins_live_job(self):
        live = self.asset("live", "running", 1000, age=5)
        retry = self.asset("retry", "failed")
        self.assertEqual(self.reserve(retry), 0)
        self.assertEqual(retry.transcription.ticket, live.transcription.ticket)
        self.assertEqual(retry.transcription.state, "running")

    def test_retry_uses_furthest_saved_progress(self):
        expired = self.asset("stale", "running", 2000, age=700)
        retry = self.asset("retry", "failed", 1000)
        self.assertEqual(self.reserve(retry), 1)
        self.assertEqual(retry.transcription.ticket, expired.transcription.ticket)
        self.assertEqual(json.loads(retry.transcription.segments)[0]["end_ms"], 2000)


    def run_worker(self, asset, duration, *, on_decode=None, on_send=None):
        ticket = asset.transcription.ticket
        self.db.commit()
        engine = self.db.get_bind()

        def decode(path, pcm):
            pcm.write(bytes(duration * asr.BYTES_MS))
            if on_decode:
                on_decode()
            return duration

        def send(*args):
            if on_send:
                on_send()
            return "新增"

        with (patch.object(transcription, "SessionLocal", side_effect=lambda: Session(engine)),
              patch.object(transcription.recognition, "_path", return_value=Path("clip.m4a")),
              patch.object(asr, "current_key", return_value="placeholder"),
              patch.object(asr, "settings", return_value=asr.Settings(True, 2, "")),
              patch.object(asr, "decode", side_effect=decode),
              patch.object(asr, "transcribe", side_effect=send) as mock_send):
            self.assertTrue(transcription._run("p", asset.id, ticket))
        self.db.expire_all()
        return [call.args[1] for call in mock_send.call_args_list]

    def test_old_padded_final_segment_recovers_locally(self):
        old = self.asset("old", "failed", 53120)
        old.transcription.duration_ms = 53120
        old.corrected_content = "人工稿"
        self.assertEqual(self.reserve(old), 1)
        self.assertEqual(self.run_worker(old, 53064), [])
        job = old.transcription
        self.assertEqual((job.state, job.duration_ms, job.charged_seconds), ("ready", 53064, 1))
        self.assertEqual(json.loads(job.segments)[-1]["end_ms"], 53064)
        self.assertEqual((old.raw_content, old.corrected_content), ("原文", "人工稿"))

    def test_reject_changed_duration_and_discontinuous_checkpoint(self):
        for start, duration, suffix in [(0, 2800, ".m4a"), (0, 2999, ".wav"), (10, 3000, ".m4a")]:
            with self.subTest(start=start, duration=duration, suffix=suffix):
                with self.assertRaises(asr.RecognitionError):
                    transcription._resume_point([dict(start_ms=start, end_ms=3000)], 3000, duration, suffix)

    def test_join_during_decode_skips_already_saved_audio(self):
        live = self.asset("live", "running", 1000)
        retry = self.asset("retry", "failed", 2000)
        def join():
            self.assertEqual(self.reserve(retry), 0)
            self.db.commit()
        self.assertEqual(self.run_worker(live, 3000, on_decode=join), [1000])
        self.assertEqual(live.transcription.charged_seconds, 2)
        self.assertEqual(retry.transcription.charged_seconds, 1)
        for row in (live, retry):
            self.assertEqual(row.transcription.state, "ready")
            self.assertEqual(json.loads(row.transcription.segments)[-1]["start_ms"], 2000)

    def test_late_response_cannot_replace_saved_text_at_same_boundary(self):
        live = self.asset("live", "running", 1000)
        retry = self.asset("retry", "failed", 3000)
        def join():
            self.assertEqual(self.reserve(retry), 0)
            self.db.commit()
        self.assertEqual(self.run_worker(live, 3000, on_send=join), [2000])
        for row in (live, retry):
            self.assertEqual((row.transcription.state, row.raw_content), ("ready", "原文"))

    def test_late_response_cannot_overwrite_longer_checkpoint(self):
        live = self.asset("live", "running", 25000)
        retry = self.asset("retry", "failed", 56000)
        live.transcription.duration_ms = retry.transcription.duration_ms = 56000
        def join():
            self.assertEqual(self.reserve(retry), 0)
            self.db.commit()
        self.assertEqual(self.run_worker(live, 56000, on_send=join), [24900])
        for row in (live, retry):
            self.assertEqual((row.transcription.state, row.raw_content), ("ready", "原文"))
            self.assertEqual(json.loads(row.transcription.segments)[-1]["end_ms"], 56000)


class SendLimitTests(unittest.TestCase):
    def test_eight_projects_share_four_slots_before_debit(self):
        decoded, full, release, lock = Barrier(8, timeout=15), Event(), Event(), Lock()
        charged = []
        active = peak = 0

        def session():
            db = MagicMock()
            def lookup(model, key):
                job = SimpleNamespace(ticket=key, state="running", segments="[]", duration_ms=0)
                return SimpleNamespace(project_id=key, transcription=job)
            db.__enter__.return_value.get.side_effect = lookup
            return db

        def decode(*args):
            decoded.wait()
            return 1000

        def checkpoint(project, asset, ticket, **kwargs):
            if kwargs.get("seconds"):
                with lock:
                    charged.append(project)
            return True

        def send(*args):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
                if active == 4:
                    full.set()
            if not release.wait(15):
                raise TimeoutError()
            with lock:
                active -= 1
            return "text"

        with (patch.object(transcription, "SessionLocal", side_effect=session),
              patch.object(transcription.recognition, "_path", return_value=Path("clip.wav")),
              patch.object(asr, "current_key", return_value="placeholder"),
              patch.object(asr, "decode", side_effect=decode),
              patch.object(asr, "chunks", return_value=[(0, 1000, b"")]),
              patch.object(asr, "transcribe", side_effect=send),
              patch.object(transcription, "_checkpoint", side_effect=checkpoint),
              ThreadPoolExecutor(max_workers=8) as pool):
            work = [pool.submit(transcription._run, n, n, n) for n in range(8)]
            try:
                self.assertTrue(full.wait(15))
                with lock:
                    self.assertEqual(len(charged), 4)
            finally:
                release.set()
            self.assertTrue(all(job.result() for job in work))
        self.assertEqual((peak, sorted(charged)), (4, list(range(8))))
