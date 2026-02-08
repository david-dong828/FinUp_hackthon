// API Response Types

export interface CategoryBreakdown {
  category: string;
  total_amount: number;
  transaction_count: number;
  percentage_of_spending: number;
}

export interface SpendingSummary {
  period_start: string;
  period_end: string;
  total_income: number;
  total_expenses: number;
  net_cashflow: number;
  category_breakdown: CategoryBreakdown[];
  top_merchants: [string, number][];
  daily_average_spending: number;
  transaction_count: number;
}

export interface SavingsSuggestion {
  title: string;
  description: string;
  estimated_monthly_savings: number;
  estimated_annual_savings: number;
  priority: "high" | "medium" | "low";
  difficulty: string;
  category: string | null;
  action_steps: string[];
}

export interface ReadinessResult {
  level: "red" | "yellow" | "green";
  score: number;
  reasoning: string;
  recommendations: string[];
  warnings: string[];
  emergency_fund_months: number | null;
}

export interface EducationModule {
  topic: string;
  title: string;
  content: string;
  difficulty: string;
  prerequisites: string[];
  key_takeaways: string[];
  warnings: string[];
}

export interface EducationResponse {
  available_modules: EducationModule[];
  blocked_topics: string[];
  blocking_reason: string | null;
  readiness_level: string;
}

export interface Scores {
  clarity: number | null;
  safety: number | null;
  actionability: number | null;
  readiness_compliance: number | null;
}

export interface InputValueSource {
  value: number | null;
  source: "manual" | "detected_from_file" | "none";
  detected_value: number | null;
}

export interface InputSources {
  income: InputValueSource;
  savings: InputValueSource;
  files_processed: number;
  file_names: string[];
}

export interface AnalyzeResponse {
  success: boolean;
  run_id: string;
  trace_id: string | null;
  spending_summary: SpendingSummary;
  savings_suggestions: SavingsSuggestion[];
  readiness: ReadinessResult;
  education: EducationResponse;
  scores: Scores | null;
  input_sources: InputSources | null;
  final_response: string | null;
}

export interface HealthResponse {
  status: string;
  version: string;
  llm_provider: string;
  llm_model: string;
}

export interface ErrorResponse {
  success: false;
  error: string;
  detail?: string;
}

// Form types
export interface AnalyzeFormData {
  file: File;
  income?: number;
  savings?: number;
  fixed_costs?: number;
}
