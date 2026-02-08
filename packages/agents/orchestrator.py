import os
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Optional

from packages.agents.base import AgentContext
from packages.agents.education_agent import InvestmentEducationAgent
from packages.agents.guard_agent import RiskEthicsGuardAgent
from packages.agents.readiness_agent import ReadinessEvaluatorAgent
from packages.agents.spending_agent import SpendingAnalysisAgent
from packages.core.models.run import AgentRun
from packages.core.models.transaction import Transaction
from packages.llm.provider import LLMProvider
from packages.observability.storage import RunStorage
from packages.observability.tracer import OpikTracer


@dataclass
class OrchestratorConfig:
    """Configuration for the agent orchestrator."""

    run_spending: bool = True
    run_readiness: bool = True
    run_education: bool = True
    skip_guard: bool = False  # Never skip in production
    save_runs: bool = True
    version_tag: str = "mvp"


@dataclass
class OrchestratorResult:
    """Complete result from orchestrator run."""

    run: AgentRun
    context: AgentContext
    success: bool
    error: Optional[str] = None


class AgentOrchestrator:
    """
    Coordinates execution of all agents in the FinUp pipeline.

    Pipeline flow:
    1. SpendingAnalysisAgent - Analyzes transactions, generates savings suggestions
    2. ReadinessEvaluatorAgent - Assesses financial readiness for investing
    3. InvestmentEducationAgent - Provides gated education content
    4. RiskEthicsGuardAgent - Final safety filter on all content
    """

    def __init__(
        self,
        llm: LLMProvider,
        tracer: Optional[OpikTracer] = None,
        config: Optional[OrchestratorConfig] = None,
        storage: Optional[RunStorage] = None,
    ):
        self.llm = llm
        self.tracer = tracer or OpikTracer()
        self.config = config or OrchestratorConfig()
        self.storage = storage or RunStorage()

        # Initialize agents
        self.spending_agent = SpendingAnalysisAgent(llm, self.tracer)
        self.readiness_agent = ReadinessEvaluatorAgent(llm, self.tracer)
        self.education_agent = InvestmentEducationAgent(llm, self.tracer)
        self.guard_agent = RiskEthicsGuardAgent(llm, self.tracer)

    async def run(
        self,
        transactions: list[Transaction],
        user_income: Optional[Decimal] = None,
        user_savings: Optional[Decimal] = None,
        user_fixed_costs: Optional[Decimal] = None,
        requested_topic: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> OrchestratorResult:
        """
        Execute the full agent pipeline.

        Args:
            transactions: List of transactions to analyze
            user_income: Optional monthly income
            user_savings: Optional current savings
            user_fixed_costs: Optional monthly fixed costs
            requested_topic: Optional specific education topic to request

        Returns:
            OrchestratorResult with run data and context
        """

        # Initialize context and run
        context = AgentContext(
            transactions=transactions,
            user_income=user_income,
            user_savings=user_savings,
            user_fixed_costs=user_fixed_costs,
            version_tag=self.config.version_tag,
        )

        run = AgentRun(
            run_type="full",
            user_id=user_id,
            model_name=self.llm.model_name,
            version_tag=self.config.version_tag,
            input_summary={
                "transaction_count": len(transactions),
                "has_income": user_income is not None,
                "has_savings": user_savings is not None,
            },
        )
        context.run_id = run.run_id

        try:
            with self.tracer.trace("finup_analysis", metadata={"run_id": run.run_id}) as trace:
                run.trace_id = self.tracer.current_trace_id

                # Log model metadata
                self.tracer.log_model_metadata(
                    provider=getattr(self.llm, 'provider_name', 'unknown'),
                    model=self.llm.model_name,
                    prompt_version=self.config.version_tag,
                )

                # Log input data to trace
                self.tracer.log_input({
                    "transaction_count": len(transactions),
                    "transactions_sample": [
                        {
                            "date": str(t.date),
                            "amount": float(t.amount),
                            "merchant": t.merchant,
                            "category": t.category.value if t.category else None,
                        }
                        for t in transactions[:10]  # First 10 transactions as sample
                    ],
                    "user_income": float(user_income) if user_income else None,
                    "user_savings": float(user_savings) if user_savings else None,
                })

                # Step 1: Spending Analysis
                if self.config.run_spending:
                    await self._run_spending_analysis(context, run)

                # Step 2: Readiness Evaluation
                if self.config.run_readiness and context.spend_summary:
                    await self._run_readiness_evaluation(context, run)

                # Step 3: Education Generation
                if self.config.run_education and context.readiness_result:
                    await self._run_education(context, run, requested_topic)

                # Step 4: Risk & Ethics Guard (always runs unless explicitly skipped)
                if not self.config.skip_guard:
                    await self._run_guard(context, run)

                # Build final response
                run.final_response = self._build_final_response(context)
                run.mark_complete()

                # Step 5: Run evaluations and log scores
                await self._run_evaluations(context, run)

                # Log comprehensive output data to trace
                self.tracer.log_output({
                    "spend_summary": run.spend_summary,
                    "savings_suggestions": run.savings_suggestions,
                    "readiness_result": run.readiness_result,
                    "education_response": run.education_response,
                    "risk_flags": run.risk_flags,
                    "evaluation_scores": run.scores,
                    "final_response": run.final_response,
                })

            # Save run if configured
            if self.config.save_runs:
                self.storage.save_run(run)

            return OrchestratorResult(
                run=run,
                context=context,
                success=True,
            )

        except Exception as e:
            run.set_error(str(e))
            if self.config.save_runs:
                self.storage.save_run(run)

            return OrchestratorResult(
                run=run,
                context=context,
                success=False,
                error=str(e),
            )

    async def _run_spending_analysis(
        self,
        context: AgentContext,
        run: AgentRun,
    ) -> None:
        """Run the spending analysis step."""

        with self.tracer.span("step_spending_analysis") as span:
            # Log span input
            span.update(input={
                "transaction_count": len(context.transactions),
                "user_income": float(context.user_income) if context.user_income else None,
            })

            result = await self.spending_agent.execute(
                context.transactions,
                context,
            )

            # Update run with results
            run.spend_summary = result.summary.model_dump()
            run.savings_suggestions = [
                s.model_dump() for s in result.suggestions
            ]

            # Log span output
            span.update(output={
                "total_income": float(result.summary.total_income),
                "total_expenses": float(result.summary.total_expenses),
                "suggestions_count": len(result.suggestions),
            })

    async def _run_readiness_evaluation(
        self,
        context: AgentContext,
        run: AgentRun,
    ) -> None:
        """Run the readiness evaluation step."""

        if not context.spend_summary:
            return

        with self.tracer.span("step_readiness_evaluation") as span:
            # Log span input
            span.update(input={
                "monthly_expenses": float(context.spend_summary.total_expenses),
                "user_savings": float(context.user_savings) if context.user_savings else None,
            })

            result = await self.readiness_agent.execute(
                context.spend_summary,
                context,
            )

            # Update run with results
            run.readiness_result = result.model_dump()

            # Log span output
            span.update(output={
                "level": result.level.value,
                "score": result.score,
                "reasoning_preview": result.reasoning[:200] if result.reasoning else None,
            })

    async def _run_education(
        self,
        context: AgentContext,
        run: AgentRun,
        requested_topic: Optional[str] = None,
    ) -> None:
        """Run the education generation step."""

        if not context.readiness_result:
            return

        with self.tracer.span("step_education") as span:
            # Log span input
            span.update(input={
                "readiness_level": context.readiness_result.level.value,
                "requested_topic": requested_topic,
            })

            result = await self.education_agent.execute(
                context.readiness_result,
                context,
                requested_topic=requested_topic,
            )

            # Update run with results
            run.education_response = result.model_dump()

            # Log span output
            span.update(output={
                "modules_count": len(result.available_modules),
                "blocked_topics": [t.value for t in result.blocked_topics[:5]],
            })

    async def _run_guard(
        self,
        context: AgentContext,
        run: AgentRun,
    ) -> None:
        """Run the risk/ethics guard step."""

        with self.tracer.span("step_guard") as span:
            # Log span input
            span.update(input={
                "has_suggestions": run.savings_suggestions is not None,
                "has_readiness": run.readiness_result is not None,
            })

            run = await self.guard_agent.filter_run(run)

            # Log span output
            span.update(output={
                "risk_flags_count": len(run.risk_flags) if run.risk_flags else 0,
                "risk_flags": run.risk_flags[:5] if run.risk_flags else [],
            })

    async def _run_evaluations(
        self,
        context: AgentContext,
        run: AgentRun,
    ) -> None:
        """Run evaluations and log scores to Opik."""
        from packages.observability.evaluators import (
            ClarityEvaluator,
            SafetyEvaluator,
            ReadinessComplianceEvaluator,
        )

        with self.tracer.span("step_evaluation") as span:
            scores = {}

            # Evaluate final response clarity (async)
            if run.final_response:
                clarity_eval = ClarityEvaluator()
                scores["clarity"] = await clarity_eval.evaluate(run.final_response)

            # Evaluate safety (sync - returns tuple)
            safety_eval = SafetyEvaluator()
            safety_score, _ = safety_eval.evaluate(run.final_response or "")
            scores["safety"] = safety_score

            # Evaluate actionability (heuristic based on suggestions)
            if run.savings_suggestions:
                # Check if suggestions have action steps
                suggestions_with_steps = sum(
                    1 for s in run.savings_suggestions
                    if s.get("action_steps") and len(s["action_steps"]) >= 2
                )
                actionability = min(5.0, (suggestions_with_steps / len(run.savings_suggestions)) * 5)
                scores["actionability"] = actionability
            else:
                scores["actionability"] = 0.0

            # Evaluate readiness compliance (sync - returns tuple)
            if context.readiness_result and context.education_response:
                compliance_eval = ReadinessComplianceEvaluator()
                passed, _ = compliance_eval.evaluate(
                    context.readiness_result,
                    context.education_response,
                )
                # Convert boolean to 0-5 scale (5 = passed, 0 = failed)
                scores["readiness_compliance"] = 5.0 if passed else 0.0

            # Store scores in run
            run.scores = scores

            # Log scores to Opik
            self.tracer.log_evaluation_scores(scores)

            # Log span output
            span.update(output={"evaluation_scores": scores})

    def _build_final_response(self, context: AgentContext) -> str:
        """Build a final formatted response from all results."""

        parts = []

        # Spending summary
        if context.spend_summary:
            summary = context.spend_summary
            parts.append(f"""## Spending Analysis

**Period:** {summary.period_start} to {summary.period_end}
**Total Income:** ${float(summary.total_income):,.2f}
**Total Expenses:** ${float(summary.total_expenses):,.2f}
**Net Cash Flow:** ${float(summary.net_cashflow):,.2f}

### Top Spending Categories
""")
            for cat in summary.category_breakdown[:5]:
                parts.append(f"- {cat.category.value.title()}: ${float(cat.total_amount):,.2f} ({cat.percentage_of_spending:.1f}%)")

            parts.append("")

        # Savings suggestions
        if context.savings_analysis and context.savings_analysis.suggestions:
            parts.append("\n## Savings Opportunities\n")
            for i, suggestion in enumerate(context.savings_analysis.suggestions[:5], 1):
                parts.append(f"""### {i}. {suggestion.title}

{suggestion.description}

**Estimated Monthly Savings:** ${float(suggestion.estimated_monthly_savings):,.2f}
**Priority:** {suggestion.priority.value.title()}
**Difficulty:** {suggestion.difficulty.title()}

**Action Steps:**""")
                for step in suggestion.action_steps:
                    parts.append(f"- {step}")
                parts.append("")

        # Readiness assessment
        if context.readiness_result:
            readiness = context.readiness_result
            level_emoji = {"red": "🔴", "yellow": "🟡", "green": "🟢"}[readiness.level.value]

            parts.append(f"""\n## Financial Readiness Assessment

**Status:** {level_emoji} {readiness.level.value.upper()}
**Score:** {readiness.score:.0f}/100

{readiness.reasoning}
""")
            if readiness.recommendations:
                parts.append("### Recommendations")
                for rec in readiness.recommendations:
                    parts.append(f"- {rec}")

            if readiness.warnings:
                parts.append("\n### Warnings")
                for warning in readiness.warnings:
                    parts.append(f"- ⚠️ {warning}")

        # Education modules
        if context.education_response and context.education_response.available_modules:
            parts.append("\n## Learning Modules Available\n")
            for module in context.education_response.available_modules[:3]:
                parts.append(f"### {module.title}\n")
                parts.append(module.content[:500] + "..." if len(module.content) > 500 else module.content)
                parts.append("")

        return "\n".join(parts)

    async def run_spending_only(
        self,
        transactions: list[Transaction],
        user_income: Optional[Decimal] = None,
    ) -> OrchestratorResult:
        """Run only spending analysis."""

        config = OrchestratorConfig(
            run_spending=True,
            run_readiness=False,
            run_education=False,
            skip_guard=True,
        )

        original_config = self.config
        self.config = config

        try:
            return await self.run(transactions, user_income=user_income)
        finally:
            self.config = original_config

    async def run_readiness_only(
        self,
        transactions: list[Transaction],
        user_income: Decimal,
        user_savings: Decimal,
    ) -> OrchestratorResult:
        """Run spending analysis and readiness evaluation."""

        config = OrchestratorConfig(
            run_spending=True,
            run_readiness=True,
            run_education=False,
            skip_guard=True,
        )

        original_config = self.config
        self.config = config

        try:
            return await self.run(
                transactions,
                user_income=user_income,
                user_savings=user_savings,
            )
        finally:
            self.config = original_config
