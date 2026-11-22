// Open on the Deliverables list goes to the tab that shows the deliverable (spec 07 DLV-08, story L1):
// the tab named in the address is the one a screen opens on, and a name that is not a tab is ignored.
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { useInitialTab } from "./useInitialTab";

const TABS = [{ id: "process" }, { id: "roles" }, { id: "gaps" }];

function Probe() {
  return <p>{useInitialTab(TABS)}</p>;
}

function at(address: string) {
  render(
    <MemoryRouter initialEntries={[address]}>
      <Probe />
    </MemoryRouter>,
  );
}

describe("L1: Open goes to the right tab (DLV-08)", () => {
  it("opens on the tab the address names", () => {
    at("/initiatives/ini-1/discover?tab=roles");
    expect(screen.getByText("roles")).toBeInTheDocument();
  });

  it("opens on the first tab when the address names none", () => {
    at("/initiatives/ini-1/discover");
    expect(screen.getByText("process")).toBeInTheDocument();
  });

  it("ignores a name that is not a tab", () => {
    at("/initiatives/ini-1/discover?tab=nothing");
    expect(screen.getByText("process")).toBeInTheDocument();
  });
});
