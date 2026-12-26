import { useState } from "react";
import type { QueryResponse } from "../api/types";

interface AnswerCardProps {
  result: QueryResponse;
  onRetry?: () => void;
}

export function AnswerCard({ result, onRetry }: AnswerCardProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    if (!result.sql) return;
    try {
      await navigator.clipboard.writeText(result.sql);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard API unavailable
    }
  };

  if (result.status === "needs_clarification") {
    return (
      <section className="card answer-card status-needs_clarification" aria-label="Clarification needed">
        <h2 className="card-title">
          <span>Needs clarification</span>
          <span className="badge badge-warn">Clarify</span>
        </h2>
        <p style={{ margin: 0 }}>{result.message || "Could you clarify your question?"}</p>
      </section>
    );
  }

  if (result.status === "refused") {
    return (
      <section className="card answer-card status-refused" aria-label="Query refused">
        <h2 className="card-title">
          <span>Query not permitted</span>
          <span className="badge">Read-only policy</span>
        </h2>
        <p style={{ margin: 0 }}>
          {result.message || "Query blocked by safety policy. Only read-only SELECT queries are permitted."}
        </p>
      </section>
    );
  }

  if (result.status === "error") {
    return (
      <section className="card answer-card status-error" role="alert" aria-label="Query error">
        <h2 className="card-title">
          <span>Query error</span>
          <span className="badge badge-error">Error</span>
        </h2>
        <p style={{ marginTop: 0 }}>{result.message || "Something went wrong while running your query."}</p>
        {onRetry && (
          <button type="button" className="btn btn-primary btn-sm" onClick={onRetry}>
            Retry
          </button>
        )}
      </section>
    );
  }

  const conf = (result.confidence || "UNKNOWN").toUpperCase();
  const confClass =
    conf === "HIGH" ? "badge-ok" : conf === "MEDIUM" ? "badge-warn" : conf === "LOW" ? "badge-error" : "";

  return (
    <section className="card answer-card status-ok" aria-label="Query answer">
      <h2 className="card-title">
        <span>Answer</span>
        <span className="answer-meta" style={{ marginTop: 0 }}>
          {result.confidence && <span className={`badge ${confClass}`}>{conf} confidence</span>}
          {result.query_type && <span className="badge badge-accent">{result.query_type}</span>}
          <span className="badge">{result.metrics.latency_s.toFixed(2)}s</span>
        </span>
      </h2>

      {result.explanation && <p style={{ marginTop: 0 }}>{result.explanation}</p>}

      {result.sql && (
        <div className="sql-block-wrap">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
            <span className="muted" style={{ fontSize: "0.75rem", fontWeight: 600 }}>
              SQL
            </span>
            <button
              type="button"
              className="btn btn-sm"
              aria-label="Copy SQL"
              onClick={handleCopy}
            >
              {copied ? "Copied" : "Copy SQL"}
            </button>
          </div>
          <pre className="sql-pre">
            <code>{result.sql}</code>
          </pre>
        </div>
      )}
    </section>
  );
}
