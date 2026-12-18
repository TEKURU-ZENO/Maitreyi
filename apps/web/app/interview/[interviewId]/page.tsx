"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { CodingWorkspace } from "@/components/interview/coding-workspace";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api-client";
import type { InterviewResponse, QuestionDetail } from "@/types/api";

export default function LiveInterviewRoomPage() {
  const params = useParams<{ interviewId: string }>();
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [interview, setInterview] = useState<InterviewResponse | null>(null);
  const [activeQuestion, setActiveQuestion] = useState<QuestionDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
    }
  }, [authLoading, user, router]);

  const syncInterviewState = useCallback(async () => {
    if (!params?.interviewId) return;
    const recovered = await api.interviews.recover(params.interviewId);
    let iv = recovered.interview;
    if (iv.status === "CREATED") {
      iv = await api.interviews.start(iv.id);
    }
    const idx = Math.min(
      Math.max(iv.active_question_index, 0),
      Math.max(iv.questions.length - 1, 0),
    );
    const activeSlug = iv.questions[idx]?.question_slug;
    if (!activeSlug) {
      throw new Error("Interview has no assigned verified questions.");
    }
    const q = await api.questions.get(activeSlug);
    setInterview(iv);
    setActiveQuestion(q);
  }, [params?.interviewId]);

  useEffect(() => {
    if (!user || !params?.interviewId) return;
    syncInterviewState().catch((err) => {
      setError(
        err instanceof ApiError ? err.message : "Unable to load interview room.",
      );
    });
  }, [user, params?.interviewId, syncInterviewState]);

  async function handleSelectQuestionSlug(slug: string) {
    const q = await api.questions.get(slug);
    setActiveQuestion(q);
  }

  async function handleCompleteInterview() {
    if (!interview) return;
    await api.evaluations.evaluate(interview.id, true);
    router.push(`/reports/${interview.id}`);
  }

  if (authLoading || !user) return null;

  if (error) {
    return (
      <div className="min-h-screen bg-obsidian flex items-center justify-center text-sm text-rose-300">
        {error}
      </div>
    );
  }

  if (!interview || !activeQuestion) {
    return (
      <div className="min-h-screen bg-obsidian flex items-center justify-center text-sm text-slate-400">
        Recovering &amp; synchronizing MAITREYI Live Interview Room...
      </div>
    );
  }

  return (
    <CodingWorkspace
      question={activeQuestion}
      initialLanguage={interview.config_snapshot.programming_language}
      interview={interview}
      onSelectQuestionSlug={handleSelectQuestionSlug}
      onInterviewMutated={syncInterviewState}
      onCompleteInterview={handleCompleteInterview}
    />
  );
}
