"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  FastForward,
  History,
  Loader2,
  Lock,
  Pause,
  Play,
  Radio,
  RotateCcw,
  Send,
  SkipForward,
  XCircle,
} from "lucide-react";
import { MonacoCodeEditor } from "@/components/editor/monaco-code-editor";
import { InterviewerPanelPreview } from "@/components/interviewer/interviewer-panel-preview";
import { api, ApiError, buildCleanWebSocketUrl } from "@/lib/api-client";
import type {
  ExecutionResultResponse,
  InterviewResponse,
  QuestionDetail,
  SubmissionResponse,
  SupportedLanguage,
} from "@/types/api";

interface CodingWorkspaceProps {
  question: QuestionDetail;
  initialLanguage?: SupportedLanguage;
  interview?: InterviewResponse | null;
  onSelectQuestionSlug?: (slug: string) => void;
  onInterviewMutated?: () => Promise<void>;
  onCompleteInterview?: () => Promise<void>;
}

export function CodingWorkspace({
  question,
  initialLanguage = "python",
  interview = null,
  onSelectQuestionSlug,
  onInterviewMutated,
  onCompleteInterview,
}: CodingWorkspaceProps) {
  const [language, setLanguage] = useState<SupportedLanguage>(initialLanguage);
  const [code, setCode] = useState<string>(
    question.starter_code[initialLanguage] || "",
  );
  const [leftTab, setLeftTab] = useState<"problem" | "submissions">("problem");
  const [consoleTab, setConsoleTab] = useState<"testcases" | "results">("testcases");
  const [draftStatus, setDraftStatus] = useState<"idle" | "saving" | "saved">("idle");
  const [runningMode, setRunningMode] = useState<"run" | "submit" | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [latestResult, setLatestResult] = useState<ExecutionResultResponse | null>(
    null,
  );
  const [submissions, setSubmissions] = useState<SubmissionResponse[]>([]);
  const [remainingSeconds, setRemainingSeconds] = useState<number | null>(
    interview?.remaining_seconds ?? null,
  );
  const [wsConnected, setWsConnected] = useState(false);
  const [probeCounter, setProbeCounter] = useState(0);
  const initializedRef = useRef(false);

  // Single-use 60s Ticket WebSocket connection via Sec-WebSocket-Protocol (zero JWTs in URL!)
  useEffect(() => {
    if (!interview?.id) return;
    let ws: WebSocket | null = null;
    let pingInterval: number | null = null;
    let cancelled = false;

    async function connectSecureWs() {
      try {
        const ticketResp = await api.auth.createWsTicket(interview!.id);
        if (cancelled) return;
        ws = new WebSocket(buildCleanWebSocketUrl(interview!.id), [
          "maitreyi.v1",
          `ticket.${ticketResp.ticket}`,
        ]);
        ws.onopen = () => {
          setWsConnected(true);
          pingInterval = window.setInterval(() => {
            if (ws && ws.readyState === WebSocket.OPEN) {
              ws.send(JSON.stringify({ type: "ping" }));
            }
          }, 15000);
        };
        ws.onmessage = (ev) => {
          try {
            const msg = JSON.parse(ev.data);
            if (typeof msg.remaining_seconds === "number") {
              setRemainingSeconds(msg.remaining_seconds);
            }
            if (msg.type === "interviewer.message") {
              setProbeCounter((c) => c + 1);
            }
          } catch {
            // ignore malformed WS frames
          }
        };
        ws.onclose = () => setWsConnected(false);
        ws.onerror = () => setWsConnected(false);
      } catch {
        setWsConnected(false);
      }
    }

    void connectSecureWs();
    return () => {
      cancelled = true;
      if (pingInterval) window.clearInterval(pingInterval);
      if (ws) ws.close();
    };
  }, [interview?.id]);

  // Privacy-conscious focus & visibility context signals (Phase D)
  useEffect(() => {
    if (!interview?.id || interview.status === "COMPLETED") return;
    const onVis = () => {
      if (document.visibilityState === "hidden") {
        void api.integrity
          .postSignal(interview.id, {
            signal_type: "tab_hidden",
            question_id: question.id,
          })
          .catch(() => {});
      }
    };
    const onBlur = () => {
      void api.integrity
        .postSignal(interview.id, {
          signal_type: "window_blur",
          question_id: question.id,
        })
        .catch(() => {});
    };
    document.addEventListener("visibilitychange", onVis);
    window.addEventListener("blur", onBlur);
    return () => {
      document.removeEventListener("visibilitychange", onVis);
      window.removeEventListener("blur", onBlur);
    };
  }, [interview?.id, interview?.status, question.id]);

  // Local 1-second tick synchronized against server expires_at
  useEffect(() => {
    if (!interview?.expires_at || interview.status === "COMPLETED" || interview.status === "PAUSED") {
      if (interview?.status === "PAUSED" && typeof interview.remaining_seconds === "number") {
        setRemainingSeconds(interview.remaining_seconds);
      }
      return;
    }
    const expiryMs = new Date(interview.expires_at).getTime();
    const updateClock = () => {
      const diff = Math.max(0, Math.floor((expiryMs - Date.now()) / 1000));
      setRemainingSeconds(diff);
    };
    updateClock();
    const timer = window.setInterval(updateClock, 1000);
    return () => window.clearInterval(timer);
  }, [interview?.expires_at, interview?.status, interview?.remaining_seconds]);

  const loadDraftAndHistory = useCallback(
    async (lang: SupportedLanguage) => {
      initializedRef.current = false;
      try {
        const [draft, history] = await Promise.all([
          api.submissions.getDraft({
            question_id: question.id,
            language: lang,
            interview_id: interview?.id,
          }),
          api.submissions.list({
            question_id: question.id,
            interview_id: interview?.id,
          }),
        ]);
        setSubmissions(history);
        if (draft && draft.source_code.trim().length > 0) {
          setCode(draft.source_code);
          setDraftStatus("saved");
        } else {
          setCode(question.starter_code[lang] || "");
          setDraftStatus("idle");
        }
        if (history.length > 0 && history[0].execution_result) {
          setLatestResult(history[0].execution_result);
        } else {
          setLatestResult(null);
        }
      } catch {
        setCode(question.starter_code[lang] || "");
      } finally {
        initializedRef.current = true;
      }
    },
    [question, interview?.id],
  );

  useEffect(() => {
    void loadDraftAndHistory(language);
  }, [language, loadDraftAndHistory]);

  // Debounced server-side auto-save so code survives refreshes & reconnects
  useEffect(() => {
    if (!initializedRef.current) return;
    setDraftStatus("saving");
    const handle = window.setTimeout(async () => {
      try {
        await api.submissions.saveDraft({
          question_id: question.id,
          interview_id: interview?.id ?? null,
          language,
          source_code: code,
        });
        setDraftStatus("saved");
      } catch {
        setDraftStatus("idle");
      }
    }, 900);
    return () => window.clearTimeout(handle);
  }, [code, language, question.id, interview?.id]);

  const executeCode = useCallback(
    async (mode: "run" | "submit") => {
      if (runningMode) return;
      setErrorBanner(null);
      setRunningMode(mode);
      setConsoleTab("results");
      try {
        const created = await api.submissions.create({
          question_id: question.id,
          interview_id: interview?.id ?? null,
          language,
          mode,
          source_code: code,
        });
        setLatestResult(created.execution_result);
        setSubmissions((prev) => [created, ...prev]);
        setDraftStatus("saved");

        // Trigger contextual AI Interviewer follow-up probe upon full submit inside an interview!
        if (mode === "submit" && interview?.id) {
          await api.interviewer.probeSubmission(interview.id);
          setProbeCounter((c) => c + 1);
          if (onInterviewMutated) {
            await onInterviewMutated();
          }
        }
      } catch (err) {
        setErrorBanner(
          err instanceof ApiError ? err.message : "Failed to execute code submission.",
        );
      } finally {
        setRunningMode(null);
      }
    },
    [code, interview?.id, language, onInterviewMutated, question.id, runningMode],
  );

  async function handlePauseToggle() {
    if (!interview || !onInterviewMutated) return;
    try {
      if (interview.status === "PAUSED") {
        await api.interviews.resume(interview.id);
      } else {
        await api.interviews.pause(interview.id);
      }
      await onInterviewMutated();
    } catch (err) {
      setErrorBanner(err instanceof ApiError ? err.message : "State transition failed.");
    }
  }

  async function handleProgressQuestion(skip: boolean) {
    if (!interview || !onInterviewMutated) return;
    try {
      if (skip) {
        await api.interviews.skipQuestion(interview.id);
      } else {
        await api.interviews.nextQuestion(interview.id);
      }
      await onInterviewMutated();
      setProbeCounter((c) => c + 1);
    } catch (err) {
      setErrorBanner(err instanceof ApiError ? err.message : "Unable to advance question.");
    }
  }

  function handleResetStarter() {
    setCode(question.starter_code[language] || "");
  }

  function formatTimer(sec: number): string {
    const mins = Math.floor(sec / 60);
    const rem = sec % 60;
    return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
  }

  const hasNextQuestion =
    interview && interview.active_question_index + 1 < interview.questions.length;

  return (
    <div className="h-screen bg-obsidian text-slate-100 flex flex-col overflow-hidden">
      {/* Top Control Header */}
      <header className="h-14 shrink-0 border-b border-borderSubtle bg-panel px-4 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <Link
            href="/dashboard"
            className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-white transition"
          >
            <ArrowLeft className="h-4 w-4" />
            Dashboard
          </Link>
          <span className="text-slate-700">|</span>
          <div className="flex items-center gap-2 truncate">
            <span className="text-xs font-mono text-indigo-400">
              {question.code}
            </span>
            <span className="text-sm font-semibold text-white truncate">
              {question.title}
            </span>
            <span
              className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${
                question.difficulty === "Easy"
                  ? "bg-emerald-500/15 text-emerald-300"
                  : question.difficulty === "Medium"
                    ? "bg-amber-500/15 text-amber-300"
                    : "bg-rose-500/15 text-rose-300"
              }`}
            >
              {question.difficulty}
            </span>
          </div>

          {interview && (
            <span className="hidden lg:inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-full border border-borderSubtle bg-surface text-slate-300">
              <Radio
                className={`h-3 w-3 ${
                  wsConnected ? "text-emerald-400" : "text-amber-400"
                }`}
              />
              {interview.status}
            </span>
          )}

          {interview && interview.questions.length > 1 && onSelectQuestionSlug && (
            <div className="hidden md:flex items-center gap-1 ml-2">
              {interview.questions.map((iq, idx) => (
                <button
                  key={iq.id}
                  type="button"
                  disabled={iq.status === "COMPLETED" || iq.status === "SKIPPED"}
                  onClick={() => onSelectQuestionSlug(iq.question_slug)}
                  className={`px-2 py-0.5 rounded text-xs font-medium transition ${
                    idx === interview.active_question_index
                      ? "bg-indigo-600 text-white"
                      : "bg-surface text-slate-400 disabled:opacity-40"
                  }`}
                >
                  Q{iq.ordinal}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="flex items-center gap-2">
          {remainingSeconds !== null && (
            <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-cyan-500/30 bg-cyan-500/10 text-cyan-300 text-xs font-mono">
              <Clock className="h-3.5 w-3.5" />
              {formatTimer(remainingSeconds)}
            </div>
          )}

          {interview && interview.status !== "COMPLETED" && (
            <button
              type="button"
              onClick={() => void handlePauseToggle()}
              title={interview.status === "PAUSED" ? "Resume session" : "Pause session"}
              className="p-1.5 rounded-lg border border-borderSubtle bg-surface hover:bg-slate-800 text-slate-300 transition"
            >
              {interview.status === "PAUSED" ? (
                <Play className="h-3.5 w-3.5 text-emerald-400" />
              ) : (
                <Pause className="h-3.5 w-3.5 text-amber-400" />
              )}
            </button>
          )}

          <span className="hidden xl:inline text-[11px] text-slate-400">
            {draftStatus === "saving"
              ? "Auto-saving..."
              : draftStatus === "saved"
                ? "Saved"
                : ""}
          </span>

          <select
            aria-label="Programming language"
            value={language}
            onChange={(e) => setLanguage(e.target.value as SupportedLanguage)}
            className="rounded-lg border border-borderSubtle bg-surface px-2.5 py-1.5 text-xs font-medium text-white focus:border-indigo-500 focus:outline-none"
          >
            {question.supported_languages.map((lang) => (
              <option key={lang} value={lang}>
                {lang === "cpp"
                  ? "C++"
                  : lang.charAt(0).toUpperCase() + lang.slice(1)}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={handleResetStarter}
            title="Reset to starter template"
            className="p-1.5 rounded-lg border border-borderSubtle bg-surface hover:bg-slate-800 text-slate-300 transition"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>

          <button
            type="button"
            disabled={runningMode !== null || interview?.status === "PAUSED"}
            onClick={() => void executeCode("run")}
            className="px-3 py-1.5 rounded-lg border border-borderSubtle bg-surface hover:bg-slate-800 disabled:opacity-50 text-xs font-semibold text-slate-100 transition flex items-center gap-1.5"
          >
            {runningMode === "run" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5 text-cyan-400" />
            )}
            Run
          </button>

          <button
            type="button"
            disabled={runningMode !== null || interview?.status === "PAUSED"}
            onClick={() => void executeCode("submit")}
            className="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-xs font-semibold text-white transition flex items-center gap-1.5"
          >
            {runningMode === "submit" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Send className="h-3.5 w-3.5" />
            )}
            Submit
          </button>

          {hasNextQuestion && (
            <>
              <button
                type="button"
                onClick={() => void handleProgressQuestion(false)}
                title="Advance to next question"
                className="px-2.5 py-1.5 rounded-lg border border-borderSubtle bg-surface hover:bg-slate-800 text-xs font-medium text-slate-200 flex items-center gap-1"
              >
                <FastForward className="h-3.5 w-3.5 text-indigo-400" />
                Next
              </button>
              <button
                type="button"
                onClick={() => void handleProgressQuestion(true)}
                title="Skip current question"
                className="p-1.5 rounded-lg border border-borderSubtle bg-surface hover:bg-slate-800 text-slate-400"
              >
                <SkipForward className="h-3.5 w-3.5" />
              </button>
            </>
          )}

          {interview && interview.status !== "COMPLETED" && onCompleteInterview && (
            <button
              type="button"
              onClick={() => void onCompleteInterview()}
              className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white transition"
            >
              Finish &amp; Evaluate
            </button>
          )}
        </div>
      </header>

      {/* Main 3-Panel Split */}
      <div className="flex-1 flex min-h-0">
        {/* Left Panel: Problem Description & Submission Versions */}
        <section className="w-[360px] lg:w-[410px] shrink-0 border-r border-borderSubtle bg-panel/70 flex flex-col min-h-0">
          <div className="h-10 border-b border-borderSubtle px-4 flex items-center gap-4 text-xs font-medium">
            <button
              type="button"
              onClick={() => setLeftTab("problem")}
              className={`h-full border-b-2 transition ${
                leftTab === "problem"
                  ? "border-indigo-500 text-white"
                  : "border-transparent text-slate-400 hover:text-slate-200"
              }`}
            >
              Problem Statement
            </button>
            <button
              type="button"
              onClick={() => setLeftTab("submissions")}
              className={`h-full border-b-2 transition flex items-center gap-1.5 ${
                leftTab === "submissions"
                  ? "border-indigo-500 text-white"
                  : "border-transparent text-slate-400 hover:text-slate-200"
              }`}
            >
              <History className="h-3.5 w-3.5" />
              Submissions ({submissions.length})
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-5">
            {leftTab === "problem" ? (
              <div className="space-y-5 text-sm text-slate-300">
                <div>
                  <h1 className="text-lg font-bold text-white">
                    {question.code}: {question.title}
                  </h1>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <span className="text-[11px] px-2 py-0.5 rounded bg-surface border border-borderSubtle text-slate-300">
                      Topic: {question.topic}
                    </span>
                    <span className="text-[11px] px-2 py-0.5 rounded bg-surface border border-borderSubtle text-cyan-300">
                      Time: {question.expected_complexity.time}
                    </span>
                    <span className="text-[11px] px-2 py-0.5 rounded bg-surface border border-borderSubtle text-cyan-300">
                      Space: {question.expected_complexity.space}
                    </span>
                  </div>
                </div>

                <div className="whitespace-pre-wrap leading-relaxed text-slate-300 text-[13px]">
                  {question.description_markdown}
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                    Constraints
                  </h3>
                  <ul className="space-y-1.5 text-xs font-mono text-slate-300 bg-obsidian/70 border border-borderSubtle rounded-xl p-3.5">
                    {question.constraints.map((c) => (
                      <li key={c}>• {c}</li>
                    ))}
                  </ul>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                    Function Signature Contract
                  </h3>
                  <div className="text-xs font-mono bg-obsidian/70 border border-borderSubtle rounded-xl p-3 text-indigo-300">
                    Entry function: {question.entry_function}(
                    {question.parameter_order.join(", ")})
                  </div>
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                {submissions.length === 0 ? (
                  <div className="text-xs text-slate-400 py-8 text-center">
                    No submissions yet. Run or Submit your code to record immutable
                    versions.
                  </div>
                ) : (
                  submissions.map((sub) => (
                    <div
                      key={sub.id}
                      className="rounded-xl border border-borderSubtle bg-surface/80 p-3.5 space-y-2"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-mono font-semibold text-white">
                          v{sub.version_number} · {sub.mode.toUpperCase()} ·{" "}
                          {sub.language}
                        </span>
                        <span
                          className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${
                            sub.status === "ACCEPTED"
                              ? "bg-emerald-500/15 text-emerald-300"
                              : "bg-rose-500/15 text-rose-300"
                          }`}
                        >
                          {sub.status}
                        </span>
                      </div>
                      {sub.execution_result && (
                        <div className="text-[11px] text-slate-400">
                          Passed {sub.execution_result.passed_count}/
                          {sub.execution_result.total_count} tests ·{" "}
                          {sub.execution_result.runtime_ms} ms · SHA{" "}
                          {sub.code_sha256.slice(0, 8)}
                        </div>
                      )}
                      <button
                        type="button"
                        onClick={() => {
                          setLanguage(sub.language);
                          setCode(sub.source_code);
                          if (sub.execution_result) {
                            setLatestResult(sub.execution_result);
                            setConsoleTab("results");
                          }
                        }}
                        className="text-xs text-indigo-400 hover:text-indigo-300 font-medium"
                      >
                        Load v{sub.version_number} into editor
                      </button>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        </section>

        {/* Center Panel: Monaco Editor (Top) + Test & Execution Console (Bottom) */}
        <section className="flex-1 flex flex-col min-w-0 min-h-0">
          {errorBanner && (
            <div className="bg-rose-500/15 border-b border-rose-500/40 px-4 py-2 text-xs text-rose-200">
              {errorBanner}
            </div>
          )}

          <div className="flex-1 min-h-0">
            <MonacoCodeEditor
              language={language}
              value={code}
              onChange={(nextVal) => {
                const delta = nextVal.length - code.length;
                if (interview?.id && initializedRef.current && delta >= 180) {
                  void api.integrity
                    .postSignal(interview.id, {
                      signal_type: "large_paste",
                      question_id: question.id,
                      details: { char_delta: delta },
                    })
                    .catch(() => {});
                }
                setCode(nextVal);
              }}
              onShortcutRun={() => void executeCode("run")}
            />
          </div>

          {/* Bottom Console */}
          <div className="h-60 shrink-0 border-t border-borderSubtle bg-panel flex flex-col">
            <div className="h-9 border-b border-borderSubtle px-4 flex items-center justify-between">
              <div className="flex items-center gap-4 h-full text-xs font-medium">
                <button
                  type="button"
                  onClick={() => setConsoleTab("testcases")}
                  className={`h-full border-b-2 transition ${
                    consoleTab === "testcases"
                      ? "border-indigo-500 text-white"
                      : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  Public Test Cases ({question.public_test_cases.length})
                </button>
                <button
                  type="button"
                  onClick={() => setConsoleTab("results")}
                  className={`h-full border-b-2 transition ${
                    consoleTab === "results"
                      ? "border-indigo-500 text-white"
                      : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  Execution Console
                </button>
              </div>
              <span className="text-[11px] text-slate-500">
                Shortcut: Ctrl/Cmd + Enter to Run
              </span>
            </div>

            <div className="flex-1 overflow-y-auto p-4 text-xs">
              {consoleTab === "testcases" ? (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  {question.public_test_cases.map((tc) => (
                    <div
                      key={tc.id}
                      className="rounded-xl border border-borderSubtle bg-obsidian/70 p-3 space-y-1.5"
                    >
                      <div className="font-semibold text-slate-200">
                        Case #{tc.ordinal}
                      </div>
                      <div className="font-mono text-[11px] text-slate-400">
                        Input: {JSON.stringify(tc.input_data)}
                      </div>
                      <div className="font-mono text-[11px] text-emerald-300">
                        Expected: {JSON.stringify(tc.expected_output)}
                      </div>
                      {tc.explanation && (
                        <div className="text-[11px] text-slate-500">
                          {tc.explanation}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              ) : runningMode ? (
                <div className="h-full flex items-center justify-center gap-2 text-slate-400">
                  <Loader2 className="h-4 w-4 animate-spin text-indigo-400" />
                  Executing {runningMode === "submit" ? "public + hidden" : "public"}{" "}
                  test suite...
                </div>
              ) : !latestResult ? (
                <div className="h-full flex items-center justify-center text-slate-500">
                  Click &ldquo;Run&rdquo; or &ldquo;Submit&rdquo; to execute your solution.
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-2.5">
                      {latestResult.verdict === "ACCEPTED" ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                      ) : (
                        <XCircle className="h-4 w-4 text-rose-400" />
                      )}
                      <span
                        className={`text-sm font-bold ${
                          latestResult.verdict === "ACCEPTED"
                            ? "text-emerald-300"
                            : "text-rose-300"
                        }`}
                      >
                        {latestResult.verdict}
                      </span>
                      <span className="text-slate-400">
                        · {latestResult.passed_count}/{latestResult.total_count} passed
                        (Public {latestResult.public_passed_count}/
                        {latestResult.public_total_count}
                        {latestResult.hidden_total_count > 0
                          ? `, Hidden ${latestResult.hidden_passed_count}/${latestResult.hidden_total_count}`
                          : ""}
                        )
                      </span>
                    </div>
                    <div className="text-[11px] font-mono text-slate-400">
                      Runtime: {latestResult.runtime_ms} ms · Provider:{" "}
                      {latestResult.provider}
                    </div>
                  </div>

                  {latestResult.compile_output && (
                    <pre className="rounded-xl border border-rose-500/30 bg-rose-950/30 p-3 font-mono text-[11px] text-rose-200 whitespace-pre-wrap">
                      {latestResult.compile_output}
                    </pre>
                  )}

                  {latestResult.stderr && (
                    <pre className="rounded-xl border border-rose-500/30 bg-rose-950/30 p-3 font-mono text-[11px] text-rose-200 whitespace-pre-wrap">
                      {latestResult.stderr}
                    </pre>
                  )}

                  {latestResult.stdout && (
                    <div>
                      <div className="text-[11px] font-semibold text-slate-400 mb-1">
                        Captured Stdout
                      </div>
                      <pre className="rounded-xl border border-borderSubtle bg-obsidian p-2.5 font-mono text-[11px] text-slate-300 whitespace-pre-wrap">
                        {latestResult.stdout}
                      </pre>
                    </div>
                  )}

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
                    {latestResult.test_case_results.map((tc) => (
                      <div
                        key={tc.ordinal}
                        className={`rounded-xl border p-3 space-y-1 ${
                          tc.passed
                            ? "border-emerald-500/30 bg-emerald-500/5"
                            : "border-rose-500/30 bg-rose-500/5"
                        }`}
                      >
                        <div className="flex items-center justify-between font-semibold">
                          <span className="text-slate-200 flex items-center gap-1.5">
                            Case #{tc.ordinal}
                            {tc.redacted && (
                              <span className="inline-flex items-center gap-1 text-[10px] text-slate-400 font-normal">
                                <Lock className="h-3 w-3" />
                                Hidden
                              </span>
                            )}
                          </span>
                          <span
                            className={
                              tc.passed ? "text-emerald-300" : "text-rose-300"
                            }
                          >
                            {tc.passed ? "PASS" : "FAIL"}
                          </span>
                        </div>

                        {!tc.redacted ? (
                          <div className="font-mono text-[11px] text-slate-400 space-y-0.5">
                            <div>In: {JSON.stringify(tc.input_data)}</div>
                            <div>Exp: {JSON.stringify(tc.expected_output)}</div>
                            <div>Got: {JSON.stringify(tc.actual_output)}</div>
                          </div>
                        ) : (
                          <div className="text-[11px] text-slate-500">
                            Hidden validation test inputs &amp; outputs are server-protected.
                          </div>
                        )}

                        {tc.error && (
                          <div className="text-[11px] text-rose-300 font-mono">
                            {tc.error}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </section>

        {/* Right Panel: Live AI Interviewer + Controlled AI Coding Assistant */}
        <InterviewerPanelPreview
          questionId={question.id}
          questionTitle={question.title}
          expectedComplexity={question.expected_complexity}
          language={language}
          editorCode={code}
          onApplyAgentCode={(nextCode) => setCode(nextCode)}
          latestResult={latestResult}
          interview={interview}
          onInterviewMutated={onInterviewMutated}
          externalProbeCount={probeCounter}
        />
      </div>
    </div>
  );
}
