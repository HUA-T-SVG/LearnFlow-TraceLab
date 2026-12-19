"""Force a concurrent commit after the parent SELECT without timing sleeps."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.database import Base
from app.models import AudioTranscription, ImageRecognition, Project, StudyAsset
from app.routers.assets import list_project_assets


class AssetSnapshotTests(unittest.TestCase):
    def test_audio_snapshot(self):
        self.check_snapshot("audio_clip", AudioTranscription, "transcription")

    def test_board_snapshot(self):
        self.check_snapshot("blackboard_photo", ImageRecognition, "recognition")

    def check_snapshot(self, kind, model, field):
        with tempfile.TemporaryDirectory() as tmp:
            engine = create_engine("sqlite:///" + (Path(tmp)/"race.db").as_posix())
            try:
                with engine.connect() as conn:
                    self.assertEqual(conn.exec_driver_sql("PRAGMA journal_mode=WAL").scalar(), "wal")
                Base.metadata.create_all(engine)
                def asset(key):
                    return StudyAsset(id=key, project_id="p", device_source="phone",
                                      asset_type=kind, file_path="uploads/p/" + key)
                with Session(engine) as db:
                    db.add_all([Project(id="p", title="test"), asset("a")])
                    fields = dict(asset_id="a", project_id="p", digest="hash", ticket="ticket", state="running")
                    if model is ImageRecognition:
                        fields.update(mode="ocr", started_at=datetime.now())
                    else:
                        fields.update(updated_at=datetime.now())
                    db.add(model(**fields))
                    db.commit()

                committed = False
                def interleave(conn, cursor, sql, params, context, many):
                    nonlocal committed
                    if committed or "FROM study_assets" not in sql:
                        return
                    committed = True
                    with Session(engine) as writer:
                        writer.add(asset("b"))
                        writer.get(StudyAsset, "a").raw_content = "confirmed"
                        writer.get(model, "a").state = "ready"
                        writer.commit()

                event.listen(engine, "after_cursor_execute", interleave)
                def read():
                    with Session(engine) as db:
                        data = list_project_assets("p", kind, 50, 0, db)["data"]
                        row = next(r for r in data["assets"] if r["asset_id"] == "a")
                        return row[field]["state"], row["raw_content"], data["total"], len(data["assets"])
                self.assertEqual(read(), ("running", "", 1, 1))
                self.assertTrue(committed)
                self.assertEqual(read(), ("ready", "confirmed", 2, 2))
            finally:
                engine.dispose()
