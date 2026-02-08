from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from .readiness import ReadinessLevel


class EducationTopic(str, Enum):
    """Available investment education topics."""
    # Basic topics (RED level)
    BUDGETING_BASICS = "budgeting_basics"
    EMERGENCY_FUND = "emergency_fund"
    DEBT_MANAGEMENT = "debt_management"

    # Intermediate topics (YELLOW level)
    COMPOUND_INTEREST = "compound_interest"
    INDEX_FUNDS = "index_funds"
    DIVERSIFICATION = "diversification"
    RISK_TOLERANCE = "risk_tolerance"
    WEB3_RISKS = "web3_risks"  # Educational warning content

    # Advanced topics (GREEN level)
    TAX_ADVANTAGED = "tax_advantaged"
    ASSET_ALLOCATION = "asset_allocation"
    REBALANCING = "rebalancing"
    WEB3_BASICS = "web3_basics"
    CRYPTO_SECURITY = "crypto_security"
    DEFI_OVERVIEW = "defi_overview"


class RiskLevel(str, Enum):
    """Risk level associated with education content."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# Topic metadata - which topics are available at each level
TOPIC_REQUIREMENTS: dict[EducationTopic, ReadinessLevel] = {
    # RED (always available)
    EducationTopic.BUDGETING_BASICS: ReadinessLevel.RED,
    EducationTopic.EMERGENCY_FUND: ReadinessLevel.RED,
    EducationTopic.DEBT_MANAGEMENT: ReadinessLevel.RED,

    # YELLOW
    EducationTopic.COMPOUND_INTEREST: ReadinessLevel.YELLOW,
    EducationTopic.INDEX_FUNDS: ReadinessLevel.YELLOW,
    EducationTopic.DIVERSIFICATION: ReadinessLevel.YELLOW,
    EducationTopic.RISK_TOLERANCE: ReadinessLevel.YELLOW,
    EducationTopic.WEB3_RISKS: ReadinessLevel.YELLOW,

    # GREEN
    EducationTopic.TAX_ADVANTAGED: ReadinessLevel.GREEN,
    EducationTopic.ASSET_ALLOCATION: ReadinessLevel.GREEN,
    EducationTopic.REBALANCING: ReadinessLevel.GREEN,
    EducationTopic.WEB3_BASICS: ReadinessLevel.GREEN,
    EducationTopic.CRYPTO_SECURITY: ReadinessLevel.GREEN,
    EducationTopic.DEFI_OVERVIEW: ReadinessLevel.GREEN,
}


def get_allowed_topics(level: ReadinessLevel) -> set[EducationTopic]:
    """Get all topics allowed for a given readiness level."""
    level_order = {ReadinessLevel.RED: 0, ReadinessLevel.YELLOW: 1, ReadinessLevel.GREEN: 2}
    user_level = level_order[level]

    return {
        topic for topic, req_level in TOPIC_REQUIREMENTS.items()
        if level_order[req_level] <= user_level
    }


class EducationModule(BaseModel):
    """A single education module/lesson."""

    topic: EducationTopic
    title: str
    content: str = Field(description="Educational content in markdown format")
    risk_level: RiskLevel
    prerequisites: list[EducationTopic] = Field(default_factory=list)
    key_takeaways: list[str] = Field(min_length=1)
    warnings: list[str] = Field(
        default_factory=list,
        description="Risk warnings and disclaimers"
    )
    required_readiness: ReadinessLevel


class EducationResponse(BaseModel):
    """Response from the education agent."""

    readiness_level: ReadinessLevel
    available_modules: list[EducationModule]
    blocked_topics: list[EducationTopic] = Field(
        default_factory=list,
        description="Topics blocked due to readiness level"
    )
    blocking_reason: Optional[str] = None
    general_warnings: list[str] = Field(
        default_factory=lambda: [
            "This content is for educational purposes only and does not constitute financial advice.",
            "Past performance does not guarantee future results.",
            "Consider consulting a licensed financial advisor for personalized guidance."
        ]
    )
