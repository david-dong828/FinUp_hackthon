import json
from typing import Optional

from packages.agents.base import AgentContext, BaseAgent
from packages.agents.prompts.education import (
    EDUCATION_MODULES,
    EDUCATION_SYSTEM_PROMPT,
    EDUCATION_USER_PROMPT_TEMPLATE,
)
from packages.core.models.education import (
    TOPIC_REQUIREMENTS,
    EducationModule,
    EducationResponse,
    EducationTopic,
    RiskLevel,
    get_allowed_topics,
)
from packages.core.models.readiness import ReadinessLevel, ReadinessResult
from packages.llm.provider import LLMProvider
from packages.observability.decorators import trace_agent
from packages.observability.tracer import OpikTracer


class InvestmentEducationAgent(BaseAgent[ReadinessResult, EducationResponse]):
    """
    Agent that provides investment education content gated by readiness level.

    This agent:
    1. Determines which topics are available based on readiness
    2. Generates or retrieves educational content
    3. Ensures content is appropriate for user's level
    4. Blocks access to advanced topics for unprepared users
    """

    def __init__(self, llm: LLMProvider, tracer: OpikTracer):
        super().__init__(llm, tracer, "education_agent")

    def get_system_prompt(self) -> str:
        return EDUCATION_SYSTEM_PROMPT

    @trace_agent("education_generation")
    async def execute(
        self,
        input_data: ReadinessResult,
        context: AgentContext,
        requested_topic: Optional[str] = None,
    ) -> EducationResponse:
        """Generate education content based on readiness level."""

        readiness = input_data
        level = readiness.level

        # Step 1: Determine available and blocked topics
        with self.tracer.span("determine_topics"):
            allowed_topics = get_allowed_topics(level)
            all_topics = set(EducationTopic)
            blocked_topics = list(all_topics - allowed_topics)

        # Step 2: Generate modules for available topics
        with self.tracer.span("generate_modules"):
            if requested_topic:
                modules = await self._generate_for_topic(
                    requested_topic, level, allowed_topics
                )
            else:
                modules = await self._generate_recommended_modules(level, allowed_topics)

        # Step 3: Build response
        blocking_reason = None
        if level == ReadinessLevel.RED:
            blocking_reason = (
                "Advanced investment topics are currently locked. "
                "Focus on building your financial foundation first."
            )
        elif level == ReadinessLevel.YELLOW:
            blocking_reason = (
                "Some advanced topics are locked until your financial "
                "foundation is stronger."
            )

        response = EducationResponse(
            readiness_level=level,
            available_modules=modules,
            blocked_topics=blocked_topics,
            blocking_reason=blocking_reason,
        )

        context.education_response = response
        return response

    async def _generate_for_topic(
        self,
        topic_str: str,
        level: ReadinessLevel,
        allowed_topics: set[EducationTopic],
    ) -> list[EducationModule]:
        """Generate module for a specific requested topic."""

        # Try to parse the topic
        try:
            topic = EducationTopic(topic_str.lower())
        except ValueError:
            # Topic not found - return empty or suggest alternatives
            return []

        # Check if topic is allowed
        if topic not in allowed_topics:
            # Return a "blocked" message module
            return [self._create_blocked_module(topic, level)]

        # Check if we have pre-written content
        if topic.value in EDUCATION_MODULES:
            return [self._create_module_from_template(topic)]

        # Generate content via LLM
        return [await self._generate_module_via_llm(topic, level)]

    async def _generate_recommended_modules(
        self,
        level: ReadinessLevel,
        allowed_topics: set[EducationTopic],
    ) -> list[EducationModule]:
        """Generate recommended modules based on readiness level."""

        # Priority topics for each level
        priority_order = {
            ReadinessLevel.RED: [
                EducationTopic.BUDGETING_BASICS,
                EducationTopic.EMERGENCY_FUND,
                EducationTopic.DEBT_MANAGEMENT,
            ],
            ReadinessLevel.YELLOW: [
                EducationTopic.COMPOUND_INTEREST,
                EducationTopic.INDEX_FUNDS,
                EducationTopic.DIVERSIFICATION,
            ],
            ReadinessLevel.GREEN: [
                EducationTopic.TAX_ADVANTAGED,
                EducationTopic.ASSET_ALLOCATION,
                EducationTopic.WEB3_BASICS,
            ],
        }

        topics_to_include = priority_order.get(level, [])[:3]

        modules = []
        for topic in topics_to_include:
            if topic in allowed_topics:
                if topic.value in EDUCATION_MODULES:
                    modules.append(self._create_module_from_template(topic))
                else:
                    module = await self._generate_module_via_llm(topic, level)
                    modules.append(module)

        return modules

    def _create_module_from_template(self, topic: EducationTopic) -> EducationModule:
        """Create a module from pre-written template content."""

        template = EDUCATION_MODULES[topic.value]

        # Determine risk level and required readiness
        required_level = TOPIC_REQUIREMENTS.get(topic, ReadinessLevel.GREEN)

        risk_map = {
            ReadinessLevel.RED: RiskLevel.LOW,
            ReadinessLevel.YELLOW: RiskLevel.MEDIUM,
            ReadinessLevel.GREEN: RiskLevel.HIGH,
        }

        return EducationModule(
            topic=topic,
            title=template["title"],
            content=template["content"],
            risk_level=risk_map.get(required_level, RiskLevel.LOW),
            prerequisites=[],
            key_takeaways=template["key_takeaways"],
            warnings=template.get("warnings", []),
            required_readiness=required_level,
        )

    async def _generate_module_via_llm(
        self,
        topic: EducationTopic,
        level: ReadinessLevel,
    ) -> EducationModule:
        """Generate a module via LLM for topics without templates."""

        allowed = get_allowed_topics(level)
        blocked = set(EducationTopic) - allowed

        prompt = EDUCATION_USER_PROMPT_TEMPLATE.format(
            readiness_level=level.value.upper(),
            readiness_score=75 if level == ReadinessLevel.GREEN else 50,
            topic=topic.value,
            available_topics=", ".join(t.value for t in allowed),
            blocked_topics=", ".join(t.value for t in blocked),
        )

        try:
            response = await self._call_llm(prompt, temperature=0.7)
        except Exception as exc:
            self.tracer.log_output({
                "llm_error": str(exc),
                "fallback": "generic_module",
                "topic": topic.value,
            })
            return self._create_fallback_module(topic, level)

        # Try to parse JSON response
        try:
            response_text = response.strip()
            if "```json" in response_text:
                start = response_text.find("```json") + 7
                end = response_text.find("```", start)
                response_text = response_text[start:end].strip()

            data = json.loads(response_text)

            # Ensure key_takeaways has at least one item
            key_takeaways = data.get("key_takeaways", [])
            if not key_takeaways:
                key_takeaways = ["See content above for key concepts."]

            return EducationModule(
                topic=topic,
                title=data.get("title", topic.value.replace("_", " ").title()),
                content=data.get("content", ""),
                risk_level=RiskLevel.MEDIUM,
                prerequisites=[],
                key_takeaways=key_takeaways,
                warnings=data.get("warnings", []),
                required_readiness=TOPIC_REQUIREMENTS.get(topic, ReadinessLevel.GREEN),
            )

        except (json.JSONDecodeError, KeyError, ValueError):
            # Fallback to simple module
            return EducationModule(
                topic=topic,
                title=topic.value.replace("_", " ").title(),
                content=response,
                risk_level=RiskLevel.MEDIUM,
                prerequisites=[],
                key_takeaways=["See content above for details"],
                warnings=["This is educational content only, not financial advice."],
                required_readiness=TOPIC_REQUIREMENTS.get(topic, ReadinessLevel.GREEN),
            )

    def _create_blocked_module(
        self,
        topic: EducationTopic,
        level: ReadinessLevel,
    ) -> EducationModule:
        """Create a module explaining why a topic is blocked."""

        topic_name = topic.value.replace("_", " ").title()

        if level == ReadinessLevel.RED:
            content = f"""
# {topic_name} - Currently Locked

This topic requires a stronger financial foundation before exploring.

## Why This Is Locked

Learning about {topic_name.lower()} involves concepts that are most valuable when you have:
- An emergency fund in place
- Positive monthly cash flow
- Basic budgeting habits established

## What to Do Instead

Focus on these foundational topics first:
1. **Budgeting Basics** - Create a plan for your money
2. **Emergency Fund** - Build your financial safety net
3. **Debt Management** - Get control of any high-interest debt

Once these are solid, you'll unlock more advanced topics!
"""
        else:  # YELLOW
            content = f"""
# {topic_name} - Available at Green Level

This topic will be available once your financial foundation is stronger.

## Current Status

You're making good progress! This topic requires:
- Emergency fund covering 3+ months of expenses
- Consistent positive cash flow
- Low or no high-interest debt

## Topics Available Now

Consider exploring these topics while building your foundation:
- Compound Interest
- Index Fund Basics
- Diversification Principles
"""

        return EducationModule(
            topic=topic,
            title=f"{topic_name} (Locked)",
            content=content,
            risk_level=RiskLevel.LOW,
            prerequisites=[],
            key_takeaways=["Build your financial foundation first"],
            warnings=[],
            required_readiness=TOPIC_REQUIREMENTS.get(topic, ReadinessLevel.GREEN),
        )

    def get_topic_status(
        self,
        topic: EducationTopic,
        level: ReadinessLevel,
    ) -> dict:
        """Get the status of a topic for a given readiness level."""

        allowed = get_allowed_topics(level)
        is_available = topic in allowed
        required_level = TOPIC_REQUIREMENTS.get(topic, ReadinessLevel.GREEN)

        return {
            "topic": topic.value,
            "available": is_available,
            "required_level": required_level.value,
            "current_level": level.value,
        }
