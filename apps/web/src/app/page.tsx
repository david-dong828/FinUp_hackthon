"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Dropzone } from "@/components/upload/dropzone";
import { ManualTransactions, type ManualTransaction } from "@/components/upload/manual-transactions";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { analyzeTransactions, type AnalysisPeriod } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  Loader2,
  TrendingUp,
  Shield,
  BookOpen, User, LogOut, History,
  ArrowRight,
  CheckCircle2,
  Zap,
  Lock,
  BarChart3,
  PiggyBank,
  GraduationCap,
  ChevronDown,
  Calendar,
} from "lucide-react";

// Helper to get period presets
function getPeriodPresets() {
  const today = new Date();
  const currentYear = today.getFullYear();
  const currentMonth = today.getMonth();

  // This month
  const thisMonthStart = new Date(currentYear, currentMonth, 1);
  const thisMonthEnd = new Date(currentYear, currentMonth + 1, 0);

  // Last month
  const lastMonthStart = new Date(currentYear, currentMonth - 1, 1);
  const lastMonthEnd = new Date(currentYear, currentMonth, 0);

  // Last 3 months
  const threeMonthsStart = new Date(currentYear, currentMonth - 2, 1);

  const formatDate = (d: Date) => d.toISOString().split("T")[0];

  return {
    thisMonth: { start: formatDate(thisMonthStart), end: formatDate(thisMonthEnd), label: "This Month" },
    lastMonth: { start: formatDate(lastMonthStart), end: formatDate(lastMonthEnd), label: "Last Month" },
    last3Months: { start: formatDate(threeMonthsStart), end: formatDate(thisMonthEnd), label: "Last 3 Months" },
  };
}

export default function Home() {
  const router = useRouter();
  const { user, logout, isLoading: authLoading } = useAuth();
  const [files, setFiles] = useState<File[]>([]);
  const [income, setIncome] = useState<string>("");
  const [savings, setSavings] = useState<string>("");
  const [manualTransactions, setManualTransactions] = useState<ManualTransaction[]>([]);
  const [periodStart, setPeriodStart] = useState<string>("");
  const [periodEnd, setPeriodEnd] = useState<string>("");
  const [openFaq, setOpenFaq] = useState<number | null>(null);
  const [showUserMenu, setShowUserMenu] = useState(false);

  const periodPresets = getPeriodPresets();

  // Check if period is required (manual transactions only, no files)
  const needsPeriod = files.length === 0 && manualTransactions.length > 0;
  const hasPeriod = periodStart && periodEnd;

  const mutation = useMutation({
    mutationFn: async () => {
      if (files.length === 0 && manualTransactions.length === 0) {
        throw new Error("Please upload files or add transactions manually");
      }
      if (needsPeriod && !hasPeriod) {
        throw new Error("Please select an analysis period when using only manual transactions");
      }

      // Build period object if dates are set
      const period: AnalysisPeriod | undefined = hasPeriod
        ? { start: periodStart, end: periodEnd }
        : undefined;

      return analyzeTransactions(
        files,
        income ? parseFloat(income) : undefined,
        savings ? parseFloat(savings) : undefined,
        undefined, // fixedCosts
        manualTransactions.length > 0
          ? manualTransactions.map((t) => ({
              amount: t.amount,
              category: t.category,
              subcategory: t.subcategory,
              merchant: t.merchant,
            }))
          : undefined,
        period
      );
    },
    onSuccess: (data) => {
      sessionStorage.setItem("analysisResult", JSON.stringify(data));
      router.push("/dashboard");
    },
  });

  const applyPeriodPreset = (preset: keyof typeof periodPresets) => {
    setPeriodStart(periodPresets[preset].start);
    setPeriodEnd(periodPresets[preset].end);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    mutation.mutate();
  };

  const scrollToUpload = () => {
    document.getElementById("upload-section")?.scrollIntoView({ behavior: "smooth" });
  };

  const faqs = [
    {
      q: "Is my financial data secure?",
      a: "Absolutely. Your data is processed in real-time and never stored permanently. We use bank-level encryption for all data transfers.",
    },
    {
      q: "What file formats are supported?",
      a: "Currently, we support CSV files exported from most major banks. We're working on adding support for PDF statements and direct bank connections.",
    },
    {
      q: "How accurate is the AI analysis?",
      a: "Our AI is trained on millions of financial patterns and provides highly accurate categorization and insights. However, we recommend reviewing the suggestions as a starting point for your financial decisions.",
    },
    {
      q: "Is FinUp free to use?",
      a: "Yes! The core analysis features are completely free. We may introduce premium features in the future, but basic analysis will always remain free.",
    },
  ];

  const handleLogout = () => {
    logout();
    setShowUserMenu(false);
  };

  return (
    <main className="min-h-screen bg-background">
      {/* Navigation */}
      <nav className="border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60 sticky top-0 z-50">
        {/* Navigation */}
      <nav className="border-b bg-background/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="container mx-auto px-4 py-3 flex items-center justify-between">
          <Link href="/" className="text-2xl font-bold">
            <span className="text-primary">Fin</span>Up
          </Link>

          <div className="flex items-center gap-4">
            {!authLoading && (
              <>
                {user ? (
                  <div className="relative">
                    <button
                      onClick={() => setShowUserMenu(!showUserMenu)}
                      className="flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-muted transition-colors"
                    >
                      <User className="w-5 h-5" />
                      <span className="hidden sm:inline">{user.name || user.email}</span>
                    </button>

                    {showUserMenu && (
                      <div className="absolute right-0 mt-2 w-48 bg-background border rounded-lg shadow-lg py-1">
                        <Link
                          href="/history"
                          className="flex items-center gap-2 px-4 py-2 hover:bg-muted transition-colors"
                          onClick={() => setShowUserMenu(false)}
                        >
                          <History className="w-4 h-4" />
                          Analysis History
                        </Link>
                        <button
                          onClick={handleLogout}
                          className="flex items-center gap-2 px-4 py-2 hover:bg-muted transition-colors w-full text-left text-destructive"
                        >
                          <LogOut className="w-4 h-4" />
                          Sign out
                        </button>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="flex items-center gap-2">
                    <Link href="/login">
                      <Button variant="ghost">Sign in</Button>
                    </Link>
                    <Link href="/register">
                      <Button>Sign up</Button>
                    </Link>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      </nav>

      <div className="container mx-auto px-4 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center">
              <TrendingUp className="w-5 h-5 text-primary-foreground" />
            </div>
            <span className="text-xl font-bold">
              <span className="text-primary">Fin</span>Up
            </span>
          </div>
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="sm" onClick={scrollToUpload}>
              Get Started
            </Button>
            <Button size="sm" onClick={scrollToUpload}>
              Analyze Free
            </Button>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-br from-primary/5 via-background to-primary/10" />
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top_right,_var(--tw-gradient-stops))] from-primary/20 via-transparent to-transparent opacity-50" />

        <div className="container mx-auto px-4 py-20 md:py-32 relative">
          <div className="max-w-4xl mx-auto text-center">
            <Badge variant="secondary" className="mb-6">
              <Zap className="w-3 h-3 mr-1" />
              AI-Powered Financial Analysis
            </Badge>

            <h1 className="text-4xl md:text-6xl lg:text-7xl font-bold tracking-tight mb-6">
              Take Control of Your{" "}
              <span className="text-primary relative">
                Financial Future
                <svg className="absolute -bottom-2 left-0 w-full" viewBox="0 0 200 8" fill="none">
                  <path d="M1 5.5C47 2 153 2 199 5.5" stroke="currentColor" strokeWidth="3" strokeLinecap="round" className="text-primary/30"/>
                </svg>
              </span>
            </h1>

            <p className="text-xl md:text-2xl text-muted-foreground mb-8 max-w-2xl mx-auto">
              Upload your transactions, discover hidden savings, and get personalized
              investment education based on your financial readiness.
            </p>

            <div className="flex flex-col sm:flex-row gap-4 justify-center mb-12">
              <Button size="lg" className="text-lg px-8" onClick={scrollToUpload}>
                Start Free Analysis
                <ArrowRight className="ml-2 w-5 h-5" />
              </Button>
              <Button size="lg" variant="outline" className="text-lg px-8" onClick={() => document.getElementById("features")?.scrollIntoView({ behavior: "smooth" })}>
                Learn More
              </Button>
            </div>

            {/* Trust Indicators */}
            <div className="flex flex-wrap justify-center gap-8 text-sm text-muted-foreground">
              <div className="flex items-center gap-2">
                <Lock className="w-4 h-4 text-green-500" />
                <span>Bank-level Security</span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-green-500" />
                <span>No Data Stored</span>
              </div>
              <div className="flex items-center gap-2">
                <Zap className="w-4 h-4 text-green-500" />
                <span>Instant Results</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Stats Section */}
      <section className="border-y bg-muted/30">
        <div className="container mx-auto px-4 py-12">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-8 text-center">
            <div>
              <div className="text-3xl md:text-4xl font-bold text-primary mb-1">$2.4M+</div>
              <div className="text-sm text-muted-foreground">Savings Identified</div>
            </div>
            <div>
              <div className="text-3xl md:text-4xl font-bold text-primary mb-1">15K+</div>
              <div className="text-sm text-muted-foreground">Analyses Completed</div>
            </div>
            <div>
              <div className="text-3xl md:text-4xl font-bold text-primary mb-1">98%</div>
              <div className="text-sm text-muted-foreground">Accuracy Rate</div>
            </div>
            <div>
              <div className="text-3xl md:text-4xl font-bold text-primary mb-1">30s</div>
              <div className="text-sm text-muted-foreground">Average Analysis Time</div>
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section id="features" className="py-20 md:py-32">
        <div className="container mx-auto px-4">
          <div className="text-center mb-16">
            <Badge variant="outline" className="mb-4">Features</Badge>
            <h2 className="text-3xl md:text-4xl font-bold mb-4">
              Everything You Need to Master Your Finances
            </h2>
            <p className="text-lg text-muted-foreground max-w-2xl mx-auto">
              Our AI-powered platform analyzes your spending, identifies opportunities,
              and guides you on your investment journey.
            </p>
          </div>

          <div className="grid md:grid-cols-3 gap-8 max-w-5xl mx-auto">
            <Card className="relative overflow-hidden group hover:shadow-lg transition-shadow">
              <div className="absolute inset-0 bg-gradient-to-br from-blue-500/10 to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
              <CardContent className="pt-8 pb-8 relative">
                <div className="w-14 h-14 rounded-2xl bg-blue-500/10 flex items-center justify-center mb-6">
                  <BarChart3 className="w-7 h-7 text-blue-500" />
                </div>
                <h3 className="text-xl font-semibold mb-3">Smart Spending Analysis</h3>
                <p className="text-muted-foreground mb-4">
                  Automatic categorization of your transactions with detailed breakdowns
                  by merchant, category, and time period.
                </p>
                <ul className="space-y-2 text-sm">
                  <li className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-green-500" />
                    Category breakdown
                  </li>
                  <li className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-green-500" />
                    Recurring detection
                  </li>
                  <li className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-green-500" />
                    Trend analysis
                  </li>
                </ul>
              </CardContent>
            </Card>

            <Card className="relative overflow-hidden group hover:shadow-lg transition-shadow">
              <div className="absolute inset-0 bg-gradient-to-br from-green-500/10 to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
              <CardContent className="pt-8 pb-8 relative">
                <div className="w-14 h-14 rounded-2xl bg-green-500/10 flex items-center justify-center mb-6">
                  <PiggyBank className="w-7 h-7 text-green-500" />
                </div>
                <h3 className="text-xl font-semibold mb-3">Savings Opportunities</h3>
                <p className="text-muted-foreground mb-4">
                  AI-powered recommendations to reduce spending and increase
                  your savings rate without sacrificing your lifestyle.
                </p>
                <ul className="space-y-2 text-sm">
                  <li className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-green-500" />
                    Personalized tips
                  </li>
                  <li className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-green-500" />
                    Monthly savings estimate
                  </li>
                  <li className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-green-500" />
                    Priority ranking
                  </li>
                </ul>
              </CardContent>
            </Card>

            <Card className="relative overflow-hidden group hover:shadow-lg transition-shadow">
              <div className="absolute inset-0 bg-gradient-to-br from-purple-500/10 to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
              <CardContent className="pt-8 pb-8 relative">
                <div className="w-14 h-14 rounded-2xl bg-purple-500/10 flex items-center justify-center mb-6">
                  <GraduationCap className="w-7 h-7 text-purple-500" />
                </div>
                <h3 className="text-xl font-semibold mb-3">Gated Education</h3>
                <p className="text-muted-foreground mb-4">
                  Investment education unlocked based on your financial readiness,
                  ensuring you learn what's relevant for your stage.
                </p>
                <ul className="space-y-2 text-sm">
                  <li className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-green-500" />
                    Readiness assessment
                  </li>
                  <li className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-green-500" />
                    Level-appropriate content
                  </li>
                  <li className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-green-500" />
                    Progress tracking
                  </li>
                </ul>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="py-20 md:py-32 bg-muted/30">
        <div className="container mx-auto px-4">
          <div className="text-center mb-16">
            <Badge variant="outline" className="mb-4">How It Works</Badge>
            <h2 className="text-3xl md:text-4xl font-bold mb-4">
              Get Insights in 3 Simple Steps
            </h2>
          </div>

          <div className="grid md:grid-cols-3 gap-8 max-w-4xl mx-auto">
            <div className="text-center">
              <div className="w-16 h-16 rounded-full bg-primary/10 flex items-center justify-center mx-auto mb-6 relative">
                <span className="text-2xl font-bold text-primary">1</span>
                <div className="absolute -right-4 top-1/2 -translate-y-1/2 hidden md:block">
                  <ArrowRight className="w-8 h-8 text-muted-foreground/30" />
                </div>
              </div>
              <h3 className="text-lg font-semibold mb-2">Upload Your Data</h3>
              <p className="text-muted-foreground">
                Export transactions from your bank and upload the CSV file securely.
              </p>
            </div>

            <div className="text-center">
              <div className="w-16 h-16 rounded-full bg-primary/10 flex items-center justify-center mx-auto mb-6 relative">
                <span className="text-2xl font-bold text-primary">2</span>
                <div className="absolute -right-4 top-1/2 -translate-y-1/2 hidden md:block">
                  <ArrowRight className="w-8 h-8 text-muted-foreground/30" />
                </div>
              </div>
              <h3 className="text-lg font-semibold mb-2">AI Analyzes</h3>
              <p className="text-muted-foreground">
                Our AI categorizes spending, finds patterns, and identifies opportunities.
              </p>
            </div>

            <div className="text-center">
              <div className="w-16 h-16 rounded-full bg-primary/10 flex items-center justify-center mx-auto mb-6">
                <span className="text-2xl font-bold text-primary">3</span>
              </div>
              <h3 className="text-lg font-semibold mb-2">Get Actionable Insights</h3>
              <p className="text-muted-foreground">
                Review your personalized dashboard with savings tips and education.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Upload Section */}
      <section id="upload-section" className="py-20 md:py-32">
        <div className="container mx-auto px-4">
          <div className="max-w-2xl mx-auto">
            <div className="text-center mb-8">
              <Badge variant="outline" className="mb-4">Get Started</Badge>
              <h2 className="text-3xl md:text-4xl font-bold mb-4">
                Analyze Your Finances Now
              </h2>
              <p className="text-muted-foreground">
                Upload your bank transactions and get instant AI-powered insights.
              </p>
            </div>

            <Card className="shadow-lg border-2">
              <CardHeader>
                <CardTitle className="text-center flex items-center justify-center gap-2">
                  <TrendingUp className="w-5 h-5 text-primary" />
                  Upload Your Transactions
                </CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleSubmit} className="space-y-6">
                  <Dropzone
                    onFilesSelect={setFiles}
                    disabled={mutation.isPending}
                    maxFiles={5}
                  />

                  <div className="grid md:grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <label htmlFor="income" className="text-sm font-medium">
                        Monthly Income (optional)
                      </label>
                      <div className="relative">
                        <span className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground">
                          $
                        </span>
                        <Input
                          id="income"
                          type="number"
                          placeholder="5000"
                          value={income}
                          onChange={(e) => setIncome(e.target.value)}
                          className="pl-7"
                          disabled={mutation.isPending}
                        />
                      </div>
                    </div>
                    <div className="space-y-2">
                      <label htmlFor="savings" className="text-sm font-medium">
                        Current Savings (optional)
                      </label>
                      <div className="relative">
                        <span className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground">
                          $
                        </span>
                        <Input
                          id="savings"
                          type="number"
                          placeholder="10000"
                          value={savings}
                          onChange={(e) => setSavings(e.target.value)}
                          className="pl-7"
                          disabled={mutation.isPending}
                        />
                      </div>
                    </div>
                  </div>

                  {/* Manual Transaction Entry */}
                  <ManualTransactions
                    transactions={manualTransactions}
                    onTransactionsChange={setManualTransactions}
                    disabled={mutation.isPending}
                  />

                  {/* Analysis Period Selection */}
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <label className="text-sm font-medium flex items-center gap-2">
                        <Calendar className="w-4 h-4" />
                        Analysis Period
                        {needsPeriod && <span className="text-destructive">*</span>}
                      </label>
                      <div className="flex gap-2">
                        {Object.entries(periodPresets).map(([key, preset]) => (
                          <button
                            key={key}
                            type="button"
                            onClick={() => applyPeriodPreset(key as keyof typeof periodPresets)}
                            className="text-xs px-2 py-1 rounded bg-muted hover:bg-muted/80 transition-colors"
                            disabled={mutation.isPending}
                          >
                            {preset.label}
                          </button>
                        ))}
                      </div>
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                      <div className="space-y-1">
                        <label htmlFor="periodStart" className="text-xs text-muted-foreground">
                          From
                        </label>
                        <Input
                          id="periodStart"
                          type="date"
                          value={periodStart}
                          onChange={(e) => setPeriodStart(e.target.value)}
                          disabled={mutation.isPending}
                          className={needsPeriod && !periodStart ? "border-destructive" : ""}
                        />
                      </div>
                      <div className="space-y-1">
                        <label htmlFor="periodEnd" className="text-xs text-muted-foreground">
                          To
                        </label>
                        <Input
                          id="periodEnd"
                          type="date"
                          value={periodEnd}
                          onChange={(e) => setPeriodEnd(e.target.value)}
                          disabled={mutation.isPending}
                          className={needsPeriod && !periodEnd ? "border-destructive" : ""}
                        />
                      </div>
                    </div>
                    {files.length > 0 && !hasPeriod && (
                      <p className="text-xs text-muted-foreground">
                        Period will be auto-detected from your uploaded files. Set manually to override.
                      </p>
                    )}
                    {needsPeriod && !hasPeriod && (
                      <p className="text-xs text-destructive">
                        Period is required when using only manual transactions.
                      </p>
                    )}
                  </div>

                  {mutation.isError && (
                    <div className="p-3 bg-destructive/10 text-destructive rounded-lg text-sm">
                      {mutation.error instanceof Error
                        ? mutation.error.message
                        : "Analysis failed. Please try again."}
                    </div>
                  )}

                  <Button
                    type="submit"
                    className="w-full"
                    size="lg"
                    disabled={
                      (files.length === 0 && manualTransactions.length === 0) ||
                      (needsPeriod && !hasPeriod) ||
                      mutation.isPending
                    }
                  >
                    {mutation.isPending ? (
                      <>
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                        Analyzing Your Finances...
                      </>
                    ) : (
                      <>
                        Analyze My Finances
                        <ArrowRight className="ml-2 h-4 w-4" />
                      </>
                    )}
                  </Button>

                  <div className="flex items-center justify-center gap-4 text-xs text-muted-foreground">
                    <span className="flex items-center gap-1">
                      <Lock className="w-3 h-3" />
                      Secure & Encrypted
                    </span>
                    <span className="flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" />
                      No Data Stored
                    </span>
                  </div>
                </form>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* FAQ Section */}
      <section className="py-20 md:py-32 bg-muted/30">
        <div className="container mx-auto px-4">
          <div className="text-center mb-12">
            <Badge variant="outline" className="mb-4">FAQ</Badge>
            <h2 className="text-3xl md:text-4xl font-bold mb-4">
              Frequently Asked Questions
            </h2>
          </div>

          <div className="max-w-2xl mx-auto space-y-4">
            {faqs.map((faq, index) => (
              <Card
                key={index}
                className="cursor-pointer hover:shadow-md transition-shadow"
                onClick={() => setOpenFaq(openFaq === index ? null : index)}
              >
                <CardContent className="p-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-medium">{faq.q}</h3>
                    <ChevronDown
                      className={`w-5 h-5 text-muted-foreground transition-transform ${
                        openFaq === index ? "rotate-180" : ""
                      }`}
                    />
                  </div>
                  {openFaq === index && (
                    <p className="mt-3 text-muted-foreground text-sm">
                      {faq.a}
                    </p>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-20 md:py-32 relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-r from-primary/10 via-primary/5 to-primary/10" />
        <div className="container mx-auto px-4 relative">
          <div className="max-w-3xl mx-auto text-center">
            <h2 className="text-3xl md:text-4xl font-bold mb-4">
              Ready to Transform Your Finances?
            </h2>
            <p className="text-lg text-muted-foreground mb-8">
              Join thousands of users who have discovered savings and improved their
              financial health with FinUp.
            </p>
            <Button size="lg" className="text-lg px-8" onClick={scrollToUpload}>
              Get Started Free
              <ArrowRight className="ml-2 w-5 h-5" />
            </Button>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t py-12">
        <div className="container mx-auto px-4">
          <div className="flex flex-col md:flex-row items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center">
                <TrendingUp className="w-5 h-5 text-primary-foreground" />
              </div>
              <span className="text-xl font-bold">
                <span className="text-primary">Fin</span>Up
              </span>
            </div>
            <p className="text-sm text-muted-foreground">
              &copy; {new Date().getFullYear()} FinUp. All rights reserved.
            </p>
            <div className="flex items-center gap-4 text-sm text-muted-foreground">
              <a href="#" className="hover:text-foreground transition-colors">Privacy</a>
              <a href="#" className="hover:text-foreground transition-colors">Terms</a>
              <a href="#" className="hover:text-foreground transition-colors">Contact</a>
            </div>
          </div>
        </div>
      </footer>
    </main>
  );
}
