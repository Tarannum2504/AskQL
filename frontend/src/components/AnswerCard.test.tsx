import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { QueryResponse } from "../api/types";
import { AnswerCard } from "./AnswerCard";

const baseMetrics = { latency_s: 1.25, attempts: 1, sql_retries: 0 };

describe("AnswerCard variants", () => {
  it("renders ok card with SQL, explanation, confidence, query type and latency", () => {
    const resp: QueryResponse = {
      status: "ok",
      sql: "SELECT COUNT(*) AS n FROM buses;",
      explanation: "Counts all buses.",
      confidence: "HIGH",
      query_type: "aggregation",
      columns: ["n"],
      rows: [[10]],
      row_count: 1,
      truncated: false,
      metrics: baseMetrics,
    };

    render(<AnswerCard result={resp} />);
    expect(screen.getByText("Counts all buses.")).toBeInTheDocument();
    expect(screen.getByText("SELECT COUNT(*) AS n FROM buses;")).toBeInTheDocument();
    expect(screen.getByText("HIGH confidence")).toBeInTheDocument();
    expect(screen.getByText("aggregation")).toBeInTheDocument();
    expect(screen.getByText("1.25s")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Copy SQL" })).toBeInTheDocument();
  });

  it("renders needs_clarification card", () => {
    render(
      <AnswerCard
        result={{
          status: "needs_clarification",
          message: "Which table did you mean?",
          columns: [],
          rows: [],
          row_count: 0,
          truncated: false,
          metrics: baseMetrics,
        }}
      />
    );
    expect(screen.getByText("Needs clarification")).toBeInTheDocument();
    expect(screen.getByText("Which table did you mean?")).toBeInTheDocument();
  });

  it("renders refused card", () => {
    render(
      <AnswerCard
        result={{
          status: "refused",
          message: "Only read-only SELECT queries are permitted.",
          columns: [],
          rows: [],
          row_count: 0,
          truncated: false,
          metrics: baseMetrics,
        }}
      />
    );
    expect(screen.getByText("Query not permitted")).toBeInTheDocument();
    expect(screen.getByText("Only read-only SELECT queries are permitted.")).toBeInTheDocument();
  });

  it("renders error card with Retry button", async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();

    render(
      <AnswerCard
        result={{
          status: "error",
          message: "Timeout reached.",
          columns: [],
          rows: [],
          row_count: 0,
          truncated: false,
          metrics: baseMetrics,
        }}
        onRetry={onRetry}
      />
    );

    expect(screen.getByText("Timeout reached.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});
