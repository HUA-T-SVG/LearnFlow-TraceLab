from typing import Any

from pydantic import BaseModel, ConfigDict, Field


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
    linked_asset_ids: list[str] | str = Field(default_factory=list)
