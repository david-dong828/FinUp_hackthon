import type {
  AnalyzeResponse,
  EducationResponse,
  ErrorResponse,
  HealthResponse,
} from "@/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function getAuthToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("finup_token");
}

function getAuthHeaders(): HeadersInit {
  const token = getAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public detail?: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const error = (await response.json().catch(() => ({}))) as ErrorResponse;
    throw new ApiError(
      response.status,
      error.error || response.statusText,
      error.detail
    );
  }
  return response.json();
}

export interface ManualTransactionInput {
  amount: number;
  category: string;
  subcategory?: string;
  merchant: string;
}

export interface AnalysisPeriod {
  start: string; // YYYY-MM-DD
  end: string;   // YYYY-MM-DD
}

export async function analyzeTransactions(
  files: File[],
  income?: number,
  savings?: number,
  fixedCosts?: number,
  manualTransactions?: ManualTransactionInput[],
  period?: AnalysisPeriod
): Promise<AnalyzeResponse> {
  const formData = new FormData();

  // Append all files
  for (const file of files) {
    formData.append("files", file);
  }

  if (income !== undefined) {
    formData.append("income", income.toString());
  }
  if (savings !== undefined) {
    formData.append("savings", savings.toString());
  }
  if (fixedCosts !== undefined) {
    formData.append("fixed_costs", fixedCosts.toString());
  }
  if (manualTransactions && manualTransactions.length > 0) {
    formData.append("manual_transactions", JSON.stringify(manualTransactions));
  }
  if (period) {
    formData.append("period_start", period.start);
    formData.append("period_end", period.end);
  }

  const response = await fetch(`${API_URL}/api/analyze`, {
    method: "POST",
    headers: getAuthHeaders(),
    body: formData,
  });

  return handleResponse<AnalyzeResponse>(response);
}

export async function getEducation(
  runId?: string,
  topic?: string,
  level?: string
): Promise<EducationResponse> {
  const params = new URLSearchParams();
  if (runId) params.append("run_id", runId);
  if (topic) params.append("topic", topic);
  if (level) params.append("level", level);

  const response = await fetch(`${API_URL}/api/education?${params}`);
  return handleResponse<EducationResponse>(response);
}

export async function submitReview(
  runId: string,
  label: "good" | "needs_edit" | "unsafe",
  reason?: string
): Promise<{ success: boolean; message: string }> {
  const response = await fetch(`${API_URL}/api/review/${runId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ label, reason }),
  });

  return handleResponse(response);
}

export async function healthCheck(): Promise<HealthResponse> {
  const response = await fetch(`${API_URL}/api/health`);
  return handleResponse<HealthResponse>(response);
}

export { ApiError };
