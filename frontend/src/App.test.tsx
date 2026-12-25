import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

describe("AskQL full flow", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("selects a sample, asks a question, and renders answer and chart", async () => {
    const user = userEvent.setup();

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/samples")) {
        return {
          ok: true,
          status: 200,
          json: async () => [
            {
              id: "smart_bus",
              title: "Smart Bus Fleet (Demo)",
              description: "10 buses, 25 students, and 10 alerts.",
              tables: ["buses", "students", "alerts"],
            },
          ],
        };
      }
      if (url.endsWith("/api/sessions/sample")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            session_id: "sess-123",
            expires_in_s: 1800,
            tables: [
              {
                name: "buses",
                rows: 10,
                columns: [
                  { name: "bus_id", type: "INTEGER", primary_key: true, not_null: true, foreign_key: null },
                  { name: "route", type: "TEXT", primary_key: false, not_null: true, foreign_key: null },
                  { name: "occupied_seats", type: "INTEGER", primary_key: false, not_null: true, foreign_key: null },
                ],
                sample_rows: [[1, "Route A", 32]],
              },
            ],
            example_questions: ["How many rows are in buses?"],
          }),
        };
      }
      if (url.endsWith("/api/query")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            status: "ok",
            sql: "SELECT route, occupied_seats FROM buses;",
            explanation: "Shows occupied seats per route.",
            confidence: "HIGH",
            query_type: "select",
            columns: ["route", "occupied_seats"],
            rows: [
              ["Route A", 32],
              ["Route B", 28],
            ],
            row_count: 2,
            truncated: false,
            chart: { type: "bar", x: "route", y: "occupied_seats" },
            metrics: { latency_s: 0.42, attempts: 1, sql_retries: 0 },
          }),
        };
      }
      throw new Error(`Unexpected fetch: ${url}`);
    });

    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    const sampleBtn = await screen.findByText("Smart Bus Fleet (Demo)");
    await user.click(sampleBtn);

    expect(await screen.findByText("10 rows")).toBeInTheDocument();

    const textarea = screen.getByLabelText("Question input");
    await user.type(textarea, "Show occupied seats by route");
    await user.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByText("Shows occupied seats per route.")).toBeInTheDocument();
    expect(screen.getByText("SELECT route, occupied_seats FROM buses;")).toBeInTheDocument();
    expect(screen.getByLabelText("Chart type")).toHaveValue("bar");
    expect(screen.getByText("Route A")).toBeInTheDocument();
  });
});
