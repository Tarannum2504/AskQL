import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  checkHealth,
  createSampleSession,
  createUploadSession,
  deleteSession,
  fetchSamples,
  runQuery,
} from "./api/client";
import type { QueryResponse, SampleInfo, SessionResponse } from "./api/types";
import { AnswerCard } from "./components/AnswerCard";
import { AskBox } from "./components/AskBox";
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

const ChartPanel = lazy(() =>
  import("./components/ChartPanel").then((m) => ({ default: m.ChartPanel }))
);

type ServerStatus = "checking" | "healthy" | "unavailable";
type SessionSource = { kind: "sample"; sampleId: string } | { kind: "upload" };

export interface AppProps {
  healthRetryMs?: number;
  healthBudgetMs?: number;
}

export function App({ healthRetryMs = 3000, healthBudgetMs = 90_000 }: AppProps) {
  const [themePrefs, setThemePrefs] = useState<ThemePreferences>(() => loadThemePreferences());
  const [serverStatus, setServerStatus] = useState<ServerStatus>("checking");
  const [healthAttempt, setHealthAttempt] = useState(0);

  const [samples, setSamples] = useState<SampleInfo[]>([]);
  const [session, setSession] = useState<SessionResponse | null>(null);
  const [sessionSource, setSessionSource] = useState<SessionSource | null>(null);
  const [sessionExpired, setSessionExpired] = useState(false);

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
    let cancelled = false;
    const deadline = Date.now() + healthBudgetMs;

    const pollHealth = async () => {
      setServerStatus("checking");
      while (!cancelled) {
        try {
          await checkHealth(controller.signal);
          if (cancelled) return;
          setServerStatus("healthy");
          try {
            const list = await fetchSamples(controller.signal);
            if (!cancelled) setSamples(list);
          } catch (err) {
            if (err instanceof DOMException && err.name === "AbortError") return;
            if (!cancelled) {
              setSourceError(
                err instanceof ApiError ? err.message : "Failed to load sample list."
              );
            }
          }
          return;
        } catch (err) {
          if (cancelled || (err instanceof DOMException && err.name === "AbortError")) {
            return;
          }
          if (Date.now() + healthRetryMs > deadline) {
            if (!cancelled) setServerStatus("unavailable");
            return;
          }
          await new Promise<void>((resolve) => {
            const timer = setTimeout(resolve, healthRetryMs);
            controller.signal.addEventListener(
              "abort",
              () => {
                clearTimeout(timer);
                resolve();
              },
              { once: true }
            );
          });
        }
      }
    };

    void pollHealth();

    return () => {
      cancelled = true;
      controller.abort();
      activeRequestRef.current?.abort();
    };
  }, [healthAttempt, healthBudgetMs, healthRetryMs]);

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
    setSessionExpired(false);
    try {
      const nextSession = await createSampleSession(sampleId, controller.signal);
      setSession(nextSession);
      setSessionSource({ kind: "sample", sampleId });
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
    setSessionExpired(false);
    try {
      const nextSession = await createUploadSession(files, controller.signal);
      setSession(nextSession);
      setSessionSource({ kind: "upload" });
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

  const handleBackToDataChoice = useCallback(() => {
    setSessionExpired(false);
    setSession(null);
    setSessionSource(null);
    setResult(null);
    setHistory([]);
    setQuestion("");
    setSourceError(null);
  }, []);

  const handleAsk = async (qText: string) => {
    if (!session) return;
    const trimmed = qText.trim();
    if (!trimmed) return;

    const controller = startNewController();
    setQueryLoading(true);
    setLastQuestion(trimmed);

    const recordSuccess = (resp: QueryResponse) => {
      setResult(resp);
      setHistory((prev) => (prev[prev.length - 1] === trimmed ? prev : [...prev, trimmed]));
    };

    try {
      const resp = await runQuery(session.session_id, trimmed, history, controller.signal);
      recordSuccess(resp);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;

      if (err instanceof ApiError && err.status === 404) {
        if (sessionSource?.kind === "sample") {
          try {
            const recreated = await createSampleSession(
              sessionSource.sampleId,
              controller.signal
            );
            setSession(recreated);
            const retryResp = await runQuery(
              recreated.session_id,
              trimmed,
              history,
              controller.signal
            );
            recordSuccess(retryResp);
            return;
          } catch (retryErr) {
            if (retryErr instanceof DOMException && retryErr.name === "AbortError") return;
            const retryMsg =
              retryErr instanceof ApiError ? retryErr.message : "Unable to run query.";
            setResult({
              status: "error",
              message: retryMsg,
              columns: [],
              rows: [],
              row_count: 0,
              truncated: false,
              metrics: { latency_s: 0, attempts: 0, sql_retries: 0 },
            });
            return;
          }
        }

        // Upload session expired: show dedicated card, never loop
        setSession(null);
        setResult(null);
        setSessionExpired(true);
        return;
      }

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
    handleBackToDataChoice();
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

      {serverStatus === "checking" && (
        <div
          className="card"
          role="status"
          aria-live="polite"
          style={{
            margin: "var(--space-md) var(--space-lg) 0",
            borderLeft: "4px solid var(--primary)",
          }}
        >
          Waking up the server, this can take about a minute
        </div>
      )}

      {serverStatus === "unavailable" && (
        <div
          className="error-banner"
          role="alert"
          style={{ margin: "var(--space-md) var(--space-lg) 0" }}
        >
          <span>Server did not respond in time. Please try again.</span>
          <button
            type="button"
            className="btn btn-sm btn-primary"
            onClick={() => setHealthAttempt((n) => n + 1)}
          >
            Retry
          </button>
        </div>
      )}

      <main className="app-main">
        <aside className="sidebar" aria-label="Data and schema">
          <DataSourcePanel
            samples={samples}
            loading={sourceLoading}
            disabled={serverStatus !== "healthy"}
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
            disabled={!session || sourceLoading || serverStatus !== "healthy"}
          />

          {sessionExpired && (
            <section
              className="card answer-card status-needs_clarification"
              role="alert"
              aria-label="Session expired"
            >
              <h2 className="card-title">
                <span>Session expired</span>
                <span className="badge badge-warn">Expired</span>
              </h2>
              <p style={{ marginTop: 0 }}>
                Your session expired (the server restarts when idle). Please upload your files again.
              </p>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={handleBackToDataChoice}
              >
                Back to data choice
              </button>
            </section>
          )}

          {result && (
            <AnswerCard
              result={result}
              onRetry={lastQuestion ? () => void handleAsk(lastQuestion) : undefined}
            />
          )}

          {result && result.status === "ok" && (
            <div className="results-stack">
              <Suspense
                fallback={
                  <section className="card" aria-label="Chart loading">
                    <p className="muted" style={{ margin: 0 }}>
                      Loading chart...
                    </p>
                  </section>
                }
              >
                <ChartPanel
                  spec={result.chart}
                  columns={result.columns}
                  rows={result.rows}
                  themeVersion={themeVersion}
                />
              </Suspense>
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
