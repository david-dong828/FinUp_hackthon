import json
from decimal import Decimal
from typing import Optional

from packages.agents.base import AgentContext, BaseAgent
from packages.agents.prompts.readiness import (
    READINESS_SYSTEM_PROMPT,
    READINESS_USER_PROMPT_TEMPLATE,
)
from packages.core.models.readiness import ReadinessFactors, ReadinessLevel, ReadinessResult
from packages.core.models.spending import SpendSummary
from packages.llm.provider import LLMProvider
from packages.observability.decorators import trace_agent
from packages.observability.tracer import OpikTracer


class ReadinessEvaluatorAgent(BaseAgent[SpendSummary, ReadinessResult]):
    """
    Agent that evaluates financial readiness for investment education.

    This agent:
    1. Analyzes spending patterns and financial stability
    2. Calculates emergency fund coverage
    3. Determines appropriate readiness level (RED/YELLOW/GREEN)
    4. Provides recommendations for improvement
    """

    def __init__(self, llm: LLMProvider, tracer: OpikTracer):
        super().__init__(llm, tracer, "readiness_agent")

    def get_system_prompt(self) -> str:
        return READINESS_SYSTEM_PROMPT

    @trace_agent("readiness_evaluation")
    async def execute(
        self,
        input_data: SpendSummary,
        context: AgentContext,
    ) -> ReadinessResult:
        """Evaluate financial readiness based on spending summary."""

        # Step 1: Calculate base metrics
        with self.tracer.span("calculate_metrics"):
            metrics = self._calculate_metrics(input_data, context)

        # Step 2: Build prompt with financial data
        with self.tracer.span("build_prompt"):
            user_prompt = self._build_user_prompt(input_data, context, metrics)

        # Step 3: Get LLM evaluation
        with self.tracer.span("llm_evaluation"):
            try:
                llm_response = await self._call_llm(user_prompt, temperature=0.3)
            except Exception as exc:
                self.tracer.log_output({
                    "llm_error": str(exc),
                    "fallback": "heuristic_assessment",
                })
                llm_response = ""

        # Step 4: Parse readiness result (fallback if needed)
        with self.tracer.span("parse_result"):
            if llm_response:
                result = self._parse_result(llm_response, metrics)
            else:
                result = self._heuristic_assessment(metrics)

        context.readiness_result = result
        return result

    def _calculate_metrics(
        self,
        spend_summary: SpendSummary,
        context: AgentContext,
    ) -> dict:
        """Calculate key financial metrics."""

        # Estimate monthly values from the analysis period
        period_days = (spend_summary.period_end - spend_summary.period_start).days + 1
        monthly_factor = 30 / period_days if period_days > 0 else 1

        monthly_income = float(spend_summary.total_income) * monthly_factor
        monthly_expenses = float(spend_summary.total_expenses) * monthly_factor
        monthly_surplus = monthly_income - monthly_expenses

        # Use provided income if available, otherwise estimate
        if context.user_income:
            monthly_income = float(context.user_income)

            # SAFEGUARD: For very short periods with user-provided income,
            # don't let scaled expenses exceed reasonable bounds.
            # If scaled expenses > 2x user income, it's likely a scaling artifact.
            if period_days < 14 and monthly_expenses > monthly_income * 2:
                # Use the actual net cashflow ratio to estimate monthly expenses
                # This prevents short sample periods from creating unrealistic deficits
                observed_expense_ratio = float(spend_summary.total_expenses) / float(spend_summary.total_income) if spend_summary.total_income > 0 else 0.7
                monthly_expenses = monthly_income * min(observed_expense_ratio, 0.95)

            monthly_surplus = monthly_income - monthly_expenses

        # Calculate emergency fund metrics
        current_savings = float(context.user_savings) if context.user_savings else 0
        emergency_fund_months = (
            current_savings / monthly_expenses if monthly_expenses > 0 else 0
        )

        # Calculate recurring commitment burden
        recurring_total = sum(
            float(rc.amount)
            for rc in spend_summary.recurring_charges
            if rc.frequency == "monthly"
        )

        # Estimate savings rate
        savings_rate = (monthly_surplus / monthly_income * 100) if monthly_income > 0 else 0

        return {
            "monthly_income": monthly_income,
            "monthly_expenses": monthly_expenses,
            "monthly_surplus": monthly_surplus,
            "current_savings": current_savings,
            "emergency_fund_months": emergency_fund_months,
            "recurring_total": recurring_total,
            "savings_rate": savings_rate,
            "daily_average": float(spend_summary.daily_average_spending),
            "subscription_count": len([
                rc for rc in spend_summary.recurring_charges
                if rc.category.value == "subscriptions"
            ]),
        }

    def _build_user_prompt(
        self,
        spend_summary: SpendSummary,
        context: AgentContext,
        metrics: dict,
    ) -> str:
        """Build the user prompt with financial data."""

        # Format category summary
        category_lines = []
        for cat in spend_summary.category_breakdown[:5]:
            category_lines.append(
                f"- {cat.category.value}: ${float(cat.total_amount):,.2f} "
                f"({cat.percentage_of_spending:.1f}%)"
            )
        category_summary = "\n".join(category_lines) or "No category data"

        return READINESS_USER_PROMPT_TEMPLATE.format(
            monthly_income=metrics["monthly_income"],
            monthly_expenses=metrics["monthly_expenses"],
            monthly_surplus=metrics["monthly_surplus"],
            current_savings=metrics["current_savings"],
            daily_average=metrics["daily_average"],
            savings_rate=metrics["savings_rate"],
            recurring_total=metrics["recurring_total"],
            subscription_count=metrics["subscription_count"],
            category_summary=category_summary,
        )

    def _parse_result(
        self,
        llm_response: str,
        metrics: dict,
    ) -> ReadinessResult:
        """Parse readiness result from LLM response."""

        try:
            # Try to extract JSON
            response_text = llm_response.strip()

            if "```json" in response_text:
                start = response_text.find("```json") + 7
                end = response_text.find("```", start)
                response_text = response_text[start:end].strip()
            elif "```" in response_text:
                start = response_text.find("```") + 3
                end = response_text.find("```", start)
                response_text = response_text[start:end].strip()

            data = json.loads(response_text)

            # Parse level
            level_str = data.get("level", "red").lower()
            try:
                level = ReadinessLevel(level_str)
            except ValueError:
                level = ReadinessLevel.RED

            # Parse factors
            factors_data = data.get("factors", {})
            factors = ReadinessFactors(
                has_emergency_fund=metrics["emergency_fund_months"] >= 1,
                emergency_fund_months=factors_data.get(
                    "emergency_fund_months",
                    metrics["emergency_fund_months"]
                ),
                target_emergency_months=3.0,
                monthly_surplus=Decimal(str(metrics["monthly_surplus"])),
                monthly_expenses=Decimal(str(metrics["monthly_expenses"])),
                current_savings=Decimal(str(metrics["current_savings"])),
                monthly_income=Decimal(str(metrics["monthly_income"])),
                cashflow_stability=factors_data.get("cashflow_stability", 0.5),
                has_high_interest_debt=factors_data.get("has_high_interest_debt", False),
            )

            return ReadinessResult(
                level=level,
                score=float(data.get("score", self._calculate_score(factors))),
                factors=factors,
                reasoning=data.get("reasoning", "Assessment based on financial metrics."),
                recommendations=data.get("recommendations", []),
                warnings=data.get("warnings", []),
            )

        except (json.JSONDecodeError, KeyError, ValueError):
            # Fallback to heuristic assessment
            return self._heuristic_assessment(metrics)

    def _heuristic_assessment(self, metrics: dict) -> ReadinessResult:
        """Fallback heuristic assessment when LLM parsing fails."""

        emergency_months = metrics["emergency_fund_months"]
        monthly_surplus = metrics["monthly_surplus"]
        savings_rate = metrics["savings_rate"]

        # Determine level based on heuristics
        if emergency_months < 1 or monthly_surplus < 0:
            level = ReadinessLevel.RED
            score = 25.0
        elif emergency_months < 3 or savings_rate < 10:
            level = ReadinessLevel.YELLOW
            score = 55.0
        else:
            level = ReadinessLevel.GREEN
            score = 80.0

        factors = ReadinessFactors(
            has_emergency_fund=emergency_months >= 1,
            emergency_fund_months=emergency_months,
            target_emergency_months=3.0,
            monthly_surplus=Decimal(str(monthly_surplus)),
            monthly_expenses=Decimal(str(metrics["monthly_expenses"])),
            current_savings=Decimal(str(metrics["current_savings"])),
            monthly_income=Decimal(str(metrics["monthly_income"])),
            cashflow_stability=0.5 if monthly_surplus > 0 else 0.3,
            has_high_interest_debt=False,
        )

        # Generate recommendations
        recommendations = []
        if emergency_months < 1:
            recommendations.append("Build an emergency fund covering at least 1 month of expenses")
        if emergency_months < 3:
            recommendations.append("Grow your emergency fund to cover 3-6 months of expenses")
        if monthly_surplus <= 0:
            recommendations.append("Focus on creating positive monthly cash flow")
        if savings_rate < 10:
            recommendations.append("Aim to save at least 10-20% of your income")

        # Generate warnings
        warnings = []
        if monthly_surplus < 0:
            warnings.append("You're currently spending more than you earn")
        if emergency_months < 1:
            warnings.append("Without an emergency fund, unexpected expenses could lead to debt")

        reasoning = self._generate_reasoning(level, factors)

        return ReadinessResult(
            level=level,
            score=score,
            factors=factors,
            reasoning=reasoning,
            recommendations=recommendations,
            warnings=warnings,
        )

    def _calculate_score(self, factors: ReadinessFactors) -> float:
        """Calculate a numerical score from readiness factors."""
        score = 0.0

        # Emergency fund (up to 40 points)
        if factors.emergency_fund_months >= 6:
            score += 40
        elif factors.emergency_fund_months >= 3:
            score += 30
        elif factors.emergency_fund_months >= 1:
            score += 15

        # Positive cash flow (up to 30 points)
        if factors.monthly_surplus > 0:
            surplus_ratio = float(factors.monthly_surplus / factors.monthly_expenses) if factors.monthly_expenses > 0 else 0
            score += min(30, surplus_ratio * 100)

        # Cashflow stability (up to 20 points)
        score += factors.cashflow_stability * 20

        # No high-interest debt bonus (10 points)
        if not factors.has_high_interest_debt:
            score += 10

        return min(100, max(0, score))

    def _generate_reasoning(self, level: ReadinessLevel, factors: ReadinessFactors) -> str:
        """Generate human-readable reasoning for the assessment."""
        parts = []

        if level == ReadinessLevel.RED:
            parts.append("Your financial situation indicates you should focus on building stability before exploring investment topics.")
        elif level == ReadinessLevel.YELLOW:
            parts.append("You're making progress on financial stability. You can explore foundational investment concepts while continuing to strengthen your finances.")
        else:
            parts.append("Your financial foundation is solid, allowing you to explore a broader range of investment education.")

        if factors.emergency_fund_months < 1:
            parts.append(f"Your current savings cover about {factors.emergency_fund_months:.1f} months of expenses—building this up should be a priority.")
        elif factors.emergency_fund_months < 3:
            parts.append(f"Your emergency fund covers about {factors.emergency_fund_months:.1f} months of expenses. Aim for 3-6 months for better security.")
        else:
            parts.append(f"Good job! Your emergency fund covers about {factors.emergency_fund_months:.1f} months of expenses.")

        return " ".join(parts)
