// D3, DIS-10, R13, R14, FND-17: the step card. The accessible name carries everything the clamp cuts,
// badges are words, dimming is by token and never by opacity.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { StepCard, stepAccessibleName, type StepCardState } from "./StepCard";

const LONG =
  "Check that the signed agreement, the identity papers and the payment schedule all match the application before the file goes to the next review";

const base = {
  id: "ST-09",
  label: "Stop work if conditions change",
  stage: "Stage 4: Execute",
  role: "Safety officer",
  source: "S1, page 19",
};

describe("R14: the accessible name of a card is all of it", () => {
  it("R14: the name is the id, the whole label, the stage, the role, the flags and the source", () => {
    render(
      <StepCard
        {...base}
        badges={[
          { kind: "open-item", id: "U-04" },
          { kind: "handover", label: "H7" },
          { kind: "review" },
          { kind: "edited" },
          { kind: "to-check" },
        ]}
      />,
    );
    expect(
      screen.getByRole("button", {
        name: "ST-09. Stop work if conditions change. Stage: Stage 4: Execute. Role: Safety officer. Flags: Open item U-04, Handover H7, Review, Edited, To check. Source: S1, page 19.",
      }),
    ).toBeInTheDocument();
  });

  it("R14: a label the box clamps to two lines is still whole in the name", () => {
    render(<StepCard {...base} label={LONG} />);
    expect(screen.getByRole("button", { name: new RegExp(LONG) })).toBeInTheDocument();
  });

  it("DIS-10: a missing stage or role says not stated; a missing source says Not recorded, never blank", () => {
    expect(
      stepAccessibleName({
        ...base,
        stage: null,
        role: null,
        source: null,
        badges: [],
        shape: "normal",
      }),
    ).toBe(
      "ST-09. Stop work if conditions change. Stage: not stated. Role: not stated. Source: Not recorded.",
    );
    expect(stepAccessibleName({ ...base, source: "  ", badges: [], shape: "normal" })).toContain(
      "Source: Not recorded.",
    );
  });

  it("DIS-10: an added step says it is not in the source; a start step says it starts the flow", () => {
    const added = stepAccessibleName({ ...base, source: null, badges: [], shape: "added" });
    expect(added).toContain("Source: Added by you, not in source.");
    const start = stepAccessibleName({ ...base, badges: [], shape: "start" });
    expect(start).toContain("Start of the flow.");
  });

  it("R14: the visible strip and source line repeat the name, so they are hidden from a screen reader", () => {
    const { container } = render(<StepCard {...base} />);
    const hidden = container.querySelectorAll('[aria-hidden="true"]');
    expect([...hidden].map((node) => node.textContent)).toContain("S1, page 19");
    expect(screen.getAllByRole("button")).toHaveLength(3); // the box and the two connect buttons
  });
});

describe("DIS-10, R14: badges are words, never colour alone", () => {
  it("DIS-10: every kind of badge on a card is in its name as words, and Rejected is added to a rejected card", () => {
    render(<StepCard {...base} rejected badges={[{ kind: "review" }]} />);
    const name = screen.getByRole("button", { name: /^ST-09\./ }).getAttribute("aria-label");
    expect(name).toContain("Flags: Review, Rejected.");
  });

  it("DIS-10: a rejected card shows the word Rejected and takes no connect buttons", () => {
    const { container } = render(<StepCard {...base} rejected />);
    expect(container).toHaveTextContent("Rejected");
    expect(screen.queryAllByRole("button", { name: /^Connect/ })).toHaveLength(0);
  });
});

describe("DIS-10: the states of a card", () => {
  const cases: [StepCardState, string | undefined][] = [
    ["default", undefined],
    ["selected", "true"],
    ["source", "true"],
    ["target", undefined],
    ["unavailable", undefined],
  ];

  it.each(cases)("DIS-10: state %s sets aria-current to %s", (state, current) => {
    render(<StepCard {...base} state={state} unavailableReason="No." />);
    const box = screen.getByRole("button", { name: /^ST-09\./ });
    if (current) expect(box).toHaveAttribute("aria-current", current);
    else expect(box).not.toHaveAttribute("aria-current");
  });

  it("R14: unavailable is aria-disabled, out of the tab order, with its reason as the description, and does not select", async () => {
    const onSelect = vi.fn();
    render(
      <StepCard
        {...base}
        state="unavailable"
        unavailableReason="Flows run left to right."
        tabbable={false}
        onSelect={onSelect}
      />,
    );
    const box = screen.getByRole("button", { name: /^ST-09\./ });
    expect(box).toHaveAttribute("aria-disabled", "true");
    expect(box).toHaveAttribute("tabindex", "-1");
    expect(box).toHaveAccessibleDescription("Unavailable. Flows run left to right.");
    await userEvent.click(box);
    expect(onSelect).not.toHaveBeenCalled();
  });

  it("R14: a target says in its description that it can be chosen", () => {
    render(<StepCard {...base} state="target" />);
    expect(screen.getByRole("button", { name: /^ST-09\./ })).toHaveAccessibleDescription(
      "You can connect here.",
    );
  });

  it("DIS-10: the connect buttons call back with their side, and they are shown on a selected card", async () => {
    const onConnect = vi.fn();
    render(<StepCard {...base} state="selected" onConnect={onConnect} />);
    await userEvent.click(screen.getByRole("button", { name: "Connect a previous step to ST-09" }));
    await userEvent.click(screen.getByRole("button", { name: "Connect ST-09 to a next step" }));
    expect(onConnect.mock.calls).toEqual([["prev"], ["next"]]);
    expect(screen.getByRole("button", { name: "Connect ST-09 to a next step" })).toHaveAttribute(
      "data-shown",
    );
  });

  it("DIS-10: the connect buttons stay in the DOM and the focus order when the card is not selected", () => {
    render(<StepCard {...base} />);
    const port = screen.getByRole("button", { name: "Connect ST-09 to a next step" });
    expect(port).not.toHaveAttribute("data-shown");
    expect(port).not.toHaveAttribute("tabindex", "-1");
    expect(port).toBeInTheDocument();
  });

  it("DIS-10: ports can be left off, as while connecting", () => {
    render(<StepCard {...base} ports={false} />);
    expect(screen.queryAllByRole("button", { name: /^Connect/ })).toHaveLength(0);
  });
});

describe("R13: a dimmed card is still read out", () => {
  // That dimming is by token and never by opacity is held in place by reading the style sheets, in
  // scripts/look.test.mjs: jsdom loads no CSS, so a component test cannot see it.
  it("R13: a dimmed card is still a button that is read out in full", () => {
    render(<StepCard {...base} dimmed />);
    expect(screen.getByRole("button", { name: /^ST-09\. Stop work/ })).toBeVisible();
  });
});

describe("DIS-10: the shapes", () => {
  it("DIS-10: a start step is a pill, an added step and a not-stated one are dashed grey", () => {
    const start = render(<StepCard {...base} shape="start" />);
    expect(screen.getByRole("button", { name: /^ST-09\./ }).className).toContain("pill");
    start.unmount();
    const added = render(<StepCard {...base} shape="added" source={null} />);
    expect(screen.getByRole("button", { name: /^ST-09\./ }).className).toContain("dashed");
    added.unmount();
    render(<StepCard {...base} notStated />);
    expect(screen.getByRole("button", { name: /^ST-09\./ }).className).toContain("dashed");
  });
});

describe("FND-17: the card passes axe", () => {
  it.each(["default", "selected", "source", "target", "unavailable"] as const)(
    "FND-17: state %s has no violations",
    async (state) => {
      const { container } = render(
        <StepCard
          {...base}
          state={state}
          unavailableReason="Flows run left to right."
          badges={[{ kind: "review" }, { kind: "handover", label: "H1" }]}
        />,
      );
      await expectNoAxeViolations(container);
    },
  );
});
