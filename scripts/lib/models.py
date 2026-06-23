from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

SkillType = Literal["tender", "standalone", "cross"]
Verdict = Literal["pass", "fail", "manual", "pending"]


@dataclass
class Chunk:
    chunk_id: str
    text: str
    page: int
    source: Literal["paragraph", "table", "ocr"]
    section_hint: str = ""


@dataclass
class AuditRule:
    id: str
    category: str
    risk_point: str
    skill: SkillType
    identification_keywords: list[str]
    output_pass: str
    output_fail: str
    basis: str
    tender_keywords: list[str] = field(default_factory=list)
    bid_keywords: list[str] = field(default_factory=list)
    thresholds: dict = field(default_factory=dict)


@dataclass
class AuditResult:
    rule_id: str
    risk_point: str
    identification: str
    verdict: Verdict
    suggestion: str
    pages: str
    basis: str
