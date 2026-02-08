import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from packages.agents.base import AgentContext, BaseAgent
from packages.agents.prompts.spending import (
    SPENDING_ANALYSIS_SYSTEM_PROMPT,
    SPENDING_USER_PROMPT_TEMPLATE,
)
from packages.core.analyzers.spending import calculate_spend_summary
from packages.core.models.savings import (
    SavingsAnalysisResult,
    SavingsSuggestion,
    SuggestionCategory,
    SuggestionPriority,
)
from packages.core.models.spending import SpendSummary
from packages.core.models.transaction import Transaction
from packages.llm.provider import LLMProvider
from packages.observability.decorators import trace_agent
from packages.observability.tracer import OpikTracer


@dataclass
class SpendingAnalysisResult:
    """Result from the spending analysis agent."""

    summary: SpendSummary
    suggestions: list[SavingsSuggestion]
    analysis_text: str


class SpendingAnalysisAgent(BaseAgent[list[Transaction], SpendingAnalysisResult]):
    """
    Agent that analyzes spending patterns and generates savings suggestions.

    This agent:
    1. Calculates spending summary from transactions
    2. Identifies recurring charges and top spending categories
    3. Uses LLM to generate personalized savings suggestions
    """

    def __init__(self, llm: LLMProvider, tracer: OpikTracer):
        super().__init__(llm, tracer, "spending_agent")

    def get_system_prompt(self) -> str:
        return SPENDING_ANALYSIS_SYSTEM_PROMPT

    @trace_agent("spending_analysis")
    async def execute(
        self,
        input_data: list[Transaction],
        context: AgentContext,
    ) -> SpendingAnalysisResult:
        """Execute spending analysis on transactions."""

        # Step 1: Calculate spending summary
        with self.tracer.span("calculate_summary"):
            spend_summary = calculate_spend_summary(input_data)
            context.spend_summary = spend_summary

        # Step 2: Build prompt with spending data
        with self.tracer.span("build_prompt"):
            user_prompt = self._build_user_prompt(spend_summary, context)

        # Step 3: Get LLM analysis and suggestions
        with self.tracer.span("llm_analysis"):
            try:
                llm_response = await self._call_llm(user_prompt, temperature=0.7)
            except Exception as exc:
                self.tracer.log_output({
                    "llm_error": str(exc),
                    "fallback": "recurring_suggestions",
                })
                llm_response = ""

        # Step 4: Parse suggestions from LLM response (fallback if needed)
        with self.tracer.span("parse_suggestions"):
            if llm_response:
                suggestions = self._parse_suggestions(llm_response, spend_summary)
            else:
                suggestions = self._generate_fallback_suggestions(spend_summary)

        # Create savings analysis result
        total_monthly = sum(s.estimated_monthly_savings for s in suggestions)
        total_annual = sum(s.estimated_annual_savings for s in suggestions)

        savings_analysis = SavingsAnalysisResult(
            total_potential_monthly_savings=total_monthly,
            total_potential_annual_savings=total_annual,
            suggestions=suggestions,
            summary=f"Found {len(suggestions)} potential savings opportunities.",
        )
        context.savings_analysis = savings_analysis

        return SpendingAnalysisResult(
            summary=spend_summary,
            suggestions=suggestions,
            analysis_text=llm_response,
        )

    def _build_user_prompt(
        self,
        spend_summary: SpendSummary,
        context: AgentContext,
    ) -> str:
        """Build the user prompt with spending data."""

        # Format category breakdown
        category_lines = []
        for cat in spend_summary.category_breakdown[:10]:  # Top 10 categories
            category_lines.append(
                f"- {cat.category.value}: ${float(cat.total_amount):,.2f} "
                f"({cat.percentage_of_spending:.1f}%)"
            )
        category_breakdown = "\n".join(category_lines) or "No category data available"

        # Format recurring charges
        recurring_lines = []
        for rc in spend_summary.recurring_charges[:10]:  # Top 10 recurring
            recurring_lines.append(
                f"- {rc.merchant}: ${float(rc.amount):,.2f}/{rc.frequency} "
                f"(~${float(rc.estimated_annual_cost):,.2f}/year)"
            )
        recurring_charges = "\n".join(recurring_lines) or "No recurring charges detected"

        # Format top merchants
        merchant_lines = []
        for merchant, amount in spend_summary.top_merchants[:10]:
            merchant_lines.append(f"- {merchant}: ${float(amount):,.2f}")
        top_merchants = "\n".join(merchant_lines) or "No merchant data available"

        # User context
        user_income = (
            f"${float(context.user_income):,.2f}"
            if context.user_income
            else "Not provided"
        )
        user_savings = (
            f"${float(context.user_savings):,.2f}"
            if context.user_savings
            else "Not provided"
        )

        return SPENDING_USER_PROMPT_TEMPLATE.format(
            start_date=spend_summary.period_start,
            end_date=spend_summary.period_end,
            total_income=float(spend_summary.total_income),
            total_expenses=float(spend_summary.total_expenses),
            net_cashflow=float(spend_summary.net_cashflow),
            category_breakdown=category_breakdown,
            recurring_charges=recurring_charges,
            top_merchants=top_merchants,
            user_income=user_income,
            user_savings=user_savings,
            transaction_count=spend_summary.transaction_count,
        )

    def _parse_suggestions(
        self,
        llm_response: str,
        spend_summary: SpendSummary,
    ) -> list[SavingsSuggestion]:
        """Parse savings suggestions from LLM response."""

        suggestions: list[SavingsSuggestion] = []

        try:
            # Try to extract JSON from response
            response_text = llm_response.strip()

            # Handle markdown code blocks
            if "```json" in response_text:
                start = response_text.find("```json") + 7
                end = response_text.find("```", start)
                response_text = response_text[start:end].strip()
            elif "```" in response_text:
                start = response_text.find("```") + 3
                end = response_text.find("```", start)
                response_text = response_text[start:end].strip()

            data = json.loads(response_text)

            for item in data.get("suggestions", []):
                try:
                    monthly_savings = Decimal(str(item.get("estimated_monthly_savings", 0)))
                    annual_savings = monthly_savings * 12

                    # Map category string to enum
                    category_str = item.get("category", "spending_reduction")
                    try:
                        category = SuggestionCategory(category_str)
                    except ValueError:
                        category = SuggestionCategory.SPENDING_REDUCTION

                    # Map priority string to enum
                    priority_str = item.get("priority", "medium").lower()
                    try:
                        priority = SuggestionPriority(priority_str)
                    except ValueError:
                        priority = SuggestionPriority.MEDIUM

                    suggestion = SavingsSuggestion(
                        title=item.get("title", "Savings Opportunity"),
                        description=item.get("description", ""),
                        category=category,
                        estimated_monthly_savings=monthly_savings,
                        estimated_annual_savings=annual_savings,
                        priority=priority,
                        difficulty=item.get("difficulty", "medium"),
                        action_steps=item.get("action_steps", []),
                        related_merchants=item.get("related_merchants", []),
                    )
                    suggestions.append(suggestion)

                except (KeyError, ValueError, TypeError) as e:
                    continue

        except json.JSONDecodeError:
            # If JSON parsing fails, generate basic suggestions from recurring charges
            suggestions = self._generate_fallback_suggestions(spend_summary)

        return suggestions[:5]  # Return max 5 suggestions

    def _generate_fallback_suggestions(
        self,
        spend_summary: SpendSummary,
    ) -> list[SavingsSuggestion]:
        """Generate basic suggestions when LLM parsing fails."""

        suggestions: list[SavingsSuggestion] = []

        # Suggest reviewing subscriptions if there are recurring charges
        if spend_summary.recurring_charges:
            total_subscriptions = sum(
                rc.amount for rc in spend_summary.recurring_charges
                if rc.frequency == "monthly"
            )
            if total_subscriptions > 0:
                suggestions.append(SavingsSuggestion(
                    title="Review Monthly Subscriptions",
                    description=(
                        f"You have {len(spend_summary.recurring_charges)} recurring charges "
                        f"totaling approximately ${float(total_subscriptions):,.2f}/month. "
                        "Review each subscription and cancel any you don't actively use."
                    ),
                    category=SuggestionCategory.SUBSCRIPTION_CANCELLATION,
                    estimated_monthly_savings=total_subscriptions * Decimal("0.2"),  # Estimate 20% reduction
                    estimated_annual_savings=total_subscriptions * Decimal("0.2") * 12,
                    priority=SuggestionPriority.HIGH,
                    difficulty="easy",
                    action_steps=[
                        "List all recurring subscriptions",
                        "Identify subscriptions you haven't used in 30+ days",
                        "Cancel unused subscriptions",
                        "Consider downgrading premium tiers to basic",
                    ],
                    related_merchants=[rc.merchant for rc in spend_summary.recurring_charges[:5]],
                ))

        # Suggest reducing dining if it's a significant category
        for cat in spend_summary.category_breakdown:
            if cat.category.value == "dining" and cat.percentage_of_spending > 10:
                suggestions.append(SavingsSuggestion(
                    title="Reduce Dining Out Expenses",
                    description=(
                        f"Dining accounts for {cat.percentage_of_spending:.1f}% of your spending. "
                        "Cooking more meals at home could significantly reduce expenses."
                    ),
                    category=SuggestionCategory.BEHAVIORAL_CHANGE,
                    estimated_monthly_savings=cat.total_amount * Decimal("0.25"),
                    estimated_annual_savings=cat.total_amount * Decimal("0.25") * 12,
                    priority=SuggestionPriority.MEDIUM,
                    difficulty="medium",
                    action_steps=[
                        "Plan meals for the week",
                        "Prepare lunch at home instead of buying",
                        "Limit dining out to special occasions",
                        "Use meal prep to save time and money",
                    ],
                    related_merchants=[],
                ))

        return suggestions
