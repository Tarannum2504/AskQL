import { FormEvent, KeyboardEvent } from "react";

const MAX_QUESTION_CHARS = 500;

interface AskBoxProps {
  question: string;
  onChange: (value: string) => void;
  onSubmit: (questionText: string) => void;
  exampleQuestions: string[];
  loading: boolean;
  disabled: boolean;
}

export function AskBox({
  question,
  onChange,
  onSubmit,
  exampleQuestions,
  loading,
  disabled,
}: AskBoxProps) {
  const trimmed = question.trim();
  const overLimit = question.length > MAX_QUESTION_CHARS;
  const canSend = !disabled && !loading && trimmed.length > 0 && !overLimit;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (canSend) {
      onSubmit(trimmed);
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (canSend) {
        onSubmit(trimmed);
      }
    }
  };

  return (
    <section className="card" aria-label="Ask a question">
      <h2 className="card-title">Ask your data</h2>

      {exampleQuestions.length > 0 && (
        <div className="chips-row" style={{ marginBottom: "var(--space-sm)" }}>
          {exampleQuestions.map((ex) => (
            <button
              key={ex}
              type="button"
              className="chip-btn"
              disabled={disabled || loading}
              onClick={() => {
                onChange(ex);
                onSubmit(ex);
              }}
            >
              {ex}
            </button>
          ))}
        </div>
      )}

      <form className="ask-form" onSubmit={handleSubmit}>
        <textarea
          className="ask-textarea"
          aria-label="Question input"
          placeholder={
            disabled
              ? "Select a sample database or upload a file to start..."
              : "Ask a question in plain English (Enter to send, Shift+Enter for newline)..."
          }
          value={question}
          disabled={disabled || loading}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
        />

        <div className="ask-footer">
          <span className={`char-counter ${overLimit ? "over" : ""}`}>
            {question.length} / {MAX_QUESTION_CHARS}
          </span>
          <button type="submit" className="btn btn-primary" disabled={!canSend}>
            {loading ? "Running..." : "Ask"}
          </button>
        </div>
      </form>
    </section>
  );
}
