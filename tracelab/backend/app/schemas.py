import json
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProjectCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    course_name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)


class TraceCapture(BaseModel):
    project_id: str = Field(min_length=1, max_length=48)
    error_type: str = Field(min_length=1, max_length=120)
    error_message: str = Field(default="", max_length=4000)
    code_snippet: str = Field(default="", max_length=8000)
    # SDK 发 dict，手工 curl 时也允许直接发 JSON 字符串
    tensor_summary: dict[str, Any] | str = Field(default_factory=dict)


class ExperimentLogCreate(BaseModel):
    project_id: str = Field(min_length=1, max_length=48)
    run_name: str = Field(min_length=1, max_length=160)
    hyperparams: dict[str, Any] | str = Field(default_factory=dict)
    metrics: dict[str, Any] | str = Field(default_factory=dict)
    hypothesis_note: str = Field(default="", max_length=4000)
    linked_asset_ids: list[Annotated[str, Field(min_length=1, max_length=48)]] = Field(default_factory=list)

    @field_validator("linked_asset_ids", mode="before")
    @classmethod
    def decode_linked_assets(cls, value):
        # 旧 SDK / 手工请求也可以把数组编码成 JSON 字符串。
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except (ValueError, RecursionError) as exc:
                raise ValueError("请提供素材 ID 数组") from exc
        return value

    @field_validator("linked_asset_ids")
    @classmethod
    def unique_linked_assets(cls, ids: list[str]) -> list[str]:
        if any(not item.strip() or item != item.strip() for item in ids):
            raise ValueError("素材 ID 不能为空或带首尾空白")
        return list(dict.fromkeys(ids))
