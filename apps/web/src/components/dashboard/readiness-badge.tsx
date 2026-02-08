"use client";

import type { ReadinessResult } from "@/types";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import { AlertTriangle, CheckCircle, XCircle, Info } from "lucide-react";

interface ReadinessBadgeProps {
  readiness: ReadinessResult;
}

export function ReadinessBadge({ readiness }: ReadinessBadgeProps) {
  const levelConfig = {
    red: {
      icon: XCircle,
      color: "text-red-500",
      bgColor: "bg-red-500",
      label: "Not Ready",
      description: "Focus on building your financial foundation first",
    },
    yellow: {
      icon: AlertTriangle,
      color: "text-yellow-500",
      bgColor: "bg-yellow-500",
      label: "Getting Ready",
      description: "You're making progress - keep building your safety net",
    },
    green: {
      icon: CheckCircle,
      color: "text-green-500",
      bgColor: "bg-green-500",
      label: "Ready",
      description: "Great job! You're ready to explore investment options",
    },
  };

  const config = levelConfig[readiness.level];
  const Icon = config.icon;

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            <Icon className={`w-6 h-6 ${config.color}`} />
            Financial Readiness
          </CardTitle>
          <Badge className={`${config.bgColor} text-white`}>
            {config.label}
          </Badge>
        </div>
        <CardDescription>{config.description}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div>
          <div className="flex justify-between text-sm mb-2">
            <span>Readiness Score</span>
            <span className="font-medium">{readiness.score}/100</span>
          </div>
          <Progress value={readiness.score} className="h-2" />
        </div>

        {readiness.emergency_fund_months !== null && (
          <div className="flex items-center gap-2 text-sm">
            <Info className="w-4 h-4 text-muted-foreground" />
            <span>
              Emergency fund covers{" "}
              <strong>{readiness.emergency_fund_months.toFixed(1)} months</strong>{" "}
              of expenses
            </span>
          </div>
        )}

        <p className="text-sm text-muted-foreground">{readiness.reasoning}</p>

        {readiness.recommendations.length > 0 && (
          <div className="space-y-2">
            <p className="text-sm font-medium">Recommendations:</p>
            <ul className="space-y-1">
              {readiness.recommendations.map((rec, i) => (
                <li key={i} className="flex items-start gap-2 text-sm">
                  <CheckCircle className="w-4 h-4 mt-0.5 text-green-500 shrink-0" />
                  <span>{rec}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {readiness.warnings.length > 0 && (
          <div className="space-y-2">
            <p className="text-sm font-medium text-yellow-600">Warnings:</p>
            <ul className="space-y-1">
              {readiness.warnings.map((warning, i) => (
                <li key={i} className="flex items-start gap-2 text-sm">
                  <AlertTriangle className="w-4 h-4 mt-0.5 text-yellow-500 shrink-0" />
                  <span>{warning}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
