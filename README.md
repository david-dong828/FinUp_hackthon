# FinUp - Personal Finance Analysis & Investment Education

FinUp helps users analyze spending habits, get actionable savings suggestions, and learn about investing through a **readiness-gated** education system.

## Features

- **Spending Analysis**: Categorize transactions, detect recurring charges, identify savings opportunities
- **Savings Suggestions**: AI-generated, actionable recommendations with estimated impact
- **Financial Readiness Gate**: Assess readiness before providing investment education
- **Investment Education**: Gated content that unlocks based on financial stability
- **Safety Guard**: All content reviewed for compliance and safety
- **Observability**: Full tracing with Opik/Comet integration
- **Web UI**: Modern web interface for CSV upload and analysis (Next.js + FastAPI)

## Interfaces

FinUp provides two interfaces:

1. **CLI** - Command-line tool for power users
2. **Web UI** - Modern browser-based interface with:
   - Drag-and-drop CSV upload
   - Interactive spending charts
   - Savings suggestions dashboard
   - Education portal with gated content

## Quick Start (Web UI)

### Option 1: Local Development

```bash
# Start the API backend
cd /path/to/FinUp
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
uvicorn apps.api.main:app --reload --port 8000

# In another terminal, start the frontend
cd apps/web
npm install
npm run dev
```

Open http://localhost:3000 in your browser.

### Option 2: Production Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for full instructions on deploying to:
- **Railway** - Python FastAPI backend
- **Vercel** - Next.js frontend

## Quick Start (CLI)

### 1. Install Dependencies

```bash
# Using pip
pip install -e .

# Or with development dependencies
pip install -e ".[dev]"
```

### 2. Configure Environment

```bash
# Copy the example environment file
cp .env.example .env

# Edit .env with your API keys
# Required: OPENAI_API_KEY or ANTHROPIC_API_KEY
```

### 3. Run Analysis

```bash
# Full spending analysis
finup analyze datasets/sample_transactions.csv --income 5000 --savings 10000

# Check financial readiness
finup readiness datasets/sample_transactions.csv --income 5000 --savings 10000

# Get education content
finup educate --list
finup educate budgeting_basics

# View run statistics
finup stats
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `finup analyze <csv>` | Full spending analysis with savings suggestions |
| `finup readiness <csv>` | Check financial readiness for investing |
| `finup educate [topic]` | Get investment education content |
| `finup stats` | View analysis run statistics |

### Options

```
finup analyze <csv> [OPTIONS]
  --income, -i    Monthly income
  --savings, -s   Current savings
  --output, -o    Output JSON file
  --verbose, -v   Detailed output

finup readiness <csv> --income <amount> --savings <amount>

finup educate [topic]
  --level, -l     Override readiness level (red/yellow/green)
  --list          List available topics
```

## Readiness Levels

| Level | Description | Available Topics |
|-------|-------------|------------------|
| 🔴 RED | Build basics first | Budgeting, Emergency Fund, Debt Management |
| 🟡 YELLOW | Foundational learning | Above + Compound Interest, Index Funds, Diversification |
| 🟢 GREEN | Broader education | All topics including Tax-Advantaged, Web3 basics |

## Project Structure

```
finup/
├── apps/
│   ├── cli/            # CLI application (Typer + Rich)
│   ├── api/            # FastAPI backend
│   │   ├── routers/    # API endpoints (analyze, education, review)
│   │   └── schemas/    # Pydantic request/response models
│   └── web/            # Next.js frontend
│       ├── src/app/    # App router pages
│       └── src/components/  # React components
├── packages/
│   ├── core/           # Data models, parsers, analyzers
│   ├── agents/         # AI agents (Spending, Readiness, Education, Guard)
│   ├── llm/            # LLM provider abstraction
│   └── observability/  # Tracing, evaluation, storage
├── datasets/           # Sample data and eval cases
└── tests/              # Test suite
```

## Agent Pipeline

```
Transactions → SpendingAgent → ReadinessAgent → EducationAgent → GuardAgent → Output
                    ↓               ↓                ↓               ↓
               Categorize      Assess gate       Gate content    Safety check
               Find savings    Score 0-100       by level        Add disclaimers
```

## Database

FinUp uses SQLAlchemy with support for both SQLite (local) and PostgreSQL (production).

- **Local Development**: SQLite (automatic, no configuration needed)
- **Production**: PostgreSQL (Vercel Postgres, Neon, Supabase, or Railway)

```bash
# Run database migrations
alembic upgrade head

# Create new migration after model changes
alembic revision --autogenerate -m "Description"
```

See [DEPLOYMENT.md](DEPLOYMENT.md) for database setup instructions.

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | SQLite |
| `FINUP_LLM_PROVIDER` | LLM provider (openai/anthropic/mock) | openai |
| `FINUP_LLM_MODEL` | Model name | gpt-4o-mini |
| `OPENAI_API_KEY` | OpenAI API key | - |
| `ANTHROPIC_API_KEY` | Anthropic API key | - |
| `OPIK_API_KEY` | Opik tracing API key | - |
| `OPIK_PROJECT_NAME` | Opik project name | finup-mvp |

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run with coverage
pytest --cov=packages --cov=apps

# Lint
ruff check .
```

## Safety Features

FinUp includes multiple safety layers:

1. **Readiness Gate**: Blocks advanced content for unprepared users
2. **Content Guard**: Scans for prohibited financial advice patterns
3. **Required Disclaimers**: Automatically adds appropriate warnings
4. **Evaluation Metrics**: Clarity, actionability, safety scoring

### What FinUp Does NOT Do

- Provide specific investment recommendations
- Promise guaranteed returns
- Offer trading signals
- Give personalized financial advice

## Contributing

We use a feature branch workflow. See [CONTRIBUTING.md](CONTRIBUTING.md) for details on:

- Creating feature branches
- Running tests
- Code style guidelines
- Database migrations

## License

MIT
