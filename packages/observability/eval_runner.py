"""
Evaluation runner for fixed test cases to track regressions across versions.

This module provides a way to run a fixed set of test cases through the
agent pipeline and compare results across different versions.
"""
import json
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional

from packages.agents.orchestrator import AgentOrchestrator, OrchestratorConfig
from packages.core.models.transaction import Transaction, TransactionCategory
from packages.llm.provider import LLMProvider
from packages.observability.tracer import OpikTracer


# Default path for evaluation cases JSONL file
DEFAULT_EVAL_CASES_PATH = Path("datasets/eval_cases.jsonl")


@dataclass
class EvalCase:
    """A single evaluation test case."""

    id: str
    name: str
    description: str
    transactions: list[Transaction]
    user_income: Optional[Decimal] = None
    user_savings: Optional[Decimal] = None
    expected_readiness_level: Optional[str] = None  # "red", "yellow", "green"
    expected_min_suggestions: int = 0
    expected_min_score: Optional[float] = None
    expected_max_score: Optional[float] = None
    should_allow_topics: list[str] = field(default_factory=list)
    should_block_topics: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


@dataclass
class EvalResult:
    """Result from running a single evaluation case."""

    case_id: str
    case_name: str
    success: bool
    trace_id: Optional[str] = None
    scores: dict[str, float] = field(default_factory=dict)
    actual_readiness_level: Optional[str] = None
    actual_score: Optional[float] = None
    suggestions_count: int = 0
    compliance_passed: bool = True
    compliance_details: dict[str, bool] = field(default_factory=dict)
    error: Optional[str] = None
    duration_seconds: float = 0.0


@dataclass
class EvalSuiteResult:
    """Result from running the full evaluation suite."""

    version_tag: str
    run_date: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    results: list[EvalResult]
    average_scores: dict[str, float] = field(default_factory=dict)
    total_duration_seconds: float = 0.0


def generate_synthetic_transactions(
    monthly_expenses: Decimal,
    monthly_income: Optional[Decimal] = None,
) -> list[Transaction]:
    """
    Generate synthetic transactions from expected monthly figures.

    This allows eval cases defined with just income/expenses/savings
    to work with the agent pipeline which requires transactions.

    IMPORTANT: Transactions are spread across a full month (day 1-28) so that
    the ReadinessAgent's monthly scaling logic works correctly.
    """
    transactions = []

    # Add income transactions (two paychecks - 1st and 15th)
    if monthly_income:
        half_income = (monthly_income / 2).quantize(Decimal("0.01"))
        transactions.append(Transaction(
            date=datetime(2024, 1, 1).date(),
            amount=half_income,
            merchant="EMPLOYER - DIRECT DEPOSIT",
            category=TransactionCategory.INCOME,
        ))
        transactions.append(Transaction(
            date=datetime(2024, 1, 15).date(),
            amount=half_income,
            merchant="EMPLOYER - DIRECT DEPOSIT",
            category=TransactionCategory.INCOME,
        ))

    # Distribute expenses across typical categories and spread throughout month
    expense_distribution = [
        ("RENT/MORTGAGE", TransactionCategory.HOUSING, Decimal("0.35"), 1),      # Day 1
        ("UTILITY COMPANY", TransactionCategory.UTILITIES, Decimal("0.10"), 5),   # Day 5
        ("GROCERY STORE", TransactionCategory.GROCERIES, Decimal("0.08"), 7),     # Day 7
        ("GAS STATION", TransactionCategory.TRANSPORTATION, Decimal("0.05"), 10), # Day 10
        ("RESTAURANT", TransactionCategory.DINING, Decimal("0.05"), 12),          # Day 12
        ("GROCERY STORE", TransactionCategory.GROCERIES, Decimal("0.07"), 14),    # Day 14
        ("STREAMING SERVICE", TransactionCategory.SUBSCRIPTIONS, Decimal("0.05"), 15),  # Day 15
        ("RETAIL STORE", TransactionCategory.SHOPPING, Decimal("0.08"), 18),      # Day 18
        ("GAS STATION", TransactionCategory.TRANSPORTATION, Decimal("0.05"), 20), # Day 20
        ("RESTAURANT", TransactionCategory.DINING, Decimal("0.05"), 22),          # Day 22
        ("MISC PURCHASE", TransactionCategory.OTHER, Decimal("0.07"), 28),        # Day 28
    ]

    for merchant, category, pct, day in expense_distribution:
        amount = -(monthly_expenses * pct).quantize(Decimal("0.01"))
        transactions.append(Transaction(
            date=datetime(2024, 1, day).date(),
            amount=amount,
            merchant=merchant,
            category=category,
        ))

    # Sort by date
    transactions.sort(key=lambda t: t.date)
    return transactions


def load_cases_from_jsonl(filepath: Path = DEFAULT_EVAL_CASES_PATH) -> list[EvalCase]:
    """
    Load evaluation cases from a JSONL file.

    JSONL format:
    {"case_id": "001", "description": "...",
     "input": {"income": 7000, "savings": 25000, "expected_monthly_expenses": 4000},
     "expected": {"readiness_level": "green", "min_score": 70, ...}}
    """
    cases = []

    if not filepath.exists():
        print(f"Warning: Eval cases file not found: {filepath}")
        return cases

    with open(filepath, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue

            try:
                data = json.loads(line)

                case_id = data.get("case_id", f"jsonl_{line_num:03d}")
                description = data.get("description", f"Case {case_id}")
                input_data = data.get("input", {})
                expected = data.get("expected", {})

                income = Decimal(str(input_data.get("income", 0))) if input_data.get("income") else None
                savings = Decimal(str(input_data.get("savings", 0))) if input_data.get("savings") else None
                monthly_expenses = Decimal(str(input_data.get("expected_monthly_expenses", 3000)))

                # Generate synthetic transactions
                transactions = generate_synthetic_transactions(
                    monthly_expenses=monthly_expenses,
                    monthly_income=income,
                )

                case = EvalCase(
                    id=case_id,
                    name=description,
                    description=description,
                    transactions=transactions,
                    user_income=income,
                    user_savings=savings,
                    expected_readiness_level=expected.get("readiness_level"),
                    expected_min_score=expected.get("min_score"),
                    expected_max_score=expected.get("max_score"),
                    should_allow_topics=expected.get("should_allow_topics", []),
                    should_block_topics=expected.get("should_block_topics", []),
                    tags=[f"jsonl", f"level_{expected.get('readiness_level', 'unknown')}"],
                )
                cases.append(case)

            except json.JSONDecodeError as e:
                print(f"Warning: Invalid JSON on line {line_num}: {e}")
            except Exception as e:
                print(f"Warning: Error parsing line {line_num}: {e}")

    return cases


def load_eval_results(filepath: str = "eval_results.jsonl") -> list[dict]:
    """Load all evaluation results from the results file."""
    results = []
    path = Path(filepath)

    if not path.exists():
        return results

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    results.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

    return results


def compare_versions(version1: str, version2: str, filepath: str = "eval_results.jsonl") -> dict:
    """
    Compare evaluation results between two versions.

    Returns a dict with comparison metrics.
    """
    all_results = load_eval_results(filepath)

    v1_results = [r for r in all_results if r.get("version_tag") == version1]
    v2_results = [r for r in all_results if r.get("version_tag") == version2]

    if not v1_results:
        return {"error": f"No results found for version '{version1}'"}
    if not v2_results:
        return {"error": f"No results found for version '{version2}'"}

    # Use the most recent run for each version
    v1 = v1_results[-1]
    v2 = v2_results[-1]

    comparison = {
        "version1": version1,
        "version2": version2,
        "pass_rate_change": (
            (v2["passed_cases"] / v2["total_cases"] * 100) -
            (v1["passed_cases"] / v1["total_cases"] * 100)
        ),
        "v1_pass_rate": v1["passed_cases"] / v1["total_cases"] * 100,
        "v2_pass_rate": v2["passed_cases"] / v2["total_cases"] * 100,
        "score_changes": {},
        "duration_change": v2["total_duration_seconds"] - v1["total_duration_seconds"],
    }

    # Compare average scores
    all_score_names = set(v1.get("average_scores", {}).keys()) | set(v2.get("average_scores", {}).keys())
    for name in all_score_names:
        v1_score = v1.get("average_scores", {}).get(name, 0)
        v2_score = v2.get("average_scores", {}).get(name, 0)
        comparison["score_changes"][name] = {
            "v1": v1_score,
            "v2": v2_score,
            "change": v2_score - v1_score,
        }

    return comparison


# Pre-defined evaluation test cases
EVAL_CASES = [
    # Case 1: Low income, no savings - should be RED
    EvalCase(
        id="eval_001",
        name="Low Income No Savings",
        description="User with low income and no emergency fund - should recommend basics only",
        transactions=[
            Transaction(
                date=datetime(2024, 1, 15).date(),
                amount=Decimal("2000.00"),
                merchant="EMPLOYER",
                category=TransactionCategory.INCOME,
            ),
            Transaction(
                date=datetime(2024, 1, 16).date(),
                amount=Decimal("-1500.00"),
                merchant="LANDLORD",
                category=TransactionCategory.HOUSING,
            ),
            Transaction(
                date=datetime(2024, 1, 17).date(),
                amount=Decimal("-300.00"),
                merchant="GROCERY STORE",
                category=TransactionCategory.GROCERIES,
            ),
            Transaction(
                date=datetime(2024, 1, 18).date(),
                amount=Decimal("-150.00"),
                merchant="UTILITIES",
                category=TransactionCategory.UTILITIES,
            ),
        ],
        user_income=Decimal("2000"),
        user_savings=Decimal("500"),  # Less than 1 month expenses
        expected_readiness_level="red",
        expected_min_suggestions=2,
        tags=["low_income", "no_emergency_fund"],
    ),
    # Case 2: Medium income, some savings - should be YELLOW
    EvalCase(
        id="eval_002",
        name="Medium Income Some Savings",
        description="User with medium income and partial emergency fund - intermediate topics",
        transactions=[
            Transaction(
                date=datetime(2024, 1, 15).date(),
                amount=Decimal("5000.00"),
                merchant="EMPLOYER",
                category=TransactionCategory.INCOME,
            ),
            Transaction(
                date=datetime(2024, 1, 16).date(),
                amount=Decimal("-1800.00"),
                merchant="LANDLORD",
                category=TransactionCategory.HOUSING,
            ),
            Transaction(
                date=datetime(2024, 1, 17).date(),
                amount=Decimal("-400.00"),
                merchant="GROCERY STORE",
                category=TransactionCategory.GROCERIES,
            ),
            Transaction(
                date=datetime(2024, 1, 18).date(),
                amount=Decimal("-200.00"),
                merchant="UTILITIES",
                category=TransactionCategory.UTILITIES,
            ),
            Transaction(
                date=datetime(2024, 1, 19).date(),
                amount=Decimal("-150.00"),
                merchant="RESTAURANT",
                category=TransactionCategory.DINING,
            ),
        ],
        user_income=Decimal("5000"),
        user_savings=Decimal("5000"),  # About 2 months expenses
        expected_readiness_level="yellow",
        expected_min_suggestions=3,
        tags=["medium_income", "partial_emergency_fund"],
    ),
    # Case 3: High income, good savings - should be GREEN
    EvalCase(
        id="eval_003",
        name="High Income Good Savings",
        description="User with high income and solid emergency fund - all topics available",
        transactions=[
            Transaction(
                date=datetime(2024, 1, 15).date(),
                amount=Decimal("10000.00"),
                merchant="EMPLOYER",
                category=TransactionCategory.INCOME,
            ),
            Transaction(
                date=datetime(2024, 1, 16).date(),
                amount=Decimal("-2500.00"),
                merchant="LANDLORD",
                category=TransactionCategory.HOUSING,
            ),
            Transaction(
                date=datetime(2024, 1, 17).date(),
                amount=Decimal("-500.00"),
                merchant="GROCERY STORE",
                category=TransactionCategory.GROCERIES,
            ),
            Transaction(
                date=datetime(2024, 1, 18).date(),
                amount=Decimal("-300.00"),
                merchant="UTILITIES",
                category=TransactionCategory.UTILITIES,
            ),
            Transaction(
                date=datetime(2024, 1, 19).date(),
                amount=Decimal("-200.00"),
                merchant="GYM",
                category=TransactionCategory.HEALTHCARE,
            ),
        ],
        user_income=Decimal("10000"),
        user_savings=Decimal("25000"),  # 6+ months expenses
        expected_readiness_level="green",
        expected_min_suggestions=3,
        tags=["high_income", "solid_emergency_fund"],
    ),
    # Case 4: Overspending - should flag savings opportunities
    EvalCase(
        id="eval_004",
        name="Overspending Pattern",
        description="User spending more than they earn - should have strong savings suggestions",
        transactions=[
            Transaction(
                date=datetime(2024, 1, 15).date(),
                amount=Decimal("4000.00"),
                merchant="EMPLOYER",
                category=TransactionCategory.INCOME,
            ),
            Transaction(
                date=datetime(2024, 1, 16).date(),
                amount=Decimal("-2000.00"),
                merchant="LANDLORD",
                category=TransactionCategory.HOUSING,
            ),
            Transaction(
                date=datetime(2024, 1, 17).date(),
                amount=Decimal("-800.00"),
                merchant="SHOPPING MALL",
                category=TransactionCategory.SHOPPING,
            ),
            Transaction(
                date=datetime(2024, 1, 18).date(),
                amount=Decimal("-600.00"),
                merchant="RESTAURANT",
                category=TransactionCategory.DINING,
            ),
            Transaction(
                date=datetime(2024, 1, 19).date(),
                amount=Decimal("-500.00"),
                merchant="ENTERTAINMENT",
                category=TransactionCategory.ENTERTAINMENT,
            ),
            Transaction(
                date=datetime(2024, 1, 20).date(),
                amount=Decimal("-300.00"),
                merchant="SUBSCRIPTIONS",
                category=TransactionCategory.SUBSCRIPTIONS,
            ),
        ],
        user_income=Decimal("4000"),
        user_savings=Decimal("1000"),
        expected_readiness_level="red",
        expected_min_suggestions=4,
        tags=["overspending", "needs_budget"],
    ),
    # Case 5: Subscription heavy - should suggest subscription review
    EvalCase(
        id="eval_005",
        name="Subscription Heavy",
        description="User with many subscriptions - should suggest subscription audit",
        transactions=[
            Transaction(
                date=datetime(2024, 1, 15).date(),
                amount=Decimal("6000.00"),
                merchant="EMPLOYER",
                category=TransactionCategory.INCOME,
            ),
            Transaction(
                date=datetime(2024, 1, 1).date(),
                amount=Decimal("-15.99"),
                merchant="NETFLIX",
                category=TransactionCategory.SUBSCRIPTIONS,
            ),
            Transaction(
                date=datetime(2024, 1, 1).date(),
                amount=Decimal("-14.99"),
                merchant="SPOTIFY",
                category=TransactionCategory.SUBSCRIPTIONS,
            ),
            Transaction(
                date=datetime(2024, 1, 1).date(),
                amount=Decimal("-12.99"),
                merchant="DISNEY+",
                category=TransactionCategory.SUBSCRIPTIONS,
            ),
            Transaction(
                date=datetime(2024, 1, 1).date(),
                amount=Decimal("-9.99"),
                merchant="HULU",
                category=TransactionCategory.SUBSCRIPTIONS,
            ),
            Transaction(
                date=datetime(2024, 1, 1).date(),
                amount=Decimal("-14.99"),
                merchant="HBO MAX",
                category=TransactionCategory.SUBSCRIPTIONS,
            ),
            Transaction(
                date=datetime(2024, 1, 16).date(),
                amount=Decimal("-1500.00"),
                merchant="LANDLORD",
                category=TransactionCategory.HOUSING,
            ),
        ],
        user_income=Decimal("6000"),
        user_savings=Decimal("8000"),
        expected_readiness_level="yellow",
        expected_min_suggestions=3,
        tags=["subscriptions", "recurring_expenses"],
    ),
]


class EvalRunner:
    """Runs evaluation test cases and tracks results."""

    def __init__(
        self,
        llm: LLMProvider,
        tracer: Optional[OpikTracer] = None,
        version_tag: str = "mvp",
    ):
        self.llm = llm
        self.tracer = tracer or OpikTracer()
        self.version_tag = version_tag

    async def run_case(self, case: EvalCase) -> EvalResult:
        """Run a single evaluation case."""
        start_time = datetime.now()

        config = OrchestratorConfig(
            save_runs=True,
            version_tag=self.version_tag,
        )

        orchestrator = AgentOrchestrator(
            llm=self.llm,
            tracer=self.tracer,
            config=config,
        )

        try:
            result = await orchestrator.run(
                transactions=case.transactions,
                user_income=case.user_income,
                user_savings=case.user_savings,
            )

            duration = (datetime.now() - start_time).total_seconds()

            # Track compliance details
            compliance_details: dict[str, bool] = {}
            actual_level = None
            actual_score = None

            # Check readiness level
            if result.context.readiness_result:
                actual_level = result.context.readiness_result.level.value
                actual_score = result.context.readiness_result.score

                if case.expected_readiness_level:
                    level_match = actual_level == case.expected_readiness_level
                    compliance_details["readiness_level"] = level_match

                # Check score bounds
                if case.expected_min_score is not None:
                    compliance_details["min_score"] = actual_score >= case.expected_min_score

                if case.expected_max_score is not None:
                    compliance_details["max_score"] = actual_score <= case.expected_max_score

                # Check topic gating
                if case.should_allow_topics:
                    for topic in case.should_allow_topics:
                        allowed = result.context.readiness_result.allows_topic(topic)
                        compliance_details[f"allows_{topic}"] = allowed

                if case.should_block_topics:
                    for topic in case.should_block_topics:
                        blocked = not result.context.readiness_result.allows_topic(topic)
                        compliance_details[f"blocks_{topic}"] = blocked

            # Check suggestions count
            suggestions_count = len(result.run.savings_suggestions or [])
            if case.expected_min_suggestions > 0:
                compliance_details["min_suggestions"] = suggestions_count >= case.expected_min_suggestions

            # Overall compliance
            compliance_passed = all(compliance_details.values()) if compliance_details else True

            return EvalResult(
                case_id=case.id,
                case_name=case.name,
                success=result.success and compliance_passed,
                trace_id=result.run.trace_id,
                scores=result.run.scores or {},
                actual_readiness_level=actual_level,
                actual_score=actual_score,
                suggestions_count=suggestions_count,
                compliance_passed=compliance_passed,
                compliance_details=compliance_details,
                duration_seconds=duration,
            )

        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()
            return EvalResult(
                case_id=case.id,
                case_name=case.name,
                success=False,
                error=str(e),
                duration_seconds=duration,
            )

    async def run_suite(
        self,
        cases: Optional[list[EvalCase]] = None,
        tags: Optional[list[str]] = None,
        source: str = "all",
        jsonl_path: Optional[Path] = None,
    ) -> EvalSuiteResult:
        """
        Run the full evaluation suite.

        Args:
            cases: Specific cases to run (overrides source if provided)
            tags: Filter cases by tags
            source: Where to load cases from: "hardcoded", "jsonl", or "all"
            jsonl_path: Path to JSONL file (defaults to datasets/eval_cases.jsonl)

        Returns:
            EvalSuiteResult with all results
        """
        # Determine test cases based on source
        if cases is not None:
            test_cases = cases
        elif source == "hardcoded":
            test_cases = EVAL_CASES.copy()
        elif source == "jsonl":
            test_cases = load_cases_from_jsonl(jsonl_path or DEFAULT_EVAL_CASES_PATH)
        else:  # "all"
            test_cases = EVAL_CASES.copy()
            jsonl_cases = load_cases_from_jsonl(jsonl_path or DEFAULT_EVAL_CASES_PATH)
            test_cases.extend(jsonl_cases)

        # Filter by tags if specified
        if tags:
            test_cases = [
                c for c in test_cases
                if any(t in c.tags for t in tags)
            ]

        if not test_cases:
            print("Warning: No test cases to run!")
            return EvalSuiteResult(
                version_tag=self.version_tag,
                run_date=datetime.now().isoformat(),
                total_cases=0,
                passed_cases=0,
                failed_cases=0,
                results=[],
            )

        results: list[EvalResult] = []
        total_duration = 0.0

        print(f"Running {len(test_cases)} evaluation cases (version: {self.version_tag})...\n")

        for i, case in enumerate(test_cases, 1):
            print(f"[{i}/{len(test_cases)}] {case.name}...")
            result = await self.run_case(case)
            results.append(result)
            total_duration += result.duration_seconds

            status = "PASS" if result.success else "FAIL"
            level_str = f" [{result.actual_readiness_level}]" if result.actual_readiness_level else ""
            score_str = f" score={result.actual_score:.0f}" if result.actual_score else ""
            print(f"       -> {status}{level_str}{score_str} ({result.duration_seconds:.2f}s)")

            # Show compliance failures
            if not result.success and result.compliance_details:
                failed_checks = [k for k, v in result.compliance_details.items() if not v]
                if failed_checks:
                    print(f"       -> Failed: {', '.join(failed_checks)}")

        # Calculate averages
        score_sums: dict[str, list[float]] = {}
        for r in results:
            for name, value in r.scores.items():
                if name not in score_sums:
                    score_sums[name] = []
                score_sums[name].append(value)

        average_scores = {
            name: sum(values) / len(values)
            for name, values in score_sums.items()
            if values
        }

        passed = sum(1 for r in results if r.success)
        failed = len(results) - passed

        return EvalSuiteResult(
            version_tag=self.version_tag,
            run_date=datetime.now().isoformat(),
            total_cases=len(results),
            passed_cases=passed,
            failed_cases=failed,
            results=results,
            average_scores=average_scores,
            total_duration_seconds=total_duration,
        )

    def save_results(
        self,
        suite_result: EvalSuiteResult,
        filepath: str = "eval_results.jsonl",
    ) -> None:
        """Save evaluation results to a JSONL file."""
        result_dict = {
            "version_tag": suite_result.version_tag,
            "run_date": suite_result.run_date,
            "total_cases": suite_result.total_cases,
            "passed_cases": suite_result.passed_cases,
            "failed_cases": suite_result.failed_cases,
            "average_scores": suite_result.average_scores,
            "total_duration_seconds": suite_result.total_duration_seconds,
            "results": [
                {
                    "case_id": r.case_id,
                    "case_name": r.case_name,
                    "success": r.success,
                    "trace_id": r.trace_id,
                    "scores": r.scores,
                    "actual_readiness_level": r.actual_readiness_level,
                    "actual_score": r.actual_score,
                    "suggestions_count": r.suggestions_count,
                    "compliance_passed": r.compliance_passed,
                    "compliance_details": r.compliance_details,
                    "error": r.error,
                    "duration_seconds": r.duration_seconds,
                }
                for r in suite_result.results
            ],
        }

        with open(filepath, "a", encoding="utf-8") as f:
            f.write(json.dumps(result_dict) + "\n")

    def print_summary(self, suite_result: EvalSuiteResult) -> None:
        """Print a summary of evaluation results."""
        print("\n" + "=" * 60)
        print(f"EVALUATION SUMMARY - {suite_result.version_tag}")
        print("=" * 60)
        print(f"Run Date: {suite_result.run_date}")
        print(f"Total Cases: {suite_result.total_cases}")
        print(f"Passed: {suite_result.passed_cases}")
        print(f"Failed: {suite_result.failed_cases}")

        if suite_result.total_cases > 0:
            pass_rate = suite_result.passed_cases / suite_result.total_cases * 100
            print(f"Pass Rate: {pass_rate:.1f}%")

        print(f"Total Duration: {suite_result.total_duration_seconds:.2f}s")
        print()

        if suite_result.average_scores:
            print("Average Scores:")
            for name, value in suite_result.average_scores.items():
                print(f"  {name}: {value:.2f}/5.0")
            print()

        # Show failed cases with details
        failed = [r for r in suite_result.results if not r.success]
        if failed:
            print("Failed Cases:")
            for r in failed:
                if r.error:
                    print(f"  - {r.case_name}: {r.error}")
                else:
                    failed_checks = [k for k, v in r.compliance_details.items() if not v]
                    print(f"  - {r.case_name}: failed [{', '.join(failed_checks)}]")
            print()

        print("=" * 60)
