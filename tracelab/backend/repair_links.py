"""按项目和记录 ID 预览、备份并修复旧版格式异常的素材关联。"""
import argparse
import json
from uuid import uuid4

from sqlalchemy import select

from app import config
from app.database import SessionLocal
from app.errors import ApiError
from app.models import ErrorTrace, EvidenceMark, ExperimentLog, StudyAsset
from app.serializers import parse_json
from app.services.projects import require_project


def repair(project: str, record: str, apply: bool = False):
    model, field = (ErrorTrace, "evidence_ids") if record.startswith("tr_") else (ExperimentLog, "linked_asset_ids")
    with SessionLocal() as db:
        require_project(db, project, for_write=apply)
        row = db.get(model, record, with_for_update=apply)
        if row is None or row.project_id != project:
            raise ValueError("此项目中不存在指定记录")
        raw = getattr(row, field)
        value = parse_json(raw, [])
        if isinstance(value, list) and all(isinstance(i, str) for i in value):
            raise ValueError("原字段已经是字符串数组，无需格式修复")
        # 只找回能精确对应到本项目的 ID，不从任意文本猜测关联。
        candidates = list(value) if isinstance(value, list) else [value]
        candidates.extend(db.scalars(select(EvidenceMark.asset_id).where(
            EvidenceMark.project_id == project, EvidenceMark.record_id == record
        ).order_by(EvidenceMark.asset_id)))
        local = set(db.scalars(select(StudyAsset.id).where(StudyAsset.project_id == project)))
        ids = list(dict.fromkeys(i for i in candidates if isinstance(i, str) and i in local))
        print(f"{project} / {record} / {field} -> {ids}")
        if not apply:
            print("仅预览，未修改记录。")
            return
        folder = config.DATA_DIR / "link-backups"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{uuid4().hex}.json"
        with path.open("x", encoding="utf-8") as backup:
            json.dump({"project":project, "record":record, "field":field, "original":raw, "restored":ids},
                      backup, ensure_ascii=False, indent=2)
        setattr(row, field, json.dumps(ids))
        db.commit()
        print(f"修复完成，请刷新工作台。原字段备份位于 {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_id")
    parser.add_argument("record_id")
    parser.add_argument("--apply", action="store_true", help="备份并写入修复结果，默认仅预览")
    args = parser.parse_args()
    try:
        repair(args.project_id, args.record_id, args.apply)
    except (ValueError, ApiError) as exc:
        parser.error(str(exc))
