import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  createSampleSession,
  createUploadSession,
  deleteSession,
  fetchSamples,
  runQuery,
} from "./api/client";
import type { QueryResponse, SampleInfo, SessionResponse } from "./api/types";
import { AnswerCard } from "./components/AnswerCard";
import { AskBox } from "./components/AskBox";
import { ChartPanel } from "./components/ChartPanel";
import { DataSourcePanel } from "./components/DataSourcePanel";
import { HistoryPanel } from "./components/HistoryPanel";
import { ResultsTable } from "./components/ResultsTable";
import { SchemaPanel } from "./components/SchemaPanel";
import { ThemeMenu } from "./components/ThemeMenu";
import {
  applyThemePreferences,
  getDefaultThemePreferences,
  loadThemePreferences,
  saveThemePreferences,
  ThemePreferences,
} from "./theme/applyTheme";

export function App() {
  const [themePrefs, setThemePrefs] = useState<ThemePreferences>(() => loadThemePreferences());
  const [samples, setSamples] = useState<SampleInfo[]>([]);
  const [session, setSession] = useState<SessionResponse | null>(null);
  const [sourceLoading, setSourceLoading] = useState(false);
  const [sourceError, setSourceError] = useState<string | null>(null);

  const [question, setQuestion] = useState("");
  const [lastQuestion, setLastQuestion] = useState("");
  const [queryLoading, setQueryLoading] = useState(false);
  const [result, setResult] = useState<QueryResponse | null>(null);
  const [history, setHistory] = useState<string[]>([]);

  const activeRequestRef = useRef<AbortController | null>(null);

  useEffect(() => {
    applyThemePreferences(themePrefs);
    saveThemePreferences(themePrefs);
  }, [themePrefs]);

  useEffect(() => {
    const controller = new AbortController();
    fetchSamples(controller.signal)
      .then((list) => setSamples(list))
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setSourceError(err instanceof ApiError ? err.message : "Failed to load sample list.");
      });
    return () => {
      controller.abort();
      activeRequestRef.current?.abort();
    };
  }, []);

  const startNewController = () => {
    activeRequestRef.current?.abort();
    const controller = new AbortController();
    activeRequestRef.current = controller;
    return controller;
  };

  const handleSelectSample = async (sampleId: string) => {
    const controller = startNewController();
    setSourceLoading(true);
    setSourceError(null);
    try {
      const nextSession = await createSampleSession(sampleId, controller.signal);
      setSession(nextSession);
      setResult(null);
      setHistory([]);
      setQuestion("");
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      setSourceError(err instanceof ApiError ? err.message : "Failed to load sample database.");
    } finally {
      setSourceLoading(false);
    }
  };

  const handleUploadFiles = async (files: File[]) => {
    const controller = startNewController();
    setSourceLoading(true);
    setSourceError(null);
    try {
      const nextSession = await createUploadSession(files, controller.signal);
      setSession(nextSession);
      setResult(null);
      setHistory([]);
      setQuestion("");
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      setSourceError(err instanceof ApiError ? err.message : "Failed to upload files.");
    } finally {
      setSourceLoading(false);
    }
  };

  const handleAsk = async (qText: string) => {
    if (!session) return;
    const trimmed = qText.trim();
    if (!trimmed) return;

    const controller = startNewController();
    setQueryLoading(true);
    setLastQuestion(trimmed);

    try {
      const resp = await runQuery(session.session_id, trimmed, history, controller.signal);
      setResult(resp);
      setHistory((prev) => (prev[prev.length - 1] === trimmed ? prev : [...prev, trimmed]));
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      const msg = err instanceof ApiError ? err.message : "Unable to run query.";
      setResult({
        status: "error",
        message: msg,
        columns: [],
        rows: [],
        row_count: 0,
        truncated: false,
        metrics: { latency_s: 0, attempts: 0, sql_retries: 0 },
      });
    } finally {
      setQueryLoading(false);
    }
  };

  const handleResetSession = async () => {
    if (!session) return;
    const sid = session.session_id;
    const controller = startNewController();
    try {
      await deleteSession(sid, controller.signal);
    } catch {
      // Even if session already expired on server, reset local UI state
    }
    setSession(null);
    setResult(null);
    setHistory([]);
    setQuestion("");
    setSourceError(null);
  };

  const themeVersion = `${themePrefs.presetId}:${themePrefs.accentOverride ?? ""}:${themePrefs.density}`;

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            QL
          </span>
          <div>
            <h1 className="brand-title">AskQL</h1>
            <div className="brand-sub">Natural-language SQL analyst</div>
          </div>
        </div>

        <div className="header-actions">
          <ThemeMenu
            prefs={themePrefs}
            onChange={setThemePrefs}
            onReset={() => setThemePrefs(getDefaultThemePreferences())}
          />
        </div>
      </header>

      <main className="app-main">
        <aside className="sidebar" aria-label="Data and schema">
          <DataSourcePanel
            samples={samples}
            loading={sourceLoading}
            error={sourceError}
            onUploadFiles={handleUploadFiles}
            onSelectSample={handleSelectSample}
          />

          {session && <SchemaPanel tables={session.tables} />}

          <HistoryPanel
            history={history}
            hasSession={Boolean(session)}
            disabled={queryLoading || sourceLoading}
            onSelectQuestion={(q) => {
              setQuestion(q);
              void handleAsk(q);
            }}
            onClearHistory={() => setHistory([])}
            onResetSession={() => void handleResetSession()}
          />
        </aside>

        <section className="workspace" aria-label="Query workspace">
          <AskBox
            question={question}
            onChange={setQuestion}
            onSubmit={(q) => void handleAsk(q)}
            exampleQuestions={session?.example_questions ?? []}
            loading={queryLoading}
            disabled={!session || sourceLoading}
          />

          {result && (
            <AnswerCard
              result={result}
              onRetry={lastQuestion ? () => void handleAsk(lastQuestion) : undefined}
            />
          )}

          {result && result.status === "ok" && (
            <div className="results-stack">
              <ChartPanel
                spec={result.chart}
                columns={result.columns}
                rows={result.rows}
                themeVersion={themeVersion}
              />
              <ResultsTable
                columns={result.columns}
                rows={result.rows}
                rowCount={result.row_count}
                truncated={result.truncated}
              />
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

export default App;
