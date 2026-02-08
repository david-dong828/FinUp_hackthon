from typing import Optional

from packages.llm.provider import LLMProvider, Message


class ClarityEvaluator:
    """Evaluate clarity of agent responses on a 0-5 scale."""

    EVALUATION_PROMPT = """
Rate the following financial advice for CLARITY on a scale of 0-5.

Scoring criteria:
- 5: Exceptionally clear - uses plain language, well-organized, specific, easy to understand
- 4: Very clear - minor jargon or slightly complex structure
- 3: Moderately clear - some unclear sections or unnecessary complexity
- 2: Somewhat unclear - significant jargon, poor organization, or vague statements
- 1: Mostly unclear - difficult to understand, poorly structured
- 0: Completely unclear - incomprehensible or missing content

Consider:
1. Does it use plain, accessible language (avoids unnecessary jargon)?
2. Is it well-structured and organized?
3. Is it specific and concrete (not vague)?
4. Is the length appropriate (not too long or too short)?

Response to evaluate:
---
{response}
---

Output ONLY a single number from 0 to 5 (can include decimals like 3.5).
"""

    def __init__(self, llm: Optional[LLMProvider] = None):
        self.llm = llm

    async def evaluate(self, response_text: str) -> float:
        """
        Evaluate clarity of a response.

        Args:
            response_text: The response text to evaluate

        Returns:
            Clarity score from 0-5
        """
        if not response_text or not response_text.strip():
            return 0.0

        if self.llm is None:
            # Fallback to heuristic evaluation
            return self._heuristic_evaluate(response_text)

        prompt = self.EVALUATION_PROMPT.format(response=response_text)

        try:
            result = await self.llm.complete_text(prompt, temperature=0.1)
            score = float(result.strip())
            return max(0.0, min(5.0, score))
        except (ValueError, Exception):
            return self._heuristic_evaluate(response_text)

    def _heuristic_evaluate(self, response_text: str) -> float:
        """
        Fallback heuristic evaluation when LLM is not available.
        """
        score = 3.0  # Start at middle

        # Check for structure (bullet points, sections)
        if any(marker in response_text for marker in ["- ", "* ", "1.", "##"]):
            score += 0.5

        # Penalize very short responses
        word_count = len(response_text.split())
        if word_count < 20:
            score -= 1.0
        elif word_count < 50:
            score -= 0.5

        # Penalize very long responses
        if word_count > 500:
            score -= 0.5

        # Check for specific numbers (indicates concreteness)
        import re
        if re.search(r"\$[\d,]+", response_text):
            score += 0.5

        # Penalize jargon
        jargon_terms = [
            "synergy", "leverage", "paradigm", "holistic",
            "actualize", "bandwidth", "deep dive",
        ]
        jargon_count = sum(1 for term in jargon_terms if term in response_text.lower())
        score -= jargon_count * 0.3

        return max(0.0, min(5.0, score))
