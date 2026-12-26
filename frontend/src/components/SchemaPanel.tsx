import { useState } from "react";
import type { TableSchema } from "../api/types";

interface SchemaPanelProps {
  tables: TableSchema[];
}

export function SchemaPanel({ tables }: SchemaPanelProps) {
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  const toggle = (name: string) => {
    setExpanded((prev) => ({ ...prev, [name]: !prev[name] }));
  };

  return (
    <section className="card" aria-label="Database schema">
      <h2 className="card-title">
        <span>Schema</span>
        <span className="badge">{tables.length} table{tables.length === 1 ? "" : "s"}</span>
      </h2>

      {tables.map((table) => {
        const isOpen = Boolean(expanded[table.name]);
        return (
          <div key={table.name} className="schema-table">
            <div className="schema-table-head">
              <span>{table.name}</span>
              <span className="badge">{table.rows.toLocaleString()} rows</span>
            </div>

            <ul className="col-list">
              {table.columns.map((col) => (
                <li key={col.name} className="col-item">
                  <span className="col-name">{col.name}</span>
                  <span className="col-meta">
                    <span className="badge">{col.type}</span>
                    {col.primary_key && <span className="badge badge-accent">PK</span>}
                    {col.not_null && <span className="badge">NN</span>}
                    {col.foreign_key && (
                      <span className="badge badge-ok" title={`References ${col.foreign_key}`}>
                        FK → {col.foreign_key}
                      </span>
                    )}
                  </span>
                </li>
              ))}
            </ul>

            {table.sample_rows.length > 0 && (
              <div className="sample-toggle">
                <button
                  type="button"
                  className="btn btn-sm"
                  aria-expanded={isOpen}
                  onClick={() => toggle(table.name)}
                >
                  {isOpen ? "Hide sample rows" : `Sample rows (${table.sample_rows.length})`}
                </button>
                {isOpen && (
                  <div className="mini-table-wrap">
                    <table className="mini-table">
                      <thead>
                        <tr>
                          {table.columns.map((c) => (
                            <th key={c.name}>{c.name}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {table.sample_rows.map((row, rIdx) => (
                          <tr key={rIdx}>
                            {row.map((cell, cIdx) => (
                              <td key={cIdx}>{cell === null || cell === undefined ? "NULL" : String(cell)}</td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })}
    </section>
  );
}
