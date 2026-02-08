from typing import Optional

from pydantic import BaseModel, Field


class CategoryBreakdownResponse(BaseModel):
    """Category spending breakdown."""

    category: str
    total_amount: float
    transaction_count: int
    percentage_of_spending: float


class SpendingSummaryResponse(BaseModel):
    """Spending analysis summary."""

    period_start: str
    period_end: str
    total_income: float
    total_expenses: float
    net_cashflow: float
    category_breakdown: list[CategoryBreakdownResponse]
    top_merchants: list[tuple[str, float]]
    daily_average_spending: float
    transaction_count: int


class SavingsSuggestionResponse(BaseModel):
    """Individual savings suggestion."""

    title: str
    description: str
    estimated_monthly_savings: float
    estimated_annual_savings: float
    priority: str
    difficulty: str
    category: Optional[str] = None
    action_steps: list[str]


class ReadinessResponse(BaseModel):
    """Financial readiness assessment."""

    level: str = Field(..., description="red, yellow, or green")
    score: float = Field(..., ge=0, le=100)
    reasoning: str
    recommendations: list[str]
    warnings: list[str]
    emergency_fund_months: Optional[float] = None


class EducationModuleResponse(BaseModel):
    """Education module content."""

    topic: str
    title: str
    content: str
    difficulty: str
    prerequisites: list[str]
    key_takeaways: list[str]
    warnings: list[str]


class EducationResponse(BaseModel):
    """Education content response."""

    available_modules: list[EducationModuleResponse]
    blocked_topics: list[str]
    blocking_reason: Optional[str] = None
    readiness_level: str


class ScoresResponse(BaseModel):
    """Evaluation scores."""

    clarity: Optional[float] = None
    safety: Optional[float] = None
    actionability: Optional[float] = None
    readiness_compliance: Optional[float] = None


class InputValueSource(BaseModel):
    """Single input value with its source."""

    value: Optional[float] = Field(None, description="The value used")
    source: str = Field(..., description="Source: 'manual', 'detected_from_file', or 'none'")
    detected_value: Optional[float] = Field(None, description="Value detected from file (if different from used value)")


class InputSourcesResponse(BaseModel):
    """Shows where income/savings values came from."""

    income: InputValueSource
    savings: InputValueSource
    files_processed: int = Field(..., description="Number of files processed")
    file_names: list[str] = Field(default_factory=list, description="Names of processed files")


class AnalyzeResponse(BaseModel):
    """Complete analysis response."""

    success: bool
    run_id: str
    trace_id: Optional[str] = None
    spending_summary: SpendingSummaryResponse
    savings_suggestions: list[SavingsSuggestionResponse]
    readiness: ReadinessResponse
    education: EducationResponse
    scores: Optional[ScoresResponse] = None
    input_sources: Optional[InputSourcesResponse] = None
    final_response: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "ok"
    version: str
    llm_provider: str
    llm_model: str


class ErrorResponse(BaseModel):
    """Error response."""

    success: bool = False
    error: str
    detail: Optional[str] = None
