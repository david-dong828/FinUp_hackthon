"""
Integration tests for the agent orchestrator.
"""
from decimal import Decimal

import pytest

from packages.agents.orchestrator import AgentOrchestrator, OrchestratorConfig


@pytest.mark.asyncio
async def test_orchestrator_full_run(sample_transactions, mock_llm, tracer):
    """Test full orchestrator run with mock LLM."""
    config = OrchestratorConfig(
        save_runs=False,  # Don't save to file in tests
    )

    orchestrator = AgentOrchestrator(
        llm=mock_llm,
        tracer=tracer,
        config=config,
    )

    result = await orchestrator.run(
        transactions=sample_transactions,
        user_income=Decimal("5000"),
        user_savings=Decimal("10000"),
    )

    # Check result structure
    assert result.success is True
    assert result.error is None
    assert result.run is not None
    assert result.context is not None

    # Check run has expected data
    run = result.run
    assert run.run_type == "full"
    assert run.spend_summary is not None
    assert run.readiness_result is not None


@pytest.mark.asyncio
async def test_orchestrator_spending_only(sample_transactions, mock_llm, tracer):
    """Test spending-only analysis."""
    config = OrchestratorConfig(save_runs=False)

    orchestrator = AgentOrchestrator(
        llm=mock_llm,
        tracer=tracer,
        config=config,
    )

    result = await orchestrator.run_spending_only(
        transactions=sample_transactions,
        user_income=Decimal("5000"),
    )

    assert result.success is True
    assert result.run.spend_summary is not None
    # Readiness and education should not run
    assert result.run.readiness_result is None or result.context.readiness_result is None


@pytest.mark.asyncio
async def test_orchestrator_empty_transactions(mock_llm, tracer):
    """Test orchestrator with empty transactions raises error."""
    config = OrchestratorConfig(save_runs=False)

    orchestrator = AgentOrchestrator(
        llm=mock_llm,
        tracer=tracer,
        config=config,
    )

    result = await orchestrator.run(transactions=[])

    # Should fail gracefully
    assert result.success is False
    assert result.error is not None
