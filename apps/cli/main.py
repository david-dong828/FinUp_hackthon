import asyncio
import sys
from decimal import Decimal
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from packages.agents.orchestrator import AgentOrchestrator, OrchestratorConfig
from packages.core.models.education import EducationTopic, get_allowed_topics
from packages.core.models.readiness import ReadinessLevel
from packages.core.parsers.csv_parser import parse_transactions
from packages.llm.factory import LLMProviderFactory
from packages.observability.storage import RunStorage
from packages.observability.tracer import OpikTracer

app = typer.Typer(
    name="finup",
    help="FinUp - Personal Finance Analysis & Education CLI",
    no_args_is_help=True,
)

# Handle Windows console encoding issues
if sys.platform == "win32":
    # Force UTF-8 output on Windows
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

console = Console(force_terminal=True)


def load_env():
    """Load environment variables from .env file."""
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass


@app.command()
def analyze(
    csv_path: Path = typer.Argument(
        ...,
        help="Path to transactions CSV file",
        exists=True,
    ),
    income: Optional[float] = typer.Option(
        None,
        "--income", "-i",
        help="Monthly income (optional)",
    ),
    savings: Optional[float] = typer.Option(
        None,
        "--savings", "-s",
        help="Current savings amount (optional)",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output", "-o",
        help="Output JSON file (optional)",
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Show detailed output",
    ),
):
    """
    Analyze spending from a CSV file and get savings suggestions.

    Examples:
        finup analyze transactions.csv
        finup analyze transactions.csv --income 5000 --savings 10000 -v
    """
    load_env()
    asyncio.run(_analyze_async(csv_path, income, savings, output, verbose))


async def _analyze_async(
    csv_path: Path,
    income: Optional[float],
    savings: Optional[float],
    output: Optional[Path],
    verbose: bool,
):
    """Async implementation of analyze command."""

    console.print(f"\n[bold blue]FinUp - Personal Finance Analyzer[/]\n")

    # Load transactions
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Loading transactions...", total=None)

        try:
            transactions = parse_transactions(csv_path)
        except Exception as e:
            console.print(f"[red]Error loading CSV: {e}[/]")
            raise typer.Exit(1)

        progress.update(task, description=f"Loaded {len(transactions)} transactions")

    console.print(f"[green]Loaded {len(transactions)} transactions[/]\n")

    # Initialize components
    try:
        llm = LLMProviderFactory.from_env()
    except Exception as e:
        console.print(f"[red]Error initializing LLM: {e}[/]")
        console.print("[yellow]Tip: Set FINUP_LLM_PROVIDER and API key environment variables[/]")
        raise typer.Exit(1)

    tracer = OpikTracer()
    orchestrator = AgentOrchestrator(llm, tracer)

    # Run analysis
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Analyzing spending patterns...", total=None)

        result = await orchestrator.run(
            transactions=transactions,
            user_income=Decimal(str(income)) if income else None,
            user_savings=Decimal(str(savings)) if savings else None,
        )

        progress.update(task, description="Analysis complete!")

    if not result.success:
        console.print(f"[red]Analysis failed: {result.error}[/]")
        raise typer.Exit(1)

    # Display results
    _display_results(result, verbose)

    # Save output if requested
    if output:
        import json
        run_dict = result.run.model_dump()
        # Convert decimals to floats for JSON
        _convert_decimals_in_dict(run_dict)
        with open(output, "w") as f:
            json.dump(run_dict, f, indent=2, default=str)
        console.print(f"\n[green]Results saved to {output}[/]")


def _display_results(result, verbose: bool):
    """Display analysis results using Rich formatting."""

    run = result.run
    context = result.context

    # Spending Summary Table
    if run.spend_summary:
        summary = run.spend_summary

        console.print(Panel(
            f"[bold]Period:[/] {summary['period_start']} to {summary['period_end']}\n"
            f"[bold]Transactions:[/] {summary['transaction_count']}",
            title="Analysis Period",
        ))

        # Income/Expense summary
        table = Table(title="Financial Summary", show_header=True)
        table.add_column("Metric", style="cyan")
        table.add_column("Amount", justify="right", style="green")

        table.add_row("Total Income", f"${summary['total_income']:,.2f}")
        table.add_row("Total Expenses", f"${summary['total_expenses']:,.2f}")

        net = summary['net_cashflow']
        net_style = "green" if net >= 0 else "red"
        table.add_row("Net Cash Flow", f"[{net_style}]${net:,.2f}[/]")

        console.print(table)
        console.print()

        # Category breakdown
        if summary.get("category_breakdown"):
            cat_table = Table(title="Spending by Category", show_header=True)
            cat_table.add_column("Category", style="cyan")
            cat_table.add_column("Amount", justify="right", style="magenta")
            cat_table.add_column("% of Total", justify="right")

            for cat in summary["category_breakdown"][:8]:
                cat_table.add_row(
                    cat["category"].replace("_", " ").title(),
                    f"${cat['total_amount']:,.2f}",
                    f"{cat['percentage_of_spending']:.1f}%"
                )

            console.print(cat_table)
            console.print()

    # Savings Suggestions
    if run.savings_suggestions:
        console.print("[bold]Savings Opportunities[/]\n")

        for i, sug in enumerate(run.savings_suggestions[:5], 1):
            priority_colors = {"high": "red", "medium": "yellow", "low": "green"}
            priority_color = priority_colors.get(sug.get("priority", "medium"), "white")

            console.print(Panel(
                f"[bold]{sug['title']}[/]\n\n"
                f"{sug['description']}\n\n"
                f"[green]Estimated Monthly Savings: ${sug['estimated_monthly_savings']:,.2f}[/]\n"
                f"[{priority_color}]Priority: {sug['priority'].title()}[/] | "
                f"Difficulty: {sug['difficulty'].title()}\n\n"
                f"[bold]Action Steps:[/]\n" +
                "\n".join(f"  - {step}" for step in sug.get("action_steps", [])),
                title=f"Suggestion {i}",
                border_style="blue",
            ))

    # Readiness Status
    if run.readiness_result:
        r = run.readiness_result
        level_styles = {
            "red": ("red", "Not Ready - Focus on Basics"),
            "yellow": ("yellow", "Getting There - Foundational Learning"),
            "green": ("green", "Ready - Broader Education"),
        }
        color, label = level_styles.get(r["level"], ("white", "Unknown"))

        console.print(Panel(
            f"[bold {color}]Status: {r['level'].upper()} - {label}[/]\n\n"
            f"[bold]Score:[/] {r['score']:.0f}/100\n\n"
            f"{r['reasoning']}\n\n"
            + (f"[bold]Recommendations:[/]\n" +
               "\n".join(f"  - {rec}" for rec in r.get("recommendations", []))
               if r.get("recommendations") else ""),
            title="Financial Readiness Assessment",
            border_style=color,
        ))

    # Trace ID
    if run.trace_id:
        console.print(f"\n[dim]Trace ID: {run.trace_id}[/]")


@app.command()
def readiness(
    csv_path: Path = typer.Argument(
        ...,
        help="Path to transactions CSV file",
        exists=True,
    ),
    income: float = typer.Option(
        ...,
        "--income", "-i",
        help="Monthly income (required)",
    ),
    savings: float = typer.Option(
        ...,
        "--savings", "-s",
        help="Current savings amount (required)",
    ),
):
    """
    Check your financial readiness for investment education.

    Example:
        finup readiness transactions.csv --income 5000 --savings 15000
    """
    load_env()
    asyncio.run(_readiness_async(csv_path, income, savings))


async def _readiness_async(csv_path: Path, income: float, savings: float):
    """Async implementation of readiness command."""

    console.print(f"\n[bold blue]FinUp - Financial Readiness Check[/]\n")

    # Load transactions
    try:
        transactions = parse_transactions(csv_path)
    except Exception as e:
        console.print(f"[red]Error loading CSV: {e}[/]")
        raise typer.Exit(1)

    console.print(f"[green]Loaded {len(transactions)} transactions[/]\n")

    # Initialize and run
    try:
        llm = LLMProviderFactory.from_env()
    except Exception as e:
        console.print(f"[red]Error initializing LLM: {e}[/]")
        raise typer.Exit(1)

    tracer = OpikTracer()
    orchestrator = AgentOrchestrator(llm, tracer)

    with console.status("[bold green]Evaluating financial readiness..."):
        result = await orchestrator.run_readiness_only(
            transactions=transactions,
            user_income=Decimal(str(income)),
            user_savings=Decimal(str(savings)),
        )

    if not result.success:
        console.print(f"[red]Evaluation failed: {result.error}[/]")
        raise typer.Exit(1)

    # Display readiness result
    if result.run.readiness_result:
        r = result.run.readiness_result
        level_styles = {
            "red": ("red", "[RED]"),
            "yellow": ("yellow", "[YELLOW]"),
            "green": ("green", "[GREEN]"),
        }
        color, emoji = level_styles.get(r["level"], ("white", "[?]"))

        console.print(Panel(
            f"[bold]Level:[/] {emoji} [{color}]{r['level'].upper()}[/]\n"
            f"[bold]Score:[/] {r['score']:.0f}/100\n\n"
            f"{r['reasoning']}",
            title="Financial Readiness",
            border_style=color,
        ))

        if r.get("factors"):
            factors = r["factors"]
            table = Table(title="Assessment Factors", show_header=True)
            table.add_column("Factor", style="cyan")
            table.add_column("Value", justify="right")

            table.add_row("Emergency Fund (months)", f"{factors.get('emergency_fund_months', 0):.1f}")
            table.add_row("Monthly Surplus", f"${factors.get('monthly_surplus', 0):,.2f}")
            table.add_row("Cashflow Stability", f"{factors.get('cashflow_stability', 0)*100:.0f}%")

            console.print(table)

        if r.get("recommendations"):
            console.print("\n[bold]Recommendations:[/]")
            for rec in r["recommendations"]:
                console.print(f"  [yellow]-[/] {rec}")


@app.command()
def educate(
    topic: Optional[str] = typer.Argument(
        None,
        help="Specific topic to learn about (e.g., budgeting_basics, compound_interest)",
    ),
    level: str = typer.Option(
        "yellow",
        "--level", "-l",
        help="Override readiness level (red, yellow, green)",
    ),
    list_topics: bool = typer.Option(
        False,
        "--list",
        help="List available education topics",
    ),
):
    """
    Get investment education content based on readiness level.

    Examples:
        finup educate --list
        finup educate budgeting_basics
        finup educate compound_interest --level green
    """
    if list_topics:
        _list_education_topics()
        return

    load_env()
    asyncio.run(_educate_async(topic, level))


def _list_education_topics():
    """List all available education topics by level."""

    console.print("\n[bold blue]Available Education Topics[/]\n")

    levels = [
        (ReadinessLevel.RED, "RED - Basics (Always Available)", "red"),
        (ReadinessLevel.YELLOW, "YELLOW - Foundational", "yellow"),
        (ReadinessLevel.GREEN, "GREEN - Advanced", "green"),
    ]

    for level, title, color in levels:
        topics = get_allowed_topics(level)

        # Get topics specific to this level (not inherited from lower levels)
        if level == ReadinessLevel.RED:
            level_topics = topics
        elif level == ReadinessLevel.YELLOW:
            level_topics = topics - get_allowed_topics(ReadinessLevel.RED)
        else:
            level_topics = topics - get_allowed_topics(ReadinessLevel.YELLOW)

        table = Table(title=title, show_header=False, border_style=color)
        table.add_column("Topic", style="cyan")

        for t in sorted(level_topics, key=lambda x: x.value):
            table.add_row(t.value)

        console.print(table)
        console.print()


async def _educate_async(topic: Optional[str], level_str: str):
    """Async implementation of educate command."""

    console.print(f"\n[bold blue]FinUp - Investment Education[/]\n")

    # Parse level
    try:
        level = ReadinessLevel(level_str.lower())
    except ValueError:
        console.print(f"[red]Invalid level: {level_str}. Use red, yellow, or green.[/]")
        raise typer.Exit(1)

    console.print(f"[dim]Readiness Level: {level.value.upper()}[/]\n")

    # Show available topics for this level
    allowed = get_allowed_topics(level)

    if not topic:
        console.print("[yellow]No topic specified. Available topics at your level:[/]\n")
        for t in sorted(allowed, key=lambda x: x.value):
            console.print(f"  - {t.value}")
        console.print("\n[dim]Use: finup educate <topic_name>[/]")
        return

    # Check if topic exists
    try:
        topic_enum = EducationTopic(topic.lower())
    except ValueError:
        console.print(f"[red]Unknown topic: {topic}[/]")
        console.print("\n[yellow]Available topics:[/]")
        for t in EducationTopic:
            console.print(f"  - {t.value}")
        raise typer.Exit(1)

    # Check if allowed
    if topic_enum not in allowed:
        console.print(f"[red]Topic '{topic}' is not available at {level.value.upper()} level.[/]")
        console.print("\n[yellow]This topic requires higher financial readiness.[/]")
        raise typer.Exit(1)

    # Get education content
    from packages.agents.prompts.education import EDUCATION_MODULES

    if topic_enum.value in EDUCATION_MODULES:
        module = EDUCATION_MODULES[topic_enum.value]
        console.print(Markdown(module["content"]))

        console.print("\n[bold]Key Takeaways:[/]")
        for takeaway in module["key_takeaways"]:
            console.print(f"  [green]-[/] {takeaway}")

        if module.get("warnings"):
            console.print("\n[bold yellow]Warnings:[/]")
            for warning in module["warnings"]:
                console.print(f"  [yellow]-[/] {warning}")
    else:
        console.print(f"[yellow]Content for '{topic}' is being generated...[/]")
        console.print("[dim]Full LLM-generated content available in full analysis mode.[/]")


@app.command()
def stats():
    """Show statistics about stored analysis runs."""

    storage = RunStorage()
    stats = storage.get_stats()

    console.print("\n[bold blue]FinUp - Run Statistics[/]\n")

    if stats["total_runs"] == 0:
        console.print("[yellow]No runs recorded yet.[/]")
        console.print("[dim]Run 'finup analyze' to create your first analysis.[/]")
        return

    table = Table(title="Run Statistics", show_header=True)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", justify="right")

    table.add_row("Total Runs", str(stats["total_runs"]))
    table.add_row("Successful", f"[green]{stats['successful_runs']}[/]")
    table.add_row("Failed", f"[red]{stats['failed_runs']}[/]")

    if stats["avg_duration"]:
        table.add_row("Avg Duration", f"{stats['avg_duration']:.2f}s")

    console.print(table)

    if stats.get("avg_scores"):
        console.print("\n[bold]Average Evaluation Scores:[/]")
        for name, score in stats["avg_scores"].items():
            console.print(f"  - {name}: {score:.2f}/5.0")


def _convert_decimals_in_dict(d):
    """Recursively convert Decimal values to float in a dict."""
    for key, value in d.items():
        if isinstance(value, Decimal):
            d[key] = float(value)
        elif isinstance(value, dict):
            _convert_decimals_in_dict(value)
        elif isinstance(value, list):
            for i, item in enumerate(value):
                if isinstance(item, Decimal):
                    value[i] = float(item)
                elif isinstance(item, dict):
                    _convert_decimals_in_dict(item)


@app.command("eval")
def evaluate(
    version: str = typer.Option(
        "mvp",
        "--version", "-V",
        help="Version tag for this evaluation run",
    ),
    source: str = typer.Option(
        "all",
        "--source", "-s",
        help="Case source: 'hardcoded', 'jsonl', or 'all'",
    ),
    tags: Optional[str] = typer.Option(
        None,
        "--tags", "-t",
        help="Filter test cases by tags (comma-separated)",
    ),
    save: bool = typer.Option(
        True,
        "--save/--no-save",
        help="Save results to eval_results.jsonl",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output", "-o",
        help="Custom output file path for results",
    ),
):
    """
    Run evaluation suite to track agent performance across versions.

    Use version tags to track improvements over time:
        finup eval --version v1.0
        finup eval --version v1.1-prompt-update

    Case sources:
        - hardcoded: Use predefined test cases in code (5 cases)
        - jsonl: Use cases from datasets/eval_cases.jsonl (10 cases)
        - all: Combine both sources (default)

    Examples:
        finup eval
        finup eval --version v2.0 --source jsonl
        finup eval --tags low_income,overspending
    """
    load_env()
    asyncio.run(_evaluate_async(version, source, tags, save, output))


async def _evaluate_async(
    version: str,
    source: str,
    tags_str: Optional[str],
    save: bool,
    output: Optional[Path],
):
    """Async implementation of evaluate command."""
    from packages.observability.eval_runner import EvalRunner

    console.print("\n[bold blue]FinUp - Evaluation Suite[/]\n")

    # Validate source
    valid_sources = ["hardcoded", "jsonl", "all"]
    if source not in valid_sources:
        console.print(f"[red]Invalid source: {source}[/]")
        console.print(f"[yellow]Valid sources: {', '.join(valid_sources)}[/]")
        raise typer.Exit(1)

    # Parse tags
    tags = tags_str.split(",") if tags_str else None

    # Initialize
    try:
        llm = LLMProviderFactory.from_env()
    except Exception as e:
        console.print(f"[red]Error initializing LLM: {e}[/]")
        raise typer.Exit(1)

    tracer = OpikTracer()
    runner = EvalRunner(llm, tracer, version_tag=version)

    console.print(f"[dim]Version: {version} | Source: {source}[/]\n")

    # Run suite
    result = await runner.run_suite(tags=tags, source=source)

    # Print summary
    runner.print_summary(result)

    # Save results
    if save:
        output_path = str(output) if output else "eval_results.jsonl"
        runner.save_results(result, filepath=output_path)
        console.print(f"\n[dim]Results saved to {output_path}[/]")


@app.command("eval-compare")
def eval_compare(
    version1: str = typer.Argument(
        ...,
        help="First version to compare (baseline)",
    ),
    version2: str = typer.Argument(
        ...,
        help="Second version to compare (new)",
    ),
    results_file: Path = typer.Option(
        Path("eval_results.jsonl"),
        "--file", "-f",
        help="Path to eval results file",
    ),
):
    """
    Compare evaluation results between two versions.

    Shows pass rate changes, score improvements/regressions, and duration changes.

    Examples:
        finup eval-compare v1.0 v1.1
        finup eval-compare baseline prompt-v2 --file my_results.jsonl
    """
    from packages.observability.eval_runner import compare_versions

    console.print("\n[bold blue]FinUp - Version Comparison[/]\n")

    comparison = compare_versions(version1, version2, str(results_file))

    if "error" in comparison:
        console.print(f"[red]{comparison['error']}[/]")
        raise typer.Exit(1)

    # Display comparison
    table = Table(title=f"Comparison: {version1} vs {version2}", show_header=True)
    table.add_column("Metric", style="cyan")
    table.add_column(version1, justify="right")
    table.add_column(version2, justify="right")
    table.add_column("Change", justify="right")

    # Pass rate
    v1_rate = comparison["v1_pass_rate"]
    v2_rate = comparison["v2_pass_rate"]
    change = comparison["pass_rate_change"]
    change_style = "green" if change > 0 else "red" if change < 0 else "white"
    change_str = f"[{change_style}]{change:+.1f}%[/]"
    table.add_row("Pass Rate", f"{v1_rate:.1f}%", f"{v2_rate:.1f}%", change_str)

    # Duration
    dur_change = comparison["duration_change"]
    dur_style = "green" if dur_change < 0 else "red" if dur_change > 0 else "white"
    dur_str = f"[{dur_style}]{dur_change:+.2f}s[/]"
    table.add_row("Duration", "-", "-", dur_str)

    console.print(table)

    # Score changes
    if comparison["score_changes"]:
        console.print("\n[bold]Score Changes:[/]")
        for name, data in comparison["score_changes"].items():
            change = data["change"]
            style = "green" if change > 0 else "red" if change < 0 else "dim"
            console.print(f"  {name}: {data['v1']:.2f} -> {data['v2']:.2f} [{style}]{change:+.2f}[/]")

    # Summary
    console.print()
    if comparison["pass_rate_change"] > 0:
        console.print(f"[green]Improvement: {version2} has higher pass rate[/]")
    elif comparison["pass_rate_change"] < 0:
        console.print(f"[red]Regression: {version2} has lower pass rate[/]")
    else:
        console.print(f"[yellow]No change in pass rate[/]")


@app.command("eval-list")
def eval_list(
    results_file: Path = typer.Option(
        Path("eval_results.jsonl"),
        "--file", "-f",
        help="Path to eval results file",
    ),
    limit: int = typer.Option(
        10,
        "--limit", "-n",
        help="Number of recent runs to show",
    ),
):
    """
    List recent evaluation runs.

    Examples:
        finup eval-list
        finup eval-list --limit 20
    """
    from packages.observability.eval_runner import load_eval_results

    console.print("\n[bold blue]FinUp - Evaluation History[/]\n")

    results = load_eval_results(str(results_file))

    if not results:
        console.print("[yellow]No evaluation results found.[/]")
        console.print("[dim]Run 'finup eval' to create your first evaluation.[/]")
        return

    # Show most recent runs
    recent = results[-limit:]
    recent.reverse()  # Most recent first

    table = Table(show_header=True)
    table.add_column("Version", style="cyan")
    table.add_column("Date", style="dim")
    table.add_column("Cases")
    table.add_column("Passed", style="green")
    table.add_column("Failed", style="red")
    table.add_column("Pass Rate")
    table.add_column("Duration")

    for r in recent:
        pass_rate = r["passed_cases"] / r["total_cases"] * 100 if r["total_cases"] > 0 else 0
        rate_style = "green" if pass_rate >= 80 else "yellow" if pass_rate >= 50 else "red"

        table.add_row(
            r["version_tag"],
            r["run_date"][:16],
            str(r["total_cases"]),
            str(r["passed_cases"]),
            str(r["failed_cases"]),
            f"[{rate_style}]{pass_rate:.0f}%[/]",
            f"{r['total_duration_seconds']:.1f}s",
        )

    console.print(table)
    console.print(f"\n[dim]Showing {len(recent)} of {len(results)} runs[/]")


@app.command()
def review(
    trace_id: str = typer.Argument(
        ...,
        help="Trace ID to review",
    ),
    label: str = typer.Option(
        ...,
        "--label", "-l",
        help="Review label: good, needs_edit, or unsafe",
    ),
    reason: Optional[str] = typer.Option(
        None,
        "--reason", "-r",
        help="Reason for the review label",
    ),
):
    """
    Add a human review label to a trace for quality tracking.

    Labels:
      - good: Response was accurate and helpful
      - needs_edit: Response needed minor corrections
      - unsafe: Response contained inappropriate content

    Example:
        finup review abc123 --label good --reason "Clear and actionable"
    """
    load_env()

    console.print("\n[bold blue]FinUp - Human Review[/]\n")

    # Validate label
    valid_labels = ["good", "needs_edit", "unsafe"]
    if label not in valid_labels:
        console.print(f"[red]Invalid label: {label}[/]")
        console.print(f"[yellow]Valid labels: {', '.join(valid_labels)}[/]")
        raise typer.Exit(1)

    # Initialize tracer and add review
    tracer = OpikTracer()

    if not tracer.enabled:
        console.print("[yellow]Opik tracing is not enabled. Cannot add review label.[/]")
        raise typer.Exit(1)

    # We need to add the review to an existing trace
    # This requires using the Opik client directly
    try:
        import opik

        client = tracer._client
        if client:
            # Update the trace with review feedback
            client.log_traces_feedback_scores(
                project_name=tracer.project_name,
                feedback_scores=[
                    {
                        "trace_id": trace_id,
                        "name": "human_review",
                        "value": {"good": 5.0, "needs_edit": 2.5, "unsafe": 0.0}[label],
                        "category_name": "review",
                    }
                ],
            )

            console.print(f"[green]Review label added successfully![/]")
            console.print(f"  Trace ID: {trace_id}")
            console.print(f"  Label: {label}")
            if reason:
                console.print(f"  Reason: {reason}")

            # Also save to local storage for reference
            storage = RunStorage("human_reviews.jsonl")
            import json
            from datetime import datetime
            review_record = {
                "trace_id": trace_id,
                "label": label,
                "reason": reason,
                "timestamp": datetime.now().isoformat(),
            }
            with open("human_reviews.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(review_record) + "\n")

        else:
            console.print("[red]Opik client not initialized[/]")
            raise typer.Exit(1)

    except Exception as e:
        console.print(f"[red]Error adding review: {e}[/]")
        raise typer.Exit(1)


@app.command()
def runs(
    limit: int = typer.Option(
        10,
        "--limit", "-n",
        help="Number of recent runs to show",
    ),
):
    """Show recent analysis runs with their trace IDs."""

    storage = RunStorage()
    runs = storage.load_runs(limit=limit)

    console.print("\n[bold blue]FinUp - Recent Runs[/]\n")

    if not runs:
        console.print("[yellow]No runs recorded yet.[/]")
        return

    table = Table(show_header=True)
    table.add_column("Trace ID", style="cyan", no_wrap=True)
    table.add_column("Date", style="dim")
    table.add_column("Type")
    table.add_column("Status")
    table.add_column("Readiness")
    table.add_column("Scores")

    for run in runs:
        trace_id = run.get("trace_id", "N/A")[:20] + "..." if run.get("trace_id") else "N/A"
        date = run.get("started_at", "")[:19] if run.get("started_at") else "N/A"
        run_type = run.get("run_type", "N/A")
        status = "[green]OK[/]" if not run.get("error") else "[red]ERR[/]"

        readiness = "N/A"
        if run.get("readiness_result"):
            level = run["readiness_result"].get("level", "N/A")
            level_colors = {"red": "red", "yellow": "yellow", "green": "green"}
            color = level_colors.get(level, "white")
            readiness = f"[{color}]{level.upper()}[/]"

        scores = "N/A"
        if run.get("scores"):
            score_strs = [f"{k[:4]}:{v:.1f}" for k, v in run["scores"].items()]
            scores = " ".join(score_strs[:3])

        table.add_row(trace_id, date, run_type, status, readiness, scores)

    console.print(table)


if __name__ == "__main__":
    app()
