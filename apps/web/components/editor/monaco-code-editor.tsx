"use client";

import React from "react";
import Editor from "@monaco-editor/react";
import type { SupportedLanguage } from "@/types/api";

const MONACO_LANGUAGE_MAP: Record<SupportedLanguage, string> = {
  python: "python",
  javascript: "javascript",
  java: "java",
  cpp: "cpp",
};

interface MonacoCodeEditorProps {
  language: SupportedLanguage;
  value: string;
  onChange: (nextValue: string) => void;
  onShortcutRun?: () => void;
}

export function MonacoCodeEditor({
  language,
  value,
  onChange,
  onShortcutRun,
}: MonacoCodeEditorProps) {
  return (
    <Editor
      height="100%"
      theme="vs-dark"
      language={MONACO_LANGUAGE_MAP[language] || "python"}
      value={value}
      onChange={(val) => onChange(val ?? "")}
      onMount={(editor, monaco) => {
        if (onShortcutRun) {
          editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => {
            onShortcutRun();
          });
        }
      }}
      options={{
        fontSize: 14,
        fontFamily:
          "JetBrains Mono, Fira Code, Cascadia Code, Consolas, monospace",
        minimap: { enabled: false },
        scrollBeyondLastLine: false,
        automaticLayout: true,
        tabSize: language === "python" ? 4 : 2,
        padding: { top: 14, bottom: 14 },
        lineNumbersMinChars: 3,
        renderLineHighlight: "all",
        smoothScrolling: true,
      }}
    />
  );
}
