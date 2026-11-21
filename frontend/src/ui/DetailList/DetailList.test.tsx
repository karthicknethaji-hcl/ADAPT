// S-F8 (FND-20, FND-23): DetailList is the one label-and-value grid of a side panel. F4: it holds the
// Status and Basis of a node. FND-06: a value that is not recorded is worded by the caller, not here.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Chip } from "../Chip/Chip";
import { NOT_RECORDED } from "../Value/Value";
import { DetailList } from "./DetailList";

describe("DetailList", () => {
  it("S-F8, F4: it is a description list with a term and a description for each item, in order", () => {
    const { container } = render(
      <DetailList
        items={[
          { label: "Status", value: <Chip variant="blue">Hypothesis</Chip> },
          { label: "Basis", value: "Inferred from industry knowledge." },
          { label: "Why It Is Here", value: NOT_RECORDED },
        ]}
      />,
    );
    const list = container.querySelector("dl");
    expect(list).not.toBeNull();
    expect([...container.querySelectorAll("dt")].map((term) => term.textContent)).toEqual([
      "Status",
      "Basis",
      "Why It Is Here",
    ]);
    expect([...container.querySelectorAll("dd")].map((value) => value.textContent)).toEqual([
      "Hypothesis",
      "Inferred from industry knowledge.",
      "Not recorded",
    ]);
  });

  it("S-F8: a value can be any content, such as a chip", () => {
    render(
      <DetailList items={[{ label: "Status", value: <Chip variant="blue">Hypothesis</Chip> }]} />,
    );
    expect(screen.getByText("Hypothesis")).toBeInTheDocument();
  });

  it("S-F8, FND-17: it passes axe", async () => {
    const { container } = render(
      <DetailList
        items={[
          { label: "Status", value: "Hypothesis" },
          { label: "Basis", value: "Inferred" },
        ]}
      />,
    );
    await expectNoAxeViolations(container);
  });
});
