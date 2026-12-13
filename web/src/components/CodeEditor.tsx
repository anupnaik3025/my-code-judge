import { useEffect, useState } from "react";
import Editor, { loader } from "@monaco-editor/react";

import type { SupportedLanguage } from "../types";

const isTestEnv = typeof import.meta.env !== "undefined" && import.meta.env.MODE === "test";

interface CodeEditorProps {
  value: string;
  language: SupportedLanguage;
  theme: "dark" | "light";
  onChange: (next: string) => void;
  height?: string;
}

export function CodeEditor({ value, language, theme, onChange, height = "420px" }: CodeEditorProps) {
  const [monacoReady, setMonacoReady] = useState(false);

  useEffect(() => {
    if (isTestEnv || monacoReady) return;
    let active = true;
    Promise.all([
      import("monaco-editor/esm/vs/editor/editor.main.js"),
      import("monaco-editor/esm/vs/editor/editor.worker?worker"),
      import("monaco-editor/esm/vs/language/typescript/ts.worker?worker"),
    ])
      .then(([monacoMod, editorWorkerMod, tsWorkerMod]) => {
        if (!active) return;
        const EditorWorker = editorWorkerMod.default;
        const TsWorker = tsWorkerMod.default;
        (window as unknown as { MonacoEnvironment?: unknown }).MonacoEnvironment = {
          getWorker(_: unknown, label: string) {
            if (label === "typescript" || label === "javascript") {
              return new TsWorker();
            }
            return new EditorWorker();
          },
        };
        loader.config({ monaco: monacoMod as unknown as Parameters<typeof loader.config>[0]["monaco"] });
        setMonacoReady(true);
      })
      .catch(() => {
        // Fallback textarea stays interactive if Monaco fails to initialize in headless/restricted modes.
      });

    return () => {
      active = false;
    };
  }, [monacoReady]);

  if (isTestEnv || !monacoReady) {
    return (
      <textarea
        aria-label="Code editor"
        className="fallback-editor"
        style={{ height }}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    );
  }

  return (
    <Editor
      height={height}
      language={language}
      theme={theme === "dark" ? "vs-dark" : "vs"}
      value={value}
      onChange={(next) => onChange(next ?? "")}
      options={{
        minimap: { enabled: false },
        fontSize: 13.5,
        fontFamily: "'JetBrains Mono', monospace",
        lineNumbers: "on",
        scrollBeyondLastLine: false,
        automaticLayout: true,
        tabSize: 4,
        padding: { top: 12, bottom: 12 },
      }}
    />
  );
}
