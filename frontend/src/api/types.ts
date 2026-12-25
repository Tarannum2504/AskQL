export interface ColumnSchema {
  name: string;
  type: string;
  primary_key: boolean;
  not_null: boolean;
  foreign_key: string | null;
}

export interface TableSchema {
  name: string;
  rows: number;
  columns: ColumnSchema[];
  sample_rows: unknown[][];
}

export interface SessionResponse {
  session_id: string;
  expires_in_s: number;
  tables: TableSchema[];
  example_questions: string[];
}

export interface SampleInfo {
  id: string;
  title: string;
  description: string;
  tables: string[];
}

export interface QueryMetrics {
  latency_s: number;
  attempts: number;
  sql_retries: number;
}

export type ChartType = "metric" | "bar" | "line" | "pie" | "scatter" | "histogram";

export interface ChartSpec {
  type: ChartType | null;
  reason?: string;
  value?: string;
  x?: string;
  y?: string;
  sort_by?: string;
  sort_order?: "asc" | "desc";
  max_categories?: number;
  truncated_categories?: boolean;
  max_points?: number;
  truncated_points?: boolean;
}

export type QueryStatus = "ok" | "needs_clarification" | "refused" | "error";

export interface QueryResponse {
  status: QueryStatus;
  message?: string | null;
  sql?: string | null;
  explanation?: string | null;
  confidence?: string | null;
  query_type?: string | null;
  columns: string[];
  rows: unknown[][];
  row_count: number;
  truncated: boolean;
  chart?: ChartSpec | null;
  metrics: QueryMetrics;
}
