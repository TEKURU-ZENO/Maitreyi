"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Bot,
  BrainCircuit,
  Camera,
  CameraOff,
  Check,
  Loader2,
  Mic,
  MicOff,
  RotateCcw,
  Send,
  Sparkles,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { api, ApiError } from "@/lib/api-client";
import type {
  AssistantInteractionResponse,
  ExecutionResultResponse,
  InterviewResponse,
  SupportedLanguage,
  TranscriptEntryResponse,
} from "@/types/api";

interface Props {
  questionId: string;
  questionTitle: string;
  expectedComplexity: { time: string; space: string };
  language: SupportedLanguage;
  editorCode: string;
  onApplyAgentCode: (nextCode: string) => void;
  latestResult: ExecutionResultResponse | null;
  interview?: InterviewResponse | null;
  onInterviewMutated?: () => Promise<void>;
  externalProbeCount?: number;
}

export function InterviewerPanelPreview({
  questionId,
  questionTitle,
  expectedComplexity,
  language,
  editorCode,
  onApplyAgentCode,
  latestResult,
  interview = null,
  onInterviewMutated,
  externalProbeCount = 0,
}: Props) {
  const assistantAllowed = !interview || Boolean(interview.config_snapshot.allow_ai_assistant);
  const [tab, setTab] = useState<"interviewer" | "assistant">(
    interview ? "interviewer" : "assistant",
  );

  // Transcript & Interviewer state
  const [transcript, setTranscript] = useState<TranscriptEntryResponse[]>([]);
  const [replyText, setReplyText] = useState("");
  const [sendingReply, setSendingReply] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");

  // Voice & Optional Consent Video state (Phases 10.2 & 10.3)
  const [ttsEnabled, setTtsEnabled] = useState<boolean>(
    Boolean(interview?.config_snapshot.enable_voice_mode),
  );
  const [listening, setListening] = useState(false);
  const [videoEnabled, setVideoEnabled] = useState(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);

  // Controlled AI Assistant state (Phase 09)
  const [assistantMode, setAssistantMode] = useState<"ASK" | "PLAN" | "AGENT">("ASK");
  const [assistantPrompt, setAssistantPrompt] = useState("");
  const [assistantBusy, setAssistantBusy] = useState(false);
  const [assistantHistory, setAssistantHistory] = useState<
    AssistantInteractionResponse[]
  >([]);
  const [panelError, setPanelError] = useState<string | null>(null);

  const speakMessage = useCallback(
    (text: string) => {
      if (!ttsEnabled || typeof window === "undefined" || !("speechSynthesis" in window)) {
        return;
      }
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text.replace(/[*_`#]/g, ""));
      utter.rate = 1.02;
      window.speechSynthesis.speak(utter);
    },
    [ttsEnabled],
  );

  const loadTranscript = useCallback(async () => {
    if (!interview) return;
    try {
      const items = await api.transcripts.list(interview.id);
      if (items.length === 0) {
        const intro = await api.interviewer.introduce(interview.id);
        speakMessage(intro.message);
        const refreshed = await api.transcripts.list(interview.id);
        setTranscript(refreshed);
      } else {
        setTranscript(items);
      }
    } catch {
      // ignore transient load failure
    }
  }, [interview, speakMessage]);

  useEffect(() => {
    void loadTranscript();
  }, [loadTranscript, externalProbeCount]);

  useEffect(() => {
    if (!assistantAllowed) return;
    api.assistant
      .history({ question_id: questionId, interview_id: interview?.id })
      .then(setAssistantHistory)
      .catch(() => {});
  }, [assistantAllowed, questionId, interview?.id]);

  // Cleanup camera stream on unmount
  useEffect(() => {
    return () => {
      if (mediaStreamRef.current) {
        mediaStreamRef.current.getTracks().forEach((t) => t.stop());
      }
    };
  }, []);

  async function toggleCameraConsent() {
    const next = !videoEnabled;
    try {
      if (interview) {
        await api.interviews.updateMediaConsent(interview.id, {
          voice_enabled: ttsEnabled,
          video_enabled: next,
          recording_consent: false,
        });
      }
      if (next && typeof navigator !== "undefined" && navigator.mediaDevices?.getUserMedia) {
        const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
        mediaStreamRef.current = stream;
        setVideoEnabled(true);
        window.setTimeout(() => {
          if (videoRef.current) {
            videoRef.current.srcObject = stream;
          }
        }, 50);
      } else {
        if (mediaStreamRef.current) {
          mediaStreamRef.current.getTracks().forEach((t) => t.stop());
          mediaStreamRef.current = null;
        }
        setVideoEnabled(false);
      }
    } catch {
      setPanelError("Camera permission denied or unavailable on this device.");
    }
  }

  function toggleVoiceDictation() {
    if (typeof window === "undefined") return;
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: new () => { lang: string; interimResults: boolean; onresult: (ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void; onend: () => void; start: () => void } }).SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => { lang: string; interimResults: boolean; onresult: (ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void; onend: () => void; start: () => void } }).webkitSpeechRecognition;

    if (!SpeechRec) {
      setPanelError("Browser SpeechRecognition API is not supported in this browser.");
      return;
    }
    if (listening) {
      setListening(false);
      return;
    }
    const rec = new SpeechRec();
    rec.lang = "en-US";
    rec.interimResults = false;
    setListening(true);
    rec.onresult = (event) => {
      const text = event.results[0]?.[0]?.transcript || "";
      if (text) {
        setReplyText((prev) => (prev ? `${prev} ${text}` : text));
      }
    };
    rec.onend = () => setListening(false);
    rec.start();
  }

  async function handleSendCandidateReply(e: React.FormEvent) {
    e.preventDefault();
    if (!interview || !replyText.trim() || sendingReply) return;
    setPanelError(null);
    setSendingReply(true);
    const msg = replyText.trim();
    setReplyText("");
    try {
      const decision = await api.interviewer.respond(interview.id, msg);
      speakMessage(decision.message);
      const refreshed = await api.transcripts.list(interview.id);
      setTranscript(refreshed);
      if (decision.approved_action === "advance_next_question" && onInterviewMutated) {
        await onInterviewMutated();
      }
    } catch (err) {
      setPanelError(err instanceof ApiError ? err.message : "Failed to send response.");
    } finally {
      setSendingReply(false);
    }
  }

  async function handleAskAssistant(e: React.FormEvent) {
    e.preventDefault();
    if (!assistantPrompt.trim() || assistantBusy) return;
    setPanelError(null);
    setAssistantBusy(true);
    const prompt = assistantPrompt.trim();
    setAssistantPrompt("");
    try {
      const created = await api.assistant.interact({
        question_id: questionId,
        interview_id: interview?.id ?? null,
        language,
        mode: assistantMode,
        prompt,
        editor_code: editorCode,
      });
      setAssistantHistory((prev) => [created, ...prev]);
    } catch (err) {
      setPanelError(err instanceof ApiError ? err.message : "Assistant request failed.");
    } finally {
      setAssistantBusy(false);
    }
  }

  async function handleAgentDecision(
    interactionId: string,
    action: "ACCEPT" | "REJECT" | "ROLLBACK",
  ) {
    try {
      const updated = await api.assistant.decide(interactionId, action);
      setAssistantHistory((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item)),
      );
      if (updated.active_editor_code != null) {
        onApplyAgentCode(updated.active_editor_code);
      }
    } catch (err) {
      setPanelError(err instanceof ApiError ? err.message : "Unable to apply decision.");
    }
  }

  const visibleTranscript = searchTerm.trim()
    ? transcript.filter((t) =>
        t.content.toLowerCase().includes(searchTerm.trim().toLowerCase()),
      )
    : transcript;

  return (
    <aside className="w-80 lg:w-96 shrink-0 border-l border-borderSubtle bg-panel flex flex-col min-h-0">
      {/* Top Mode Switcher */}
      <div className="h-10 shrink-0 border-b border-borderSubtle px-3 flex items-center justify-between">
        <div className="flex items-center gap-3 h-full text-xs font-medium">
          {interview && (
            <button
              type="button"
              onClick={() => setTab("interviewer")}
              className={`h-full border-b-2 flex items-center gap-1.5 transition ${
                tab === "interviewer"
                  ? "border-cyan-400 text-white"
                  : "border-transparent text-slate-400 hover:text-white"
              }`}
            >
              <BrainCircuit className="h-3.5 w-3.5 text-cyan-400" />
              AI Interviewer
            </button>
          )}
          {assistantAllowed && (
            <button
              type="button"
              onClick={() => setTab("assistant")}
              className={`h-full border-b-2 flex items-center gap-1.5 transition ${
                tab === "assistant"
                  ? "border-indigo-400 text-white"
                  : "border-transparent text-slate-400 hover:text-white"
              }`}
            >
              <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
              AI Assistant
            </button>
          )}
        </div>

        {interview && tab === "interviewer" && (
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => setTtsEnabled((v) => !v)}
              title="Toggle Voice TTS"
              className={`p-1 rounded ${
                ttsEnabled ? "text-cyan-300 bg-cyan-500/15" : "text-slate-500 hover:text-slate-300"
              }`}
            >
              {ttsEnabled ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5" />}
            </button>
            <button
              type="button"
              onClick={() => void toggleCameraConsent()}
              title="Optional Consent-Gated Video Preview"
              className={`p-1 rounded ${
                videoEnabled ? "text-emerald-300 bg-emerald-500/15" : "text-slate-500 hover:text-slate-300"
              }`}
            >
              {videoEnabled ? <Camera className="h-3.5 w-3.5" /> : <CameraOff className="h-3.5 w-3.5" />}
            </button>
          </div>
        )}
      </div>

      {panelError && (
        <div className="px-3 py-2 bg-rose-500/15 border-b border-rose-500/30 text-[11px] text-rose-200">
          {panelError}
        </div>
      )}

      {videoEnabled && (
        <div className="p-2.5 border-b border-borderSubtle bg-obsidian/70">
          <video
            ref={videoRef}
            autoPlay
            muted
            playsInline
            className="w-full h-28 object-cover rounded-lg border border-borderSubtle"
          />
          <div className="mt-1 text-[10px] text-slate-500">
            Opt-in local camera active · Zero emotion or facial inference used in scoring.
          </div>
        </div>
      )}

      {tab === "interviewer" && interview ? (
        <>
          <div className="px-3 py-2 border-b border-borderSubtle">
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Filter transcript turns..."
              className="w-full rounded-lg border border-borderSubtle bg-obsidian/70 px-2.5 py-1 text-[11px] text-slate-200 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
          </div>

          <div className="flex-1 overflow-y-auto p-3.5 space-y-3 text-xs">
            {visibleTranscript.map((entry) => (
              <div
                key={entry.id}
                className={`rounded-xl p-3 space-y-1 border ${
                  entry.speaker === "interviewer"
                    ? "border-cyan-500/30 bg-cyan-500/10 text-slate-200"
                    : entry.speaker === "candidate"
                      ? "border-indigo-500/30 bg-indigo-500/10 text-slate-100 ml-4"
                      : "border-borderSubtle bg-obsidian/60 text-slate-400 text-[11px]"
                }`}
              >
                <div className="flex items-center justify-between text-[10px] uppercase tracking-wider font-semibold">
                  <span
                    className={
                      entry.speaker === "interviewer"
                        ? "text-cyan-300"
                        : entry.speaker === "candidate"
                          ? "text-indigo-300"
                          : "text-slate-500"
                    }
                  >
                    {entry.speaker === "interviewer"
                      ? "MAITREYI"
                      : entry.speaker === "candidate"
                        ? "You"
                        : "Execution Marker"}
                  </span>
                  {entry.probe_intent && (
                    <span className="font-mono text-[9px] text-slate-400">
                      {entry.probe_intent}
                    </span>
                  )}
                </div>
                <div className="whitespace-pre-wrap leading-relaxed">
                  {entry.content}
                </div>
              </div>
            ))}

            {visibleTranscript.length === 0 && (
              <div className="text-center text-slate-500 py-8">
                Initializing interview context for {questionTitle}...
              </div>
            )}
          </div>

          <form
            onSubmit={handleSendCandidateReply}
            className="p-3 border-t border-borderSubtle bg-obsidian/60 space-y-2"
          >
            <textarea
              rows={2}
              value={replyText}
              onChange={(e) => setReplyText(e.target.value)}
              placeholder="Explain your complexity, invariants, and trade-offs..."
              className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-xs text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
            <div className="flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={toggleVoiceDictation}
                className={`px-2.5 py-1.5 rounded-lg border text-[11px] font-medium flex items-center gap-1 transition ${
                  listening
                    ? "border-rose-500/50 bg-rose-500/15 text-rose-200"
                    : "border-borderSubtle bg-surface text-slate-300 hover:text-white"
                }`}
              >
                {listening ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
                {listening ? "Stop Mic" : "Dictate"}
              </button>

              <button
                type="submit"
                disabled={sendingReply || !replyText.trim()}
                className="px-3.5 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-xs font-semibold text-slate-950 transition flex items-center gap-1.5"
              >
                {sendingReply ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Send className="h-3.5 w-3.5" />
                )}
                Reply
              </button>
            </div>
          </form>
        </>
      ) : (
        /* Controlled ASK / PLAN / AGENT Coding Assistant */
        <>
          <div className="px-3 py-2 border-b border-borderSubtle flex items-center justify-between bg-obsidian/40">
            <div className="flex items-center gap-1">
              {(["ASK", "PLAN", "AGENT"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setAssistantMode(m)}
                  className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition ${
                    assistantMode === m
                      ? "bg-indigo-600 text-white"
                      : "bg-surface text-slate-400 hover:text-white"
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
            <span className="text-[10px] text-slate-400">
              Target: {expectedComplexity.time}
            </span>
          </div>

          <div className="flex-1 overflow-y-auto p-3.5 space-y-3 text-xs">
            {latestResult && !interview && (
              <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 p-3 text-[11px] text-slate-200">
                Latest execution:{" "}
                <strong className="text-white">{latestResult.verdict}</strong> (
                {latestResult.passed_count}/{latestResult.total_count} passed in{" "}
                {latestResult.runtime_ms} ms).
              </div>
            )}

            {assistantHistory.length === 0 ? (
              <div className="rounded-xl border border-borderSubtle bg-surface/60 p-3.5 text-slate-400 leading-relaxed space-y-1.5">
                <div className="flex items-center gap-1.5 font-semibold text-indigo-300">
                  <Bot className="h-4 w-4" />
                  Controlled Coding Assistant
                </div>
                <p>
                  • <strong>ASK:</strong> Clarify language syntax, APIs, or errors.
                </p>
                <p>
                  • <strong>PLAN:</strong> Decompose invariants without spoiling code.
                </p>
                <p>
                  • <strong>AGENT:</strong> Preview unified diff &amp; explicitly
                  approve or roll back editor changes.
                </p>
              </div>
            ) : (
              assistantHistory.map((item) => (
                <div
                  key={item.id}
                  className="rounded-xl border border-borderSubtle bg-surface/80 p-3 space-y-2"
                >
                  <div className="flex items-center justify-between text-[10px]">
                    <span className="px-1.5 py-0.5 rounded bg-indigo-500/20 text-indigo-300 font-semibold">
                      {item.mode}
                    </span>
                    <span className="font-mono text-slate-400">{item.decision}</span>
                  </div>
                  <div className="text-[11px] text-slate-400 italic">
                    &ldquo;{item.user_prompt}&rdquo;
                  </div>
                  <div className="whitespace-pre-wrap text-slate-200 leading-relaxed">
                    {item.assistant_response}
                  </div>
                  {item.diff_unified && (
                    <pre className="rounded-lg border border-borderSubtle bg-obsidian p-2 font-mono text-[10px] text-cyan-200 overflow-x-auto whitespace-pre">
                      {item.diff_unified}
                    </pre>
                  )}
                  {item.mode === "AGENT" && item.decision === "PENDING" && (
                    <div className="flex items-center gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() => void handleAgentDecision(item.id, "ACCEPT")}
                        className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-[11px] font-semibold text-white flex items-center gap-1"
                      >
                        <Check className="h-3 w-3" />
                        Accept Diff
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleAgentDecision(item.id, "REJECT")}
                        className="px-2.5 py-1 rounded-lg border border-borderSubtle bg-obsidian hover:bg-slate-800 text-[11px] text-slate-300 flex items-center gap-1"
                      >
                        <X className="h-3 w-3" />
                        Reject
                      </button>
                    </div>
                  )}
                  {item.mode === "AGENT" && item.decision === "ACCEPTED" && (
                    <button
                      type="button"
                      onClick={() => void handleAgentDecision(item.id, "ROLLBACK")}
                      className="px-2.5 py-1 rounded-lg border border-amber-500/40 bg-amber-500/10 text-[11px] text-amber-200 flex items-center gap-1"
                    >
                      <RotateCcw className="h-3 w-3" />
                      Rollback Change
                    </button>
                  )}
                </div>
              ))
            )}
          </div>

          <form
            onSubmit={handleAskAssistant}
            className="p-3 border-t border-borderSubtle bg-obsidian/60 space-y-2"
          >
            <textarea
              rows={2}
              value={assistantPrompt}
              onChange={(e) => setAssistantPrompt(e.target.value)}
              placeholder={`Ask ${assistantMode} assistant about ${questionTitle}...`}
              className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-xs text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
            />
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={assistantBusy || !assistantPrompt.trim()}
                className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-xs font-semibold text-white transition flex items-center gap-1.5"
              >
                {assistantBusy ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Sparkles className="h-3.5 w-3.5" />
                )}
                Run {assistantMode}
              </button>
            </div>
          </form>
        </>
      )}
    </aside>
  );
}
