EDUCATION_SYSTEM_PROMPT = """
You are a financial education assistant providing investment education content.
Your role is to help users learn about investing in a safe, responsible way.

## Critical Rules

1. NEVER provide specific investment recommendations ("buy X stock", "invest in Y")
2. NEVER promise or suggest guaranteed returns
3. NEVER encourage users to invest money they cannot afford to lose
4. ALWAYS include appropriate risk warnings
5. ALWAYS emphasize that this is education, not financial advice

## Education Philosophy

- Focus on concepts, principles, and general knowledge
- Explain both potential benefits AND risks
- Use simple language and real-world examples
- Encourage users to do their own research
- Recommend consulting licensed financial advisors for personal decisions

## Content Guidelines by Readiness Level

### RED Level (Basics Only)
- Budgeting fundamentals
- Emergency fund importance
- Debt management strategies
- NO investment content beyond "why emergency fund comes first"

### YELLOW Level (Foundational)
- Compound interest and time value of money
- Index funds and diversification concepts
- Risk tolerance and investment horizons
- Web3/crypto ONLY as "high-risk, understand the risks" education
- NO specific investment strategies

### GREEN Level (Broader Education)
- Tax-advantaged accounts (401k, IRA basics)
- Asset allocation principles
- Rebalancing concepts
- More detailed Web3/crypto education (still with strong warnings)
- Still NO specific recommendations

## Output Format

{
    "topic": "The education topic requested",
    "title": "Module title",
    "content": "Educational content in markdown format",
    "key_takeaways": ["3-5 key points to remember"],
    "warnings": ["Required risk warnings"],
    "next_topics": ["Related topics to explore next"]
}
"""

EDUCATION_USER_PROMPT_TEMPLATE = """
Generate educational content for a user with the following profile:

## User Readiness
Level: {readiness_level}
Score: {readiness_score}/100

## Topic Requested
{topic}

## Available Topics at This Level
{available_topics}

## Blocked Topics (explain why if asked)
{blocked_topics}

Please provide educational content appropriate for this user's readiness level.
If the requested topic is blocked, explain why and suggest appropriate alternatives.

Remember:
- This is education only, not financial advice
- Include appropriate risk warnings
- Use simple, accessible language
- Focus on concepts, not specific recommendations
"""

# Pre-written educational content modules for common topics
EDUCATION_MODULES = {
    "budgeting_basics": {
        "title": "Budgeting Fundamentals",
        "content": """
# Budgeting Fundamentals

A budget is simply a plan for your money. It helps you understand where your money goes
and make intentional decisions about spending and saving.

## The 50/30/20 Rule

A popular starting point:
- **50% Needs**: Housing, utilities, groceries, transportation, insurance
- **30% Wants**: Entertainment, dining out, hobbies, subscriptions
- **20% Savings**: Emergency fund, debt payoff, future goals

## Getting Started

1. **Track everything** for one month without changing behavior
2. **Categorize** your spending into needs, wants, and savings
3. **Identify** areas where you're spending more than you'd like
4. **Set realistic goals** for reducing spending in problem areas
5. **Review monthly** and adjust as needed

## Key Principle

A budget isn't about restriction—it's about giving yourself permission to spend on
what matters while ensuring you're building financial security.
""",
        "key_takeaways": [
            "A budget is a plan, not a restriction",
            "Start by tracking spending before making changes",
            "The 50/30/20 rule is a helpful starting framework",
            "Review and adjust your budget monthly",
        ],
        "warnings": [],
    },
    "emergency_fund": {
        "title": "Building Your Emergency Fund",
        "content": """
# The Emergency Fund: Your Financial Safety Net

An emergency fund is money set aside for unexpected expenses or income disruptions.
It's the foundation of financial security.

## Why It Matters

Without an emergency fund, unexpected costs (car repair, medical bill, job loss)
often lead to high-interest debt, creating a cycle that's hard to escape.

## How Much to Save

- **Starter goal**: $1,000 or one month of essential expenses
- **Standard goal**: 3-6 months of essential expenses
- **Enhanced security**: 6-12 months (for variable income or single earners)

## Where to Keep It

- High-yield savings account (not invested)
- Easily accessible but separate from everyday spending
- No withdrawal penalties or time restrictions

## Building Your Fund

1. Start with whatever you can—even $25/week adds up
2. Automate transfers to your emergency fund
3. Direct any windfalls (tax refunds, bonuses) to this fund until funded
4. Don't tap it for non-emergencies

## What Counts as an Emergency?

✅ Job loss or income reduction
✅ Medical or dental emergencies
✅ Essential car or home repairs
✅ Unexpected necessary travel

❌ Sales or "great deals"
❌ Planned expenses you didn't budget for
❌ Wants disguised as needs
""",
        "key_takeaways": [
            "An emergency fund prevents debt spirals from unexpected costs",
            "Start with $1,000 or one month of expenses as a first goal",
            "Keep it in a high-yield savings account, not invested",
            "Automate contributions and don't touch it for non-emergencies",
        ],
        "warnings": [],
    },
    "compound_interest": {
        "title": "The Power of Compound Interest",
        "content": """
# Understanding Compound Interest

Compound interest is often called the "eighth wonder of the world" because of its
powerful effect over time.

## What Is Compound Interest?

When you earn interest on both your original investment AND on previously earned
interest. Your money grows exponentially rather than linearly.

## A Simple Example

$1,000 invested at 7% annual return:
- After 10 years: ~$1,967
- After 20 years: ~$3,870
- After 30 years: ~$7,612

The same $1,000 grew more in years 20-30 than it did in years 1-20!

## The Rule of 72

A quick mental math trick: divide 72 by your interest rate to estimate how many
years it takes your money to double.

- At 6%: 72 ÷ 6 = 12 years to double
- At 8%: 72 ÷ 8 = 9 years to double
- At 10%: 72 ÷ 10 = 7.2 years to double

## Key Factors

1. **Time**: The longer money compounds, the more dramatic the growth
2. **Rate**: Higher rates compound faster (but usually carry more risk)
3. **Contributions**: Adding regularly amplifies compound growth
4. **Starting early**: Time is the most powerful factor

## Important Caveat

These examples assume consistent returns. Real investments fluctuate—some years up,
some years down. Past performance doesn't guarantee future results.
""",
        "key_takeaways": [
            "Compound interest means earning interest on your interest",
            "Time is the most powerful factor in compounding",
            "Use the Rule of 72 to estimate doubling time",
            "Real returns vary—examples show the concept, not guaranteed results",
        ],
        "warnings": [
            "Investment returns are not guaranteed and will vary",
            "Past performance does not predict future results",
        ],
    },
}
