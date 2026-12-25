import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ChartPanel, getValidChartTypes } from "./ChartPanel";

describe("ChartPanel", () => {
  it("renders a metric card for single-value metric spec", () => {
    render(
      <ChartPanel
        spec={{ type: "metric", value: "total_buses" }}
        columns={["total_buses"]}
        rows={[[20]]}
      />
    );
    expect(screen.getByText("total_buses")).toBeInTheDocument();
    expect(screen.getByText("20")).toBeInTheDocument();
  });

  it("renders reason text when chart type is null", () => {
    render(
      <ChartPanel
        spec={{ type: null, reason: "No numeric column to chart" }}
        columns={["name"]}
        rows={[["Alice"], ["Bob"]]}
      />
    );
    expect(screen.getByText("No numeric column to chart")).toBeInTheDocument();
  });

  it("limits chart-type selector to valid types and switches chart type", async () => {
    const user = userEvent.setup();
    const columns = ["route", "passengers"];
    const rows = [
      ["Route A", 120],
      ["Route B", 95],
      ["Route C", 140],
    ];
    const valid = getValidChartTypes(columns, rows, { type: "bar", x: "route", y: "passengers" });
    expect(valid).toEqual(["bar", "line", "pie", "histogram"]);
    expect(valid).not.toContain("scatter");

    const { container } = render(
      <ChartPanel
        spec={{ type: "bar", x: "route", y: "passengers" }}
        columns={columns}
        rows={rows}
      />
    );

    const select = screen.getByLabelText("Chart type") as HTMLSelectElement;
    expect(select.value).toBe("bar");
    expect(container.querySelector("[data-chart-type='bar']")).toBeTruthy();

    await user.selectOptions(select, "line");
    expect(container.querySelector("[data-chart-type='line']")).toBeTruthy();
  });

  it("supports scatter when two numeric columns exist", () => {
    const valid = getValidChartTypes(
      ["total_seats", "occupied_seats"],
      [
        [50, 40],
        [45, 30],
      ],
      { type: "scatter", x: "total_seats", y: "occupied_seats" }
    );
    expect(valid).toContain("scatter");
  });
});
