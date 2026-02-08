"use client";

import type { SpendingSummary, InputSources } from "@/types";
import { Card, CardContent } from "@/components/ui/card";
import { TrendingUp, TrendingDown, Wallet, DollarSign, PiggyBank } from "lucide-react";

interface SummaryStatsProps {
  summary: SpendingSummary;
  inputSources?: InputSources | null;
}

export function SummaryStats({ summary, inputSources }: SummaryStatsProps) {
  // Use user-provided income if available, otherwise use file income
  const displayIncome = inputSources?.income?.value ?? summary.total_income;
  const incomeSource = inputSources?.income?.source ?? "detected_from_file";
  const displaySavings = inputSources?.savings?.value;

  // Recalculate net cash flow if user provided income
  const netCashFlow = incomeSource === "manual" && inputSources?.income?.value
    ? inputSources.income.value - summary.total_expenses
    : summary.net_cashflow;

  const stats = [
    {
      label: incomeSource === "manual" ? "Monthly Income (You)" : "Income (From File)",
      value: displayIncome,
      icon: DollarSign,
      color: "text-green-500",
      bgColor: "bg-green-500/10",
      subtitle: incomeSource === "manual" && summary.total_income !== displayIncome
        ? `File shows: $${summary.total_income.toLocaleString()}`
        : undefined,
    },
    {
      label: "Total Expenses",
      value: summary.total_expenses,
      icon: TrendingDown,
      color: "text-red-500",
      bgColor: "bg-red-500/10",
    },
    {
      label: "Net Cash Flow",
      value: netCashFlow,
      icon: netCashFlow >= 0 ? TrendingUp : TrendingDown,
      color: netCashFlow >= 0 ? "text-green-500" : "text-red-500",
      bgColor: netCashFlow >= 0 ? "bg-green-500/10" : "bg-red-500/10",
    },
    ...(displaySavings !== null && displaySavings !== undefined
      ? [{
          label: "Current Savings",
          value: displaySavings,
          icon: PiggyBank,
          color: "text-purple-500",
          bgColor: "bg-purple-500/10",
        }]
      : [{
          label: "Daily Average",
          value: summary.daily_average_spending,
          icon: Wallet,
          color: "text-blue-500",
          bgColor: "bg-blue-500/10",
        }]
    ),
  ];

  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
      {stats.map((stat) => {
        const Icon = stat.icon;
        return (
          <Card key={stat.label}>
            <CardContent className="pt-6">
              <div className="flex items-center gap-3">
                <div className={`p-2 rounded-lg ${stat.bgColor}`}>
                  <Icon className={`w-5 h-5 ${stat.color}`} />
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">{stat.label}</p>
                  <p className={`text-xl font-bold ${stat.color}`}>
                    ${(stat.value ?? 0).toLocaleString("en-US", {
                      minimumFractionDigits: 2,
                      maximumFractionDigits: 2,
                    })}
                  </p>
                  {"subtitle" in stat && stat.subtitle && (
                    <p className="text-xs text-muted-foreground">{stat.subtitle}</p>
                  )}
                </div>
              </div>
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}
