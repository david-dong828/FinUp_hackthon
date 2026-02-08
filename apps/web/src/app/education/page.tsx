"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import type { AnalyzeResponse, EducationModule } from "@/types";
import { ModuleCard } from "@/components/education/module-card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ArrowLeft, Lock, BookOpen } from "lucide-react";

export default function EducationPage() {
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
        <BookOpen className="w-8 h-8 animate-pulse text-muted-foreground" />
      </div>
    );
  }

  const levelColors = {
    red: "bg-red-500",
    yellow: "bg-yellow-500",
    green: "bg-green-500",
  };

  return (
    <main className="min-h-screen bg-gradient-to-b from-background to-muted/20">
      <div className="container mx-auto px-4 py-8">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-4">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => router.push("/dashboard")}
            >
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="text-2xl font-bold">Learning Portal</h1>
              <p className="text-sm text-muted-foreground">
                Investment education tailored to your financial readiness
              </p>
            </div>
          </div>
          <Badge
            className={`${levelColors[data.readiness.level]} text-white`}
          >
            {data.readiness.level.toUpperCase()} Level
          </Badge>
        </div>

        {/* Available Modules */}
        {data.education.available_modules.length > 0 ? (
          <div className="mb-12">
            <h2 className="text-xl font-semibold mb-4">
              Available Modules ({data.education.available_modules.length})
            </h2>
            <div className="grid md:grid-cols-2 gap-6">
              {data.education.available_modules.map((module, i) => (
                <ModuleCard key={i} module={module} />
              ))}
            </div>
          </div>
        ) : (
          <Card className="mb-12">
            <CardContent className="pt-6 text-center">
              <BookOpen className="w-12 h-12 mx-auto mb-4 text-muted-foreground" />
              <h3 className="font-semibold mb-2">No Modules Available Yet</h3>
              <p className="text-muted-foreground">
                Improve your financial readiness to unlock learning content.
              </p>
            </CardContent>
          </Card>
        )}

        {/* Locked Topics */}
        {data.education.blocked_topics.length > 0 && (
          <div>
            <h2 className="text-xl font-semibold mb-4 flex items-center gap-2">
              <Lock className="w-5 h-5" />
              Locked Topics ({data.education.blocked_topics.length})
            </h2>
            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  {data.education.blocking_reason}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
                  {data.education.blocked_topics.map((topic) => (
                    <div
                      key={topic}
                      className="flex items-center gap-2 p-3 bg-muted rounded-lg"
                    >
                      <Lock className="w-4 h-4 text-muted-foreground shrink-0" />
                      <span className="text-sm capitalize">
                        {topic.replace(/_/g, " ")}
                      </span>
                    </div>
                  ))}
                </div>

                <div className="mt-6 p-4 bg-primary/5 rounded-lg">
                  <h4 className="font-medium mb-2">How to Unlock</h4>
                  <ul className="text-sm text-muted-foreground space-y-1">
                    {data.readiness.level === "red" && (
                      <>
                        <li>Build an emergency fund covering 1-3 months of expenses</li>
                        <li>Track your spending and create a budget</li>
                        <li>Ensure positive cash flow each month</li>
                      </>
                    )}
                    {data.readiness.level === "yellow" && (
                      <>
                        <li>Grow your emergency fund to 3-6 months of expenses</li>
                        <li>Pay down any high-interest debt</li>
                        <li>Maintain consistent positive cash flow</li>
                      </>
                    )}
                  </ul>
                </div>
              </CardContent>
            </Card>
          </div>
        )}

        {/* Back Link */}
        <div className="mt-8 text-center">
          <Link href="/dashboard">
            <Button variant="outline">
              <ArrowLeft className="w-4 h-4 mr-2" />
              Back to Dashboard
            </Button>
          </Link>
        </div>
      </div>
    </main>
  );
}
