"use client";

import type { SavingsSuggestion } from "@/types";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { TrendingUp, CheckCircle2 } from "lucide-react";

interface SavingsCardProps {
  suggestion: SavingsSuggestion;
  index: number;
}

export function SavingsCard({ suggestion, index }: SavingsCardProps) {
  const priorityColors = {
    high: "bg-red-500",
    medium: "bg-yellow-500",
    low: "bg-green-500",
  };

  return (
    <Card className="hover:shadow-md transition-shadow">
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-2">
            <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary text-primary-foreground text-sm font-medium">
              {index + 1}
            </span>
            <CardTitle className="text-lg">{suggestion.title}</CardTitle>
          </div>
          <Badge
            variant="secondary"
            className={`${priorityColors[suggestion.priority]} text-white`}
          >
            {suggestion.priority}
          </Badge>
        </div>
        <CardDescription className="mt-2">
          {suggestion.description}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="flex items-center gap-4 mb-4">
          <div className="flex items-center gap-2 text-green-600">
            <TrendingUp className="w-5 h-5" />
            <span className="font-semibold">
              ${suggestion.estimated_monthly_savings.toLocaleString()}/mo
            </span>
          </div>
          <Separator orientation="vertical" className="h-4" />
          <span className="text-sm text-muted-foreground">
            ${suggestion.estimated_annual_savings.toLocaleString()}/year
          </span>
          <Separator orientation="vertical" className="h-4" />
          <Badge variant="outline">{suggestion.difficulty}</Badge>
        </div>

        {suggestion.action_steps.length > 0 && (
          <div className="space-y-2">
            <p className="text-sm font-medium">Action Steps:</p>
            <ul className="space-y-1">
              {suggestion.action_steps.map((step, i) => (
                <li key={i} className="flex items-start gap-2 text-sm">
                  <CheckCircle2 className="w-4 h-4 mt-0.5 text-muted-foreground shrink-0" />
                  <span>{step}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
