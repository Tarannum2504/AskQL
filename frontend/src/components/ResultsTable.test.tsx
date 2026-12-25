import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { buildCsvContent, ResultsTable } from "./ResultsTable";

describe("ResultsTable pagination and CSV export", () => {
  it("paginates at 25 rows per page and displays truncation notice", async () => {
    const user = userEvent.setup();
    const rows = Array.from({ length: 30 }, (_, i) => [i + 1, `Bus ${i + 1}`]);

    render(
      <ResultsTable
        columns={["id", "name"]}
        rows={rows}
        rowCount={120}
        truncated={true}
      />
    );

    expect(screen.getByText("Showing first 30 of 120 rows")).toBeInTheDocument();
    expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
    expect(screen.getByText("Bus 1")).toBeInTheDocument();
    expect(screen.queryByText("Bus 26")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("Page 2 of 2")).toBeInTheDocument();
    expect(screen.getByText("Bus 26")).toBeInTheDocument();
    expect(screen.queryByText("Bus 1")).not.toBeInTheDocument();
  });

  it("formats CSV properly and triggers download", async () => {
    const user = userEvent.setup();
    const createObjectURL = vi.fn(() => "blob:mock");
    const revokeObjectURL = vi.fn();
    vi.stubGlobal("URL", { ...URL, createObjectURL, revokeObjectURL });
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    expect(buildCsvContent(["a", "b"], [[1, 'hi, "there"']])).toBe('a,b\n1,"hi, ""there"""');

    render(
      <ResultsTable columns={["a"]} rows={[[1]]} rowCount={1} truncated={false} />
    );

    await user.click(screen.getByRole("button", { name: "Download CSV" }));
    expect(createObjectURL).toHaveBeenCalledTimes(1);
    expect(clickSpy).toHaveBeenCalledTimes(1);
    clickSpy.mockRestore();
    vi.unstubAllGlobals();
  });
});
