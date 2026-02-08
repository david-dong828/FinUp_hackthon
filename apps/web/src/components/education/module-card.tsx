"use client";

import type { EducationModule } from "@/types";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { BookOpen, Lightbulb, AlertTriangle } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";

interface ModuleCardProps {
  module: EducationModule;
}

export function ModuleCard({ module }: ModuleCardProps) {
  const [expanded, setExpanded] = useState(false);

  const difficultyColors: Record<string, string> = {
    beginner: "bg-green-500",
    intermediate: "bg-yellow-500",
    advanced: "bg-red-500",
  };

  return (
    <Card>
      <CardHeader>
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-2">
            <BookOpen className="w-5 h-5 text-primary" />
            <CardTitle className="text-lg">{module.title}</CardTitle>
          </div>
          <Badge
            className={`${difficultyColors[module.difficulty.toLowerCase()] || "bg-gray-500"} text-white`}
          >
            {module.difficulty}
          </Badge>
        </div>
        <CardDescription>Topic: {module.topic}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className={expanded ? "" : "line-clamp-3"}>
          <p className="text-sm whitespace-pre-line">{module.content}</p>
        </div>

        <Button
          variant="ghost"
          size="sm"
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? "Show less" : "Read more"}
        </Button>

        {module.key_takeaways.length > 0 && (
          <>
            <Separator />
            <div className="space-y-2">
              <p className="text-sm font-medium flex items-center gap-2">
                <Lightbulb className="w-4 h-4 text-yellow-500" />
                Key Takeaways
              </p>
              <ul className="space-y-1">
                {module.key_takeaways.map((takeaway, i) => (
                  <li key={i} className="text-sm text-muted-foreground">
                    {takeaway}
                  </li>
                ))}
              </ul>
            </div>
          </>
        )}

        {module.warnings.length > 0 && (
          <div className="space-y-2 p-3 bg-yellow-500/10 rounded-lg">
            <p className="text-sm font-medium flex items-center gap-2 text-yellow-600">
              <AlertTriangle className="w-4 h-4" />
              Important Notes
            </p>
            <ul className="space-y-1">
              {module.warnings.map((warning, i) => (
                <li key={i} className="text-sm text-yellow-600">
                  {warning}
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
