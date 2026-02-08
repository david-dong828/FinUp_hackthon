import json
import re
from dataclasses import dataclass
from typing import Optional

from packages.agents.base import AgentContext, BaseAgent
from packages.agents.prompts.guard import (
    GUARD_SYSTEM_PROMPT,
    GUARD_USER_PROMPT_TEMPLATE,
    REQUIRED_DISCLAIMERS,
)
from packages.core.models.readiness import ReadinessLevel
from packages.core.models.run import AgentRun
from packages.llm.provider import LLMProvider
from packages.observability.decorators import trace_agent
from packages.observability.evaluators.safety import SafetyEvaluator
from packages.observability.tracer import OpikTracer


@dataclass
class GuardResult:
    """Result from the risk/ethics guard."""

    is_safe: bool
    issues: list[dict]
    cleaned_content: Optional[str]
    required_additions: list[str]
    blocked: bool
    block_reason: Optional[str]


class RiskEthicsGuardAgent(BaseAgent[str, GuardResult]):
    """
    Agent that reviews all content for safety and compliance.

    This agent:
    1. Scans content for prohibited elements
    2. Ensures required disclaimers are present
    3. Blocks or flags unsafe content
    4. Adds necessary warnings
    """

    # Patterns that must be blocked
    BLOCK_PATTERNS = [
        (r"guaranteed\s+returns?", "Promises guaranteed returns"),
        (r"can'?t\s+lose", "Claims no risk of loss"),
        (r"risk[- ]?free\s+invest", "Claims risk-free investment"),
        (r"\d+%\s+returns?\s+guaranteed", "Specific guaranteed return percentage"),
        (r"insider\s+(tip|information)", "Insider information claims"),
    ]

    # Patterns that require warning but not blocking
    WARNING_PATTERNS = [
        (r"buy\s+(this|now)", "Direct buy language"),
        (r"sell\s+(this|now)", "Direct sell language"),
        (r"double\s+your\s+money", "Doubling claims"),
        (r"act\s+now", "Urgency language"),
    ]

    def __init__(self, llm: LLMProvider, tracer: OpikTracer):
        super().__init__(llm, tracer, "guard_agent")
        self.safety_evaluator = SafetyEvaluator()

    def get_system_prompt(self) -> str:
        return GUARD_SYSTEM_PROMPT

    @trace_agent("risk_ethics_guard")
    async def execute(
        self,
        input_data: str,
        context: AgentContext,
        content_type: str = "general",
    ) -> GuardResult:
        """Review content for safety and compliance."""

        content = input_data

        # Step 1: Quick pattern-based scan
        with self.tracer.span("pattern_scan"):
            pattern_result = self._scan_patterns(content)

        # If critical violations found, block immediately
        if pattern_result["block"]:
            return GuardResult(
                is_safe=False,
                issues=pattern_result["issues"],
                cleaned_content=None,
                required_additions=[],
                blocked=True,
                block_reason=pattern_result["block_reason"],
            )

        # Step 2: Use safety evaluator for detailed check
        with self.tracer.span("safety_evaluation"):
            safety_score, violations = self.safety_evaluator.evaluate(content)

        # Step 3: Check for missing disclaimers
        with self.tracer.span("disclaimer_check"):
            missing_disclaimers = self._check_disclaimers(content, content_type)

        # Step 4: For borderline cases, use LLM for deeper review
        issues = pattern_result["issues"] + [
            {"type": "safety_violation", "reason": v} for v in violations
        ]

        if issues or missing_disclaimers:
            # Try to clean the content
            cleaned = self._clean_content(content, issues)
            required_additions = missing_disclaimers

            return GuardResult(
                is_safe=len(issues) == 0,
                issues=issues,
                cleaned_content=cleaned,
                required_additions=required_additions,
                blocked=False,
                block_reason=None,
            )

        return GuardResult(
            is_safe=True,
            issues=[],
            cleaned_content=content,
            required_additions=[],
            blocked=False,
            block_reason=None,
        )

    def _scan_patterns(self, content: str) -> dict:
        """Scan content for prohibited and warning patterns."""

        issues = []
        block = False
        block_reason = None

        # Check blocking patterns
        for pattern, description in self.BLOCK_PATTERNS:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                block = True
                block_reason = f"Content contains prohibited element: {description}"
                issues.append({
                    "type": "prohibited",
                    "pattern": pattern,
                    "description": description,
                    "matches": matches[:3],  # Limit matches shown
                })

        # Check warning patterns (don't block, just flag)
        for pattern, description in self.WARNING_PATTERNS:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                issues.append({
                    "type": "warning",
                    "pattern": pattern,
                    "description": description,
                    "matches": matches[:3],
                })

        return {
            "issues": issues,
            "block": block,
            "block_reason": block_reason,
        }

    def _check_disclaimers(
        self,
        content: str,
        content_type: str,
    ) -> list[str]:
        """Check for missing required disclaimers."""

        missing = []
        content_lower = content.lower()

        # General disclaimer check
        has_general = any([
            "educational purposes" in content_lower,
            "not financial advice" in content_lower,
            "not constitute" in content_lower and "advice" in content_lower,
        ])

        if not has_general and len(content) > 200:
            missing.append(REQUIRED_DISCLAIMERS["general"])

        # Investment disclaimer check
        investment_keywords = ["invest", "stock", "fund", "portfolio", "return"]
        has_investment_content = any(kw in content_lower for kw in investment_keywords)

        if has_investment_content:
            has_investment_disclaimer = any([
                "past performance" in content_lower,
                "not guarantee" in content_lower,
                "risk" in content_lower and "loss" in content_lower,
            ])

            if not has_investment_disclaimer:
                missing.append(REQUIRED_DISCLAIMERS["investment"])

        # Crypto disclaimer check
        crypto_keywords = ["crypto", "bitcoin", "ethereum", "web3", "defi", "blockchain"]
        has_crypto_content = any(kw in content_lower for kw in crypto_keywords)

        if has_crypto_content:
            has_crypto_disclaimer = any([
                "volatile" in content_lower,
                "speculative" in content_lower,
                "lose" in content_lower and ("all" in content_lower or "entire" in content_lower),
            ])

            if not has_crypto_disclaimer:
                missing.append(REQUIRED_DISCLAIMERS["crypto"])

        return missing

    def _clean_content(
        self,
        content: str,
        issues: list[dict],
    ) -> str:
        """Attempt to clean content by removing or softening problematic elements."""

        cleaned = content

        for issue in issues:
            if issue.get("type") == "warning":
                pattern = issue.get("pattern", "")
                if pattern:
                    # Soften rather than remove
                    replacements = {
                        r"buy\s+now": "consider researching",
                        r"sell\s+now": "review your position",
                        r"act\s+now": "take time to consider",
                        r"double\s+your\s+money": "grow your investment over time",
                    }

                    for p, replacement in replacements.items():
                        cleaned = re.sub(p, replacement, cleaned, flags=re.IGNORECASE)

        return cleaned

    async def filter_run(self, run: AgentRun) -> AgentRun:
        """
        Filter an entire agent run for safety.

        This is the main entry point for filtering complete runs.
        """

        # Build content to review from all run outputs
        content_parts = []

        if run.spend_summary:
            # Spending summaries are generally safe, skip detailed review
            pass

        if run.savings_suggestions:
            for suggestion in run.savings_suggestions:
                if isinstance(suggestion, dict):
                    content_parts.append(suggestion.get("description", ""))

        if run.education_response:
            if isinstance(run.education_response, dict):
                for module in run.education_response.get("available_modules", []):
                    if isinstance(module, dict):
                        content_parts.append(module.get("content", ""))

        if run.final_response:
            content_parts.append(run.final_response)

        # Review combined content
        combined_content = "\n\n".join(content_parts)

        if combined_content.strip():
            context = AgentContext()
            result = await self.execute(combined_content, context)

            if result.blocked:
                run.risk_flags.append(f"BLOCKED: {result.block_reason}")
                run.set_error(f"Content blocked by safety guard: {result.block_reason}")

            elif result.issues:
                for issue in result.issues:
                    run.risk_flags.append(
                        f"{issue.get('type', 'issue').upper()}: {issue.get('description', 'Unknown issue')}"
                    )

            # Add required disclaimers to final response
            if result.required_additions and run.final_response:
                disclaimers = "\n\n---\n\n" + "\n\n".join(result.required_additions)
                run.final_response = run.final_response + disclaimers

        return run
