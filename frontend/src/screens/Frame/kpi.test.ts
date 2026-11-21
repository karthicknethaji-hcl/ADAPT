// The KPI rule on the screen (story F1; M4 plan DR-4). The table is the backend's, so the person is
// told the same thing the backend would say.
import { describe, expect, it } from "vitest";
import { KPI_MESSAGE, kpiRefusal } from "./kpi";

describe("kpiRefusal", () => {
  it.each([
    "Cost down 12%",
    "4 days",
    "< 2h",
    "$5k",
    "USD 40",
    "40 EUR",
    "12 percent",
    "3 per cent",
    "2 hours",
    "5d",
    "1.5k",
    "≥ 90",
    // Known false positives of a heuristic: a number then a unit letter. The Help says so.
    "3D printing",
    "3M supplier",
    "4K video",
  ])("F1: %s holds a figure and is refused", (kpi) => {
    expect(kpiRefusal(kpi)).toBe(KPI_MESSAGE);
  });

  it.each([
    "ISO 45001 compliance",
    "Tier 1 supplier lead time",
    "24/7 coverage",
    "5S audit",
    "Permit turnaround",
    "Phase 2 handover",
    "Cost down 12",
    "٤ days",
  ])("F1: %s is a name and is accepted", (kpi) => {
    expect(kpiRefusal(kpi)).toBeNull();
  });
});
