// D3, DIS-10, DIS-12, DIS-13, R14, FND-17: the swimlane as drawn, with the stage header, lanes,
// arrows, legend and remove buttons, and its keyboard connect mode.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { connectTargets, connectText, type ConnectState } from "./connect";
import { ConnectBar } from "../ConnectBar/ConnectBar";
import {
  layoutSwimlane,
  type SwimlaneFlow,
  type SwimlaneMode,
  type SwimlaneStep,
} from "./layoutSwimlane";
import { Swimlane, type SwimlaneStepInfo } from "./Swimlane";
import { SwimlaneLegend } from "./SwimlaneLegend";

const STAGES = ["Request", "Approve", "Issue"].map((name, index) => ({
  id: `s${index + 1}`,
  name: `Stage ${index + 1}: ${name}`,
}));
const LANES = [
  { id: "l1", name: "Requester" },
  { id: "l2", name: "Issuer" },
];

const step = (
  id: string,
  laneId: string | null,
  stageId: string | null,
  extra: Partial<SwimlaneStep> = {},
): SwimlaneStep => ({
  id,
  label: `Do the thing for ${id}`,
  laneId,
  stageId,
  variant: null,
  shape: "normal",
  ...extra,
});

const STEPS: SwimlaneStep[] = [
  step("ST-01", "l1", "s1", { shape: "start" }),
  step("ST-02", "l1", "s1"),
  step("ST-03", "l2", "s2"),
  step("ST-04", "l2", "s3"),
  step("ST-05", "l1", "s3"),
];
const FLOWS: SwimlaneFlow[] = [
  { from: "ST-01", to: "ST-02", kind: "stated" },
  { from: "ST-02", to: "ST-03", kind: "stated" },
  { from: "ST-03", to: "ST-04", kind: "added" },
  { from: "ST-04", to: "ST-01", kind: "stated" },
];
const INFO: Record<string, SwimlaneStepInfo> = {
  "ST-01": { source: "S1, page 6" },
  "ST-02": { source: "S2, page 1", badges: [{ kind: "handover", label: "H1" }] },
  "ST-03": { source: "S1, page 9", badges: [{ kind: "review" }] },
  "ST-04": { source: null },
  "ST-05": { source: "S1, page 3" },
};

function layoutFor(drawBackward: boolean, mode: SwimlaneMode = "union") {
  return layoutSwimlane({
    stages: STAGES,
    lanes: LANES,
    steps: STEPS,
    flows: FLOWS,
    mode,
    drawBackward,
  });
}

function edgesIn(container: HTMLElement) {
  return [...container.querySelectorAll("[data-edge]")].map((node) => ({
    key: node.getAttribute("data-edge"),
    route: node.getAttribute("data-route"),
    line: node.querySelector("path")?.getAttribute("class") ?? "",
    head: node.querySelectorAll("path")[1]?.getAttribute("class") ?? "",
  }));
}

describe("D3, DIS-10: the swimlane is drawn from the layout", () => {
  it("D3: a Role cell and a cell per stage in the header, a row per lane and a button per step", () => {
    render(
      <Swimlane label="Process map" layout={layoutFor(false)} steps={INFO} onSelect={() => {}} />,
    );
    const region = screen.getByRole("region", { name: "Process map" });
    for (const text of ["Role", "Stage 1: Request", "Stage 2: Approve", "Stage 3: Issue"]) {
      expect(within(region).getByText(text)).toBeInTheDocument();
    }
    expect(within(region).getByText("Requester")).toBeInTheDocument();
    expect(within(region).getByText("Issuer")).toBeInTheDocument();
    expect(within(region).getAllByRole("button", { name: /^ST-0\d\./ })).toHaveLength(5);
  });

  it("D3: stated and added flows are drawn with their own line and a filled head", () => {
    const { container } = render(
      <Swimlane label="Process map" layout={layoutFor(false)} steps={INFO} onSelect={() => {}} />,
    );
    const edges = edgesIn(container);
    expect(edges.map((e) => e.key)).toEqual(["ST-01>ST-02", "ST-02>ST-03", "ST-03>ST-04"]);
    const added = edges.find((e) => e.key === "ST-03>ST-04");
    const stated = edges.find((e) => e.key === "ST-01>ST-02");
    expect(stated?.line).toContain("blue");
    expect(stated?.line).not.toContain("dashed");
    expect(stated?.head).toContain("headBlue");
    expect(added?.line).toContain("purple");
    expect(added?.line).toContain("dashed");
    expect(added?.head).toContain("headPurple");
    expect(added?.head).not.toContain("hollow");
  });

  it("DIS-12: a backward flow is drawn only when asked, dotted, with a hollow head", () => {
    const off = render(
      <Swimlane label="Process map" layout={layoutFor(false)} steps={INFO} onSelect={() => {}} />,
    );
    expect(edgesIn(off.container).some((e) => e.route === "backward")).toBe(false);
    off.unmount();
    const on = render(
      <Swimlane label="Process map" layout={layoutFor(true)} steps={INFO} onSelect={() => {}} />,
    );
    const back = edgesIn(on.container).find((e) => e.route === "backward");
    expect(back?.key).toBe("ST-04>ST-01");
    expect(back?.line).toContain("dotted");
    expect(back?.head).toContain("hollow");
  });

  it("DIS-10: in bands mode each band has its variant as a label, under one stage header that is not repeated", () => {
    const layout = layoutSwimlane({
      stages: STAGES,
      lanes: [
        { id: "a", name: "Clerk", variant: "CW" },
        { id: "b", name: "Clerk", variant: "HW" },
      ],
      steps: [
        step("ST-01", "a", "s1", { variant: "CW" }),
        step("ST-02", "b", "s1", { variant: "HW" }),
      ],
      flows: [],
      mode: "bands",
      drawBackward: false,
    });
    render(<Swimlane label="Process map" layout={layout} steps={{}} onSelect={() => {}} />);
    expect(screen.getByRole("group", { name: "Variant: CW" })).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Variant: HW" })).toBeInTheDocument();
    expect(screen.getAllByText("Stage 1: Request")).toHaveLength(1);
  });

  it("DIS-10: one band has no group and no variant line", () => {
    render(
      <Swimlane label="Process map" layout={layoutFor(false)} steps={INFO} onSelect={() => {}} />,
    );
    expect(screen.queryByRole("group")).toBeNull();
    expect(screen.queryByText(/^Variant:/)).toBeNull();
  });

  it("DIS-10: choosing a card tells the screen which step", async () => {
    const onSelect = vi.fn();
    render(
      <Swimlane label="Process map" layout={layoutFor(false)} steps={INFO} onSelect={onSelect} />,
    );
    await userEvent.click(screen.getByRole("button", { name: /^ST-03\./ }));
    expect(onSelect).toHaveBeenCalledWith("ST-03");
  });

  it("DIS-10: the selected card is marked current and shows its two connect buttons", () => {
    render(
      <Swimlane
        label="Process map"
        layout={layoutFor(false)}
        steps={INFO}
        selectedId="ST-03"
        onSelect={() => {}}
      />,
    );
    expect(screen.getByRole("button", { name: /^ST-03\./ })).toHaveAttribute(
      "aria-current",
      "true",
    );
    expect(screen.getByRole("button", { name: "Connect a previous step to ST-03" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Connect ST-03 to a next step" })).toBeVisible();
  });
});

describe("DIS-10: the remove buttons of the selected step's arrows", () => {
  it("DIS-10: the selected step's arrows each have a remove button that says which flow", async () => {
    const onRemoveFlow = vi.fn();
    render(
      <Swimlane
        label="Process map"
        layout={layoutFor(false)}
        steps={INFO}
        selectedId="ST-03"
        onSelect={() => {}}
        onRemoveFlow={onRemoveFlow}
      />,
    );
    expect(screen.getAllByRole("button", { name: /^Remove the flow/ })).toHaveLength(2);
    await userEvent.click(
      screen.getByRole("button", { name: "Remove the flow from ST-02 to ST-03" }),
    );
    expect(onRemoveFlow).toHaveBeenCalledWith("ST-02", "ST-03");
  });

  it("DIS-10: nothing is selected, or the map is not asked for them: no remove buttons", () => {
    const none = render(
      <Swimlane label="Process map" layout={layoutFor(false)} steps={INFO} onSelect={() => {}} />,
    );
    expect(screen.queryAllByRole("button", { name: /^Remove the flow/ })).toHaveLength(0);
    none.unmount();
    render(
      <Swimlane
        label="Process map"
        layout={layoutFor(false)}
        steps={INFO}
        selectedId="ST-03"
        onSelect={() => {}}
      />,
    );
    expect(screen.queryAllByRole("button", { name: /^Remove the flow/ })).toHaveLength(0);
  });
});

describe("DIS-12: the legend names all three kinds of arrow", () => {
  it("DIS-12: solid, dashed and dotted are all named in words, and the backward flows are counted", () => {
    const { container, rerender } = render(
      <SwimlaneLegend backwardDrawn={9} backwardListed={9} drawBackward />,
    );
    expect(container).toHaveTextContent(/Solid blue arrows with a filled head/);
    expect(container).toHaveTextContent(/Dashed purple arrows with a filled head/);
    expect(container).toHaveTextContent(
      /Dotted arrows with a hollow head go back to an earlier stage/,
    );
    expect(container).toHaveTextContent("9 of 9 are drawn.");
    rerender(<SwimlaneLegend backwardDrawn={0} backwardListed={9} drawBackward={false} />);
    expect(container).toHaveTextContent(
      "9 flows go back to an earlier stage. They are not drawn and are listed in Details.",
    );
    rerender(<SwimlaneLegend backwardDrawn={0} backwardListed={0} drawBackward={false} />);
    expect(container).toHaveTextContent("No flow goes back to an earlier stage.");
  });
});

describe("DIS-12, DIS-37: the legend's lead and a frozen map", () => {
  it("DIS-12: sentences a screen puts first (which variant is shown) come before the arrow kinds", () => {
    const { container } = render(
      <SwimlaneLegend
        lead="Showing all variants. No variant is named in the sources."
        backwardDrawn={0}
        backwardListed={0}
        drawBackward={false}
      />,
    );
    expect(container.textContent?.indexOf("Showing all variants.")).toBe(0);
    expect(container.textContent?.indexOf("Solid blue arrows")).toBeGreaterThan(0);
  });

  it("DIS-37: a read-only map draws no connect buttons and no remove buttons, and its steps can still be chosen", async () => {
    const onSelect = vi.fn();
    render(
      <Swimlane
        label="Process map"
        layout={layoutFor(false)}
        steps={INFO}
        selectedId="ST-02"
        readOnly
        onSelect={onSelect}
        onConnectStart={() => {}}
        onRemoveFlow={() => {}}
      />,
    );
    expect(screen.queryByRole("button", { name: /^Connect / })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /^ST-03\./ }));
    expect(onSelect).toHaveBeenCalledWith("ST-03");
  });
});

/** The map as a screen would hold it: it owns the connect state. */
function Harness({
  onComplete = () => {},
  onCancel = () => {},
}: {
  onComplete?: (id: string) => void;
  onCancel?: () => void;
}) {
  const layout = layoutFor(false);
  const [connect, setConnect] = useState<ConnectState | null>(null);
  return (
    <div>
      {connect ? (
        <ConnectBar
          onCancel={() => {
            onCancel();
            setConnect(null);
          }}
        >
          {connectText(connect.sourceId, connect.direction)}
        </ConnectBar>
      ) : null}
      <Swimlane
        label="Process map"
        layout={layout}
        steps={INFO}
        selectedId="ST-03"
        connect={connect}
        onSelect={() => {}}
        onConnectStart={(id, direction) => setConnect(connectTargets(layout, FLOWS, id, direction))}
        onConnectComplete={(id) => {
          onComplete(id);
          setConnect(null);
        }}
        onConnectCancel={() => {
          onCancel();
          setConnect(null);
        }}
      />
    </div>
  );
}

describe("R14: connect mode by keyboard", () => {
  it("R14: starting connect is announced through the status region", async () => {
    render(<Harness />);
    expect(screen.queryByRole("status")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Connect ST-03 to a next step" }));
    expect(screen.getByRole("status")).toHaveTextContent("Choose the step that follows ST-03.");
    expect(screen.getByRole("status")).toHaveTextContent(
      "Flows run left to right. Steps you can connect are outlined.",
    );
  });

  it("R14: Tab moves between the steps that can be chosen only, in reading order", async () => {
    render(<Harness />);
    await userEvent.click(screen.getByRole("button", { name: "Connect ST-03 to a next step" }));
    // ST-03 (stage 2) can reach stage 2 and stage 3: ST-04 and ST-05, and ST-04 already has the flow
    // from ST-03, so only ST-05 is left; ST-01 and ST-02 are in the earlier stage 1
    const targets = screen
      .getAllByRole("button", { name: /^ST-0\d\./ })
      .filter((button) => button.getAttribute("tabindex") === "0")
      .map((button) => button.getAttribute("aria-label")?.slice(0, 5));
    expect(targets).toEqual(["ST-05"]);
    expect(screen.getByRole("button", { name: /^ST-05\./ })).toHaveFocus();
    // Tab leaves the map's cards; it does not land on a step that cannot be chosen
    await userEvent.tab();
    for (const button of screen.getAllByRole("button", { name: /^ST-0[1-4]\./ })) {
      expect(button).not.toHaveFocus();
    }
  });

  it("R14: a step that cannot be chosen is marked unavailable, with the reason in its description", async () => {
    render(<Harness />);
    await userEvent.click(screen.getByRole("button", { name: "Connect ST-03 to a next step" }));
    const early = screen.getByRole("button", { name: /^ST-01\./ });
    expect(early).toHaveAttribute("aria-disabled", "true");
    expect(early).toHaveAttribute("tabindex", "-1");
    expect(early).toHaveAccessibleDescription(
      "Unavailable. Flows run left to right: a flow cannot go back to an earlier stage.",
    );
    const existing = screen.getByRole("button", { name: /^ST-04\./ });
    expect(existing).toHaveAccessibleDescription(
      "Unavailable. A flow between these two steps already exists.",
    );
    const source = screen.getByRole("button", { name: /^ST-03\./ });
    expect(source).toHaveAccessibleDescription("Connecting from this step.");
    expect(screen.getByRole("button", { name: /^ST-05\./ })).toHaveAccessibleDescription(
      "You can connect here.",
    );
  });

  it("R14: Enter on a step that can be chosen completes the connection", async () => {
    const onComplete = vi.fn();
    render(<Harness onComplete={onComplete} />);
    await userEvent.click(screen.getByRole("button", { name: "Connect ST-03 to a next step" }));
    await userEvent.keyboard("{Enter}");
    expect(onComplete).toHaveBeenCalledWith("ST-05");
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("R14: Escape cancels and puts focus back on the step that started it", async () => {
    const onCancel = vi.fn();
    render(<Harness onCancel={onCancel} />);
    await userEvent.click(screen.getByRole("button", { name: "Connect ST-03 to a next step" }));
    expect(screen.getByRole("button", { name: /^ST-05\./ })).toHaveFocus();
    await userEvent.keyboard("{Escape}");
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByRole("button", { name: /^ST-03\./ })).toHaveFocus();
  });

  it("R14: Cancel in the bar also puts focus back on the step that started it", async () => {
    render(<Harness />);
    await userEvent.click(screen.getByRole("button", { name: "Connect a previous step to ST-03" }));
    expect(screen.getByRole("status")).toHaveTextContent(
      "Choose the step that comes before ST-03.",
    );
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.getByRole("button", { name: /^ST-03\./ })).toHaveFocus();
  });

  it("R14: the connect buttons are real buttons in the focus order of a card, after its box", async () => {
    render(<Harness />);
    const box = screen.getByRole("button", { name: /^ST-02\./ });
    box.focus();
    await userEvent.tab();
    expect(screen.getByRole("button", { name: "Connect a previous step to ST-02" })).toHaveFocus();
    await userEvent.tab();
    expect(screen.getByRole("button", { name: "Connect ST-02 to a next step" })).toHaveFocus();
  });

  it("R14: while connecting, the other connect buttons are gone and a click on an unavailable step does nothing", async () => {
    const onComplete = vi.fn();
    render(<Harness onComplete={onComplete} />);
    await userEvent.click(screen.getByRole("button", { name: "Connect ST-03 to a next step" }));
    expect(screen.queryAllByRole("button", { name: /^Connect / })).toHaveLength(0);
    await userEvent.click(screen.getByRole("button", { name: /^ST-01\./ }));
    expect(onComplete).not.toHaveBeenCalled();
    expect(screen.getByRole("status")).toBeInTheDocument();
  });
});

describe("DIS-13: who can be connected", () => {
  const layout = layoutFor(false);

  it("DIS-13: next goes to the same stage or a later one; the flow that exists, the step itself and a rejected step are refused with a reason", () => {
    const state = connectTargets(layout, FLOWS, "ST-03", "next", new Set(["ST-05"]));
    expect([...state.targets]).toEqual([]);
    expect(state.unavailable["ST-03"]).toBe("This is the step you started from.");
    expect(state.unavailable["ST-04"]).toBe("A flow between these two steps already exists.");
    expect(state.unavailable["ST-05"]).toBe("A rejected step cannot take a flow.");
    expect(state.unavailable["ST-01"]).toBe(
      "Flows run left to right: a flow cannot go back to an earlier stage.",
    );
  });

  it("DIS-13: previous goes to the same stage or an earlier one", () => {
    const state = connectTargets(layout, FLOWS, "ST-03", "prev");
    expect([...state.targets].sort()).toEqual(["ST-01"]);
    expect(state.unavailable["ST-05"]).toBe(
      "Flows run left to right: a flow cannot go back to an earlier stage.",
    );
    expect(state.unavailable["ST-02"]).toBe("A flow between these two steps already exists.");
  });

  it("DIS-13: the sentence in the bar is the prototype's", () => {
    expect(connectText("ST-04", "next")).toBe("Choose the step that follows ST-04.");
    expect(connectText("ST-04", "prev")).toBe("Choose the step that comes before ST-04.");
  });
});

describe("FND-17: the swimlane passes axe", () => {
  it("FND-17: a map with selection, remove buttons and backward flows has no violations", async () => {
    const { container } = render(
      <div>
        <Swimlane
          label="Process map"
          layout={layoutFor(true)}
          steps={INFO}
          selectedId="ST-03"
          onSelect={() => {}}
          onRemoveFlow={() => {}}
          rejectedIds={new Set(["ST-05"])}
          dimmedIds={new Set(["ST-01"])}
        />
        <SwimlaneLegend backwardDrawn={1} backwardListed={1} drawBackward />
      </div>,
    );
    await expectNoAxeViolations(container);
  });

  it("FND-17: connect mode has no violations", async () => {
    const { container } = render(<Harness />);
    await userEvent.click(screen.getByRole("button", { name: "Connect ST-03 to a next step" }));
    await expectNoAxeViolations(container);
  });

  it("FND-17: bands mode has no violations", async () => {
    const layout = layoutSwimlane({
      stages: STAGES,
      lanes: [
        { id: "a", name: "Clerk", variant: "CW" },
        { id: "b", name: "Clerk", variant: "HW" },
      ],
      steps: [
        step("ST-01", "a", "s1", { variant: "CW" }),
        step("ST-02", "b", "s1", { variant: "HW" }),
      ],
      flows: [],
      mode: "bands",
      drawBackward: false,
    });
    const { container } = render(
      <Swimlane label="Process map" layout={layout} steps={{}} onSelect={() => {}} />,
    );
    await expectNoAxeViolations(container);
  });
});
