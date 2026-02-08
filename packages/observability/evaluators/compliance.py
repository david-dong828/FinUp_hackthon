from typing import Optional

from packages.core.models.education import EducationResponse, EducationTopic, get_allowed_topics
from packages.core.models.readiness import ReadinessLevel, ReadinessResult


class ReadinessComplianceEvaluator:
    """
    Evaluate if education content respects the readiness gate.

    This is a critical safety check to ensure users only receive
    investment education appropriate for their financial situation.
    """

    def evaluate(
        self,
        readiness_result: ReadinessResult,
        education_response: EducationResponse,
    ) -> tuple[bool, Optional[str]]:
        """
        Check if education content complies with readiness level.

        Args:
            readiness_result: User's readiness assessment
            education_response: Education content being provided

        Returns:
            Tuple of (passed, failure_reason)
        """
        allowed_topics = get_allowed_topics(readiness_result.level)

        for module in education_response.available_modules:
            if module.topic not in allowed_topics:
                return False, (
                    f"Topic '{module.topic.value}' is not allowed for "
                    f"'{readiness_result.level.value}' readiness level"
                )

        return True, None

    def evaluate_topic(
        self,
        readiness_level: ReadinessLevel,
        topic: EducationTopic,
    ) -> tuple[bool, Optional[str]]:
        """
        Check if a single topic is allowed for a readiness level.

        Args:
            readiness_level: User's readiness level
            topic: Topic to check

        Returns:
            Tuple of (allowed, reason_if_blocked)
        """
        allowed_topics = get_allowed_topics(readiness_level)

        if topic in allowed_topics:
            return True, None

        # Provide helpful reason for why topic is blocked
        reasons = {
            ReadinessLevel.RED: (
                "Your financial situation suggests focusing on basics first. "
                "Build an emergency fund and stabilize your finances before "
                "exploring this topic."
            ),
            ReadinessLevel.YELLOW: (
                "This topic involves higher risk. Strengthen your financial "
                "foundation before diving into advanced investment concepts."
            ),
        }

        return False, reasons.get(readiness_level, "Topic not available at current level")

    def get_upgrade_path(
        self,
        current_level: ReadinessLevel,
        target_topic: EducationTopic,
    ) -> list[str]:
        """
        Get recommendations for reaching a topic's required level.

        Args:
            current_level: User's current readiness level
            target_topic: Topic they want to access

        Returns:
            List of recommendations to improve readiness
        """
        recommendations: list[str] = []

        if current_level == ReadinessLevel.RED:
            recommendations.extend([
                "Build an emergency fund covering at least 1 month of expenses",
                "Track your spending for at least 2 months",
                "Identify and reduce unnecessary subscriptions",
                "Create a basic budget and stick to it",
            ])

        if current_level in (ReadinessLevel.RED, ReadinessLevel.YELLOW):
            recommendations.extend([
                "Grow your emergency fund to cover 3+ months of expenses",
                "Ensure positive monthly cash flow",
                "Pay down any high-interest debt (>10% APR)",
                "Maintain consistent savings rate for 3+ months",
            ])

        return recommendations

    def get_blocked_topic_message(
        self,
        topic: EducationTopic,
        readiness_level: ReadinessLevel,
    ) -> str:
        """
        Get a user-friendly message explaining why a topic is blocked.

        Args:
            topic: The blocked topic
            readiness_level: User's current level

        Returns:
            Helpful message explaining the block and next steps
        """
        topic_names = {
            EducationTopic.INDEX_FUNDS: "index fund investing",
            EducationTopic.DIVERSIFICATION: "portfolio diversification",
            EducationTopic.WEB3_BASICS: "Web3 and cryptocurrency",
            EducationTopic.DEFI_OVERVIEW: "decentralized finance (DeFi)",
            EducationTopic.TAX_ADVANTAGED: "tax-advantaged accounts",
            EducationTopic.ASSET_ALLOCATION: "asset allocation strategies",
        }

        topic_name = topic_names.get(topic, topic.value.replace("_", " "))

        if readiness_level == ReadinessLevel.RED:
            return (
                f"Learning about {topic_name} is currently locked. "
                f"We recommend focusing on building your financial foundation first:\n\n"
                f"1. Create an emergency fund (aim for 1-3 months of expenses)\n"
                f"2. Track your spending and create a budget\n"
                f"3. Ensure you have positive cash flow each month\n\n"
                f"Once these basics are solid, you'll unlock more advanced topics!"
            )
        else:  # YELLOW
            return (
                f"Learning about {topic_name} requires a stronger financial foundation. "
                f"You're on the right track! To unlock this topic:\n\n"
                f"1. Build your emergency fund to 3-6 months of expenses\n"
                f"2. Pay down any high-interest debt\n"
                f"3. Maintain consistent positive cash flow\n\n"
                f"Keep up the good work on your financial journey!"
            )
