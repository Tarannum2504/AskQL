import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

const SAMPLE_LIST = [
  {
    id: "smart_bus",
    title: "Smart Bus Fleet (Demo)",
    description: "10 buses, 25 students, and 10 alerts.",
    tables: ["buses", "students", "alerts"],
  },
];

const SAMPLE_SESSION = {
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
};

const OK_QUERY_RESPONSE = {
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
};

describe("AskQL App flows", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("selects a sample, asks a question, and renders answer and chart", async () => {
    const user = userEvent.setup();

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/health")) {
        return { ok: true, status: 200, json: async () => ({ status: "ok" }) };
      }
      if (url.endsWith("/api/samples")) {
        return { ok: true, status: 200, json: async () => SAMPLE_LIST };
      }
      if (url.endsWith("/api/sessions/sample")) {
        return { ok: true, status: 200, json: async () => SAMPLE_SESSION };
      }
      if (url.endsWith("/api/query")) {
        return { ok: true, status: 200, json: async () => OK_QUERY_RESPONSE };
      }
      throw new Error(`Unexpected fetch: ${url}`);
    });

    vi.stubGlobal("fetch", fetchMock);

    render(<App healthRetryMs={5} healthBudgetMs={500} />);

    const sampleBtn = await screen.findByText("Smart Bus Fleet (Demo)");
    await user.click(sampleBtn);

    expect(await screen.findByText("10 rows")).toBeInTheDocument();

    const textarea = screen.getByLabelText("Question input");
    await user.type(textarea, "Show occupied seats by route");
    await user.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByText("Shows occupied seats per route.")).toBeInTheDocument();
    expect(screen.getByText("SELECT route, occupied_seats FROM buses;")).toBeInTheDocument();
    expect(
      await screen.findByLabelText("Chart type", {}, { timeout: 5000 })
    ).toHaveValue("bar");
    expect(screen.getByText("Route A")).toBeInTheDocument();
  });

  it("silently recreates a sample session on 404 and retries once without looping", async () => {
    const user = userEvent.setup();
    let sampleCalls = 0;
    let queryCalls = 0;

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/health")) {
        return { ok: true, status: 200, json: async () => ({ status: "ok" }) };
      }
      if (url.endsWith("/api/samples")) {
        return { ok: true, status: 200, json: async () => SAMPLE_LIST };
      }
      if (url.endsWith("/api/sessions/sample")) {
        sampleCalls += 1;
        return {
          ok: true,
          status: 200,
          json: async () => ({ ...SAMPLE_SESSION, session_id: `sess-${sampleCalls}` }),
        };
      }
      if (url.endsWith("/api/query")) {
        queryCalls += 1;
        if (queryCalls === 1) {
          return {
            ok: false,
            status: 404,
            json: async () => ({ detail: "Session not found or expired." }),
          };
        }
        return { ok: true, status: 200, json: async () => OK_QUERY_RESPONSE };
      }
      throw new Error(`Unexpected fetch: ${url}`);
    });

    vi.stubGlobal("fetch", fetchMock);

    render(<App healthRetryMs={5} healthBudgetMs={500} />);

    await user.click(await screen.findByText("Smart Bus Fleet (Demo)"));
    await screen.findByText("10 rows");

    await user.type(screen.getByLabelText("Question input"), "Show seats");
    await user.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByText("Shows occupied seats per route.")).toBeInTheDocument();
    expect(sampleCalls).toBe(2);
    expect(queryCalls).toBe(2);
  });

  it("shows upload session expired card on 404 for uploaded files", async () => {
    const user = userEvent.setup();

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/health")) {
        return { ok: true, status: 200, json: async () => ({ status: "ok" }) };
      }
      if (url.endsWith("/api/samples")) {
        return { ok: true, status: 200, json: async () => [] };
      }
      if (url.endsWith("/api/sessions")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({ ...SAMPLE_SESSION, session_id: "upload-1" }),
        };
      }
      if (url.endsWith("/api/query")) {
        return {
          ok: false,
          status: 404,
          json: async () => ({ detail: "Session not found or expired." }),
        };
      }
      throw new Error(`Unexpected fetch: ${url}`);
    });

    vi.stubGlobal("fetch", fetchMock);

    const { container } = render(<App healthRetryMs={5} healthBudgetMs={500} />);
    await waitFor(() =>
      expect(screen.queryByText(/Waking up the server/)).not.toBeInTheDocument()
    );

    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement;
    const csvFile = new File(["id,val\n1,10\n"], "orders.csv", { type: "text/csv" });
    await user.upload(fileInput, csvFile);

    await screen.findByText("10 rows");

    await user.type(screen.getByLabelText("Question input"), "Count rows");
    await user.click(screen.getByRole("button", { name: "Ask" }));

    expect(
      await screen.findByText(
        "Your session expired (the server restarts when idle). Please upload your files again."
      )
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Back to data choice" }));
    expect(screen.queryByText("Session expired")).not.toBeInTheDocument();
  });

  it("shows wake-up banner while polling health, and shows retry when budget expires", async () => {
    const user = userEvent.setup();
    let healthCalls = 0;

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/health")) {
        healthCalls += 1;
        if (healthCalls <= 4) {
          throw new Error("Connection refused");
        }
        return { ok: true, status: 200, json: async () => ({ status: "ok" }) };
      }
      if (url.endsWith("/api/samples")) {
        return { ok: true, status: 200, json: async () => SAMPLE_LIST };
      }
      throw new Error(`Unexpected fetch: ${url}`);
    });

    vi.stubGlobal("fetch", fetchMock);

    render(<App healthRetryMs={15} healthBudgetMs={30} />);

    expect(
      screen.getByText("Waking up the server, this can take about a minute")
    ).toBeInTheDocument();

    // Budget expires -> shows Retry button
    const retryBtn = await screen.findByRole("button", { name: "Retry" });
    expect(retryBtn).toBeInTheDocument();

    // Click Retry -> healthCalls reaches 5 -> succeeds and loads samples
    healthCalls = 4;
    await user.click(retryBtn);

    expect(await screen.findByText("Smart Bus Fleet (Demo)")).toBeInTheDocument();
    expect(screen.queryByText(/Waking up the server/)).not.toBeInTheDocument();
  });
});
