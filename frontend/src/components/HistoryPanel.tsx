interface HistoryPanelProps {
  history: string[];
  hasSession: boolean;
  disabled: boolean;
  onSelectQuestion: (q: string) => void;
  onClearHistory: () => void;
  onResetSession: () => void;
}

export function HistoryPanel({
  history,
  hasSession,
  disabled,
  onSelectQuestion,
  onClearHistory,
  onResetSession,
}: HistoryPanelProps) {
  return (
    <section className="card" aria-label="Session history">
      <div className="card-title">
        <span>History</span>
        <div style={{ display: "flex", gap: 6 }}>
          {history.length > 0 && (
            <button
              type="button"
              className="btn btn-sm"
              disabled={disabled}
              onClick={onClearHistory}
            >
              Clear
            </button>
          )}
          {hasSession && (
            <button
              type="button"
              className="btn btn-sm btn-danger"
              disabled={disabled}
              onClick={onResetSession}
            >
              Reset session
            </button>
          )}
        </div>
      </div>

      {history.length === 0 ? (
        <p className="muted" style={{ margin: 0 }}>
          No questions asked in this session yet.
        </p>
      ) : (
        <ul className="history-list">
          {history.map((item, idx) => (
            <li key={`${idx}-${item}`}>
              <button
                type="button"
                className="history-btn"
                disabled={disabled}
                onClick={() => onSelectQuestion(item)}
              >
                {item}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
