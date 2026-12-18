"use client";

import React, { useEffect, useState } from "react";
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

  useEffect(() => {
    if (!user || !params?.interviewId) return;
    let cancelled = false;
    async function loadRoom() {
      try {
        let iv = await api.interviews.get(params.interviewId);
        if (iv.status === "CREATED") {
          iv = await api.interviews.start(iv.id);
        }
        const firstSlug = iv.questions[0]?.question_slug;
        if (!firstSlug) {
          throw new Error("Interview has no assigned verified questions.");
        }
        const q = await api.questions.get(firstSlug);
        if (!cancelled) {
          setInterview(iv);
          setActiveQuestion(q);
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError ? err.message : "Unable to load interview room.",
          );
        }
      }
    }
    void loadRoom();
    return () => {
      cancelled = true;
    };
  }, [user, params?.interviewId]);

  async function handleSelectQuestionSlug(slug: string) {
    const q = await api.questions.get(slug);
    setActiveQuestion(q);
  }

  async function handleCompleteInterview() {
    if (!interview) return;
    await api.interviews.complete(interview.id);
    router.push("/dashboard");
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
        Initializing MAITREYI Live Interview Room...
      </div>
    );
  }

  return (
    <CodingWorkspace
      question={activeQuestion}
      initialLanguage={interview.config_snapshot.programming_language}
      interview={interview}
      onSelectQuestionSlug={handleSelectQuestionSlug}
      onCompleteInterview={handleCompleteInterview}
    />
  );
}
