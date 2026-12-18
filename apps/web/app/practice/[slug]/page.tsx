"use client";

import React, { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { CodingWorkspace } from "@/components/interview/coding-workspace";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api-client";
import type { QuestionDetail } from "@/types/api";

export default function PracticeProblemPage() {
  const params = useParams<{ slug: string }>();
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [question, setQuestion] = useState<QuestionDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
    }
  }, [authLoading, user, router]);

  useEffect(() => {
    if (!user || !params?.slug) return;
    let cancelled = false;
    setError(null);
    api.questions
      .get(params.slug)
      .then((q) => {
        if (!cancelled) setQuestion(q);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Failed to load question.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [user, params?.slug]);

  if (authLoading || !user) {
    return (
      <div className="min-h-screen bg-obsidian flex items-center justify-center text-sm text-slate-400">
        Authenticating workspace...
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-obsidian flex items-center justify-center text-sm text-rose-300">
        {error}
      </div>
    );
  }

  if (!question) {
    return (
      <div className="min-h-screen bg-obsidian flex items-center justify-center text-sm text-slate-400">
        Loading verified problem definition...
      </div>
    );
  }

  return (
    <CodingWorkspace
      question={question}
      initialLanguage={user.primary_language || "python"}
    />
  );
}
