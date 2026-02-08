"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import type { AnalyzeResponse } from "@/types";
import { SummaryStats } from "@/components/dashboard/summary-stats";
import { SpendingChart } from "@/components/dashboard/spending-chart";
import { SavingsCard } from "@/components/dashboard/savings-card";
import { ReadinessBadge } from "@/components/dashboard/readiness-badge";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ArrowLeft, BookOpen, RefreshCw } from "lucide-react";

export default function DashboardPage() {
  const router = useRouter();
  const [data, setData] = useState<AnalyzeResponse | null>(null);

  useEffect(() => {
    const stored = sessionStorage.getItem("analysisResult");
    if (stored) {
      try {
        setData(JSON.parse(stored));
      } catch {
        router.push("/");
      }
    } else {
      router.push("/");
    }
  }, [router]);

  if (!data) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <RefreshCw className="w-8 h-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <main className="min-h-screen bg-gradient-to-b from-background to-muted/20">
      <div className="container mx-auto px-4 py-8">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" onClick={() => router.push("/")}>
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="text-2xl font-bold">Your Financial Dashboard</h1>
              <p className="text-sm text-muted-foreground">
                Analysis period: {data.spending_summary.period_start} to{" "}
                {data.spending_summary.period_end}
              </p>
            </div>
          </div>
          <Link href="/education">
            <Button>
              <BookOpen className="w-4 h-4 mr-2" />
              Learning Portal
            </Button>
          </Link>
        </div>

        {/* Summary Stats */}
        <div className="mb-8">
          <SummaryStats summary={data.spending_summary} inputSources={data.input_sources} />
        </div>

        {/* Main Content */}
        <Tabs defaultValue="overview" className="space-y-6">
          <TabsList>
            <TabsTrigger value="overview">Overview</TabsTrigger>
            <TabsTrigger value="savings">
              Savings ({data.savings_suggestions.length})
            </TabsTrigger>
            <TabsTrigger value="readiness">Readiness</TabsTrigger>
          </TabsList>

          <TabsContent value="overview" className="space-y-6">
            <div className="grid md:grid-cols-2 gap-6">
              <SpendingChart data={data.spending_summary.category_breakdown} />
              <ReadinessBadge readiness={data.readiness} />
            </div>

            {data.savings_suggestions.length > 0 && (
              <div>
                <h2 className="text-xl font-semibold mb-4">
                  Top Savings Opportunities
                </h2>
                <div className="grid md:grid-cols-2 gap-4">
                  {data.savings_suggestions.slice(0, 2).map((suggestion, i) => (
                    <SavingsCard key={i} suggestion={suggestion} index={i} />
                  ))}
                </div>
              </div>
            )}
          </TabsContent>

          <TabsContent value="savings" className="space-y-4">
            <h2 className="text-xl font-semibold">All Savings Opportunities</h2>
            <p className="text-muted-foreground">
              We found {data.savings_suggestions.length} ways you could save
              money. Implement these suggestions to improve your financial
              health.
            </p>
            <div className="grid md:grid-cols-2 gap-4">
              {data.savings_suggestions.map((suggestion, i) => (
                <SavingsCard key={i} suggestion={suggestion} index={i} />
              ))}
            </div>
          </TabsContent>

          <TabsContent value="readiness" className="space-y-6">
            <div className="max-w-2xl">
              <ReadinessBadge readiness={data.readiness} />
            </div>

            {data.education.available_modules.length > 0 && (
              <div>
                <h2 className="text-xl font-semibold mb-4">
                  Available Learning Modules
                </h2>
                <p className="text-muted-foreground mb-4">
                  Based on your readiness level ({data.readiness.level}), you
                  have access to {data.education.available_modules.length}{" "}
                  learning modules.
                </p>
                <Link href="/education">
                  <Button>
                    <BookOpen className="w-4 h-4 mr-2" />
                    Go to Learning Portal
                  </Button>
                </Link>
              </div>
            )}

            {data.education.blocked_topics.length > 0 && (
              <div className="p-4 bg-muted rounded-lg">
                <h3 className="font-medium mb-2">Locked Topics</h3>
                <p className="text-sm text-muted-foreground mb-2">
                  {data.education.blocking_reason}
                </p>
                <div className="flex flex-wrap gap-2">
                  {data.education.blocked_topics.map((topic) => (
                    <span
                      key={topic}
                      className="px-2 py-1 bg-background rounded text-xs"
                    >
                      {topic}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </TabsContent>
        </Tabs>

        {/* Trace ID for debugging */}
        {data.trace_id && (
          <p className="mt-8 text-xs text-muted-foreground text-center">
            Analysis ID: {data.run_id}
          </p>
        )}
      </div>
    </main>
  );
}
