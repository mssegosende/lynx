from enum import StrEnum

from pydantic import BaseModel, Field


class RiskLevel(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class CaseAssessment(BaseModel):
    supporting_signals: list[str]
    mitigating_signals: list[str]
    reasoning: str
    risk_level: RiskLevel
    confidence: float = Field(ge=0, le=1)
