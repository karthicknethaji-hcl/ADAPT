// FND-17: a titled panel is a labelled region. The aside (a badge beside the heading) belongs to
// the title: the type refuses one without it, so it is never silently dropped.
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Panel } from "./Panel";

describe("Panel", () => {
  it("FND-17: a panel with a title is a region named by that title", () => {
    render(<Panel title="Generating">body</Panel>);
    expect(screen.getByRole("region", { name: "Generating" })).toHaveTextContent("body");
  });

  it("FND-17: an aside is drawn beside the heading, inside the region", () => {
    render(
      <Panel title="Generating" aside={<span>Live</span>}>
        body
      </Panel>,
    );
    const region = screen.getByRole("region", { name: "Generating" });
    expect(within(region).getByText("Live")).toBeInTheDocument();
    expect(within(region).getByRole("heading", { name: "Generating" })).toBeInTheDocument();
  });

  it("FND-17: an aside without a title is a type error, not a silently dropped element", () => {
    // The directive below is the test: if the type ever allows this again, tsc fails here.
    // @ts-expect-error aside needs a title
    render(<Panel aside={<span>Live</span>}>body</Panel>);
    expect(screen.queryByText("Live")).toBeNull();
  });
});
