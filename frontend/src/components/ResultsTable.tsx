import { useEffect, useState } from "react";

export const PAGE_SIZE = 25;

interface ResultsTableProps {
  columns: string[];
  rows: unknown[][];
  rowCount: number;
  truncated: boolean;
}

function escapeCsvCell(val: unknown): string {
  if (val === null || val === undefined) return "";
  const str = String(val);
  if (/[",\n\r]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

export function buildCsvContent(columns: string[], rows: unknown[][]): string {
  const header = columns.map(escapeCsvCell).join(",");
  const body = rows.map((row) => row.map(escapeCsvCell).join(",")).join("\n");
  return body ? `${header}\n${body}` : header;
}

export function ResultsTable({ columns, rows, rowCount, truncated }: ResultsTableProps) {
  const [page, setPage] = useState(1);

  useEffect(() => {
    setPage(1);
  }, [columns, rows]);

  const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const startIdx = (safePage - 1) * PAGE_SIZE;
  const pageRows = rows.slice(startIdx, startIdx + PAGE_SIZE);

  const handleDownloadCsv = () => {
    const csv = buildCsvContent(columns, rows);
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "askql_results.csv";
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  return (
    <section className="card" aria-label="Query results table">
      <div className="table-toolbar">
        <div>
          <h3 className="card-title" style={{ marginBottom: 2 }}>
            Results
          </h3>
          <span className="muted">
            {truncated
              ? `Showing first ${rows.length} of ${rowCount} rows`
              : `${rowCount} row${rowCount === 1 ? "" : "s"}`}
          </span>
        </div>

        <button
          type="button"
          className="btn btn-sm"
          disabled={columns.length === 0 || rows.length === 0}
          onClick={handleDownloadCsv}
        >
          Download CSV
        </button>
      </div>

      {rows.length === 0 ? (
        <p className="muted" style={{ margin: 0 }}>
          Query returned 0 rows.
        </p>
      ) : (
        <>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  {columns.map((col, idx) => (
                    <th key={`${col}-${idx}`}>{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {pageRows.map((row, rIdx) => (
                  <tr key={startIdx + rIdx}>
                    {columns.map((_, cIdx) => {
                      const val = row[cIdx];
                      return (
                        <td key={cIdx}>
                          {val === null || val === undefined ? (
                            <span className="muted">NULL</span>
                          ) : (
                            String(val)
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className="pagination-bar" aria-label="Table pagination">
              <span className="muted">
                Page {safePage} of {totalPages}
              </span>
              <div style={{ display: "flex", gap: "var(--space-xs)" }}>
                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={safePage <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Previous
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={safePage >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
