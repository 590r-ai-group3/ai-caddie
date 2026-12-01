"""Project paths and YAML-backed settings."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

ROOT = Path(os.environ.get("AI_CADDIE_ROOT", Path(__file__).resolve().parents[2]))
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
EVAL_DIR = DATA_DIR / "eval"
REPORTS_DIR = ROOT / "evals" / "reports"
LOG_DIR = ROOT / "logs"

load_dotenv(ROOT / ".env")


class ModelSpec(BaseModel):
    provider: Literal["anthropic", "ollama"]
    model: str
    effort: str | None = None


class SourceSpec(BaseModel):
    file: str
    kind: Literal["rules", "guide"]


class RetrievalSettings(BaseModel):
    top_k: int = 8
    candidates: int = 30
    rrf_k: int = 60
    use_llm_rewrite: bool = True
    context_char_budget: int = 24000


class RulesSettings(BaseModel):
    edition: str = "2023"
    sources: list[SourceSpec] = Field(default_factory=list)
    chunk_max_chars: int = 2400
    retrieval: RetrievalSettings = Field(default_factory=RetrievalSettings)


class Settings(BaseModel):
    rules: RulesSettings
    models: dict[str, ModelSpec]
    pricing: dict[str, dict[str, float]] = Field(default_factory=dict)

    @property
    def chunks_path(self) -> Path:
        return PROCESSED_DIR / f"chunks-{self.rules.edition}.jsonl"

    @property
    def chroma_dir(self) -> Path:
        return PROCESSED_DIR / "chroma"

    @property
    def collection_name(self) -> str:
        return f"rules_{self.rules.edition}"


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open() as f:
        return yaml.safe_load(f) or {}


@lru_cache
def get_settings() -> Settings:
    settings = _load_yaml(CONFIG_DIR / "settings.yaml")
    models = _load_yaml(CONFIG_DIR / "models.yaml")
    pricing = models.pop("pricing", {})
    return Settings(rules=settings["rules"], models=models, pricing=pricing)
