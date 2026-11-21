// FND-13 (states), FND-17: messages and empty states are announced and named.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Button } from "../Button/Button";
import { EmptyState } from "../EmptyState/EmptyState";
import { Page } from "../Page/Page";
import { PageHeader } from "../PageHeader/PageHeader";
import { Panel } from "../Panel/Panel";
import { Badge } from "../Badge/Badge";
import { Banner, type BannerVariant } from "./Banner";

describe("Banner", () => {
  it("an error is announced at once; the other variants wait their turn", () => {
    const { rerender } = render(<Banner variant="error">Could not read the folder.</Banner>);
    expect(screen.getByRole("alert")).toHaveTextContent("Could not read the folder.");
    for (const variant of ["info", "warning", "success"] as BannerVariant[]) {
      rerender(<Banner variant={variant}>Message</Banner>);
      expect(screen.getByRole("status")).toHaveTextContent("Message");
      expect(screen.queryByRole("alert")).toBeNull();
    }
  });

  it("FND-13: an error can carry a Retry action, which runs when pressed", async () => {
    const onRetry = vi.fn();
    const { container } = render(
      <Banner
        variant="error"
        title="Could not read"
        action={<Button onClick={onRetry}>Retry</Button>}
      >
        Nothing was changed.
      </Banner>,
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
    await expectNoAxeViolations(container);
  });

  it("a title and a body are both shown, and axe finds nothing", async () => {
    const { container } = render(
      <Banner variant="warning" title="Needs review">
        Three units are waiting.
      </Banner>,
    );
    expect(screen.getByText("Needs review")).toBeInTheDocument();
    expect(screen.getByText("Three units are waiting.")).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });
});

describe("Banner, run-in note", () => {
  it("S-F8: a lead is bold and runs into the message in the same paragraph, with no title line", async () => {
    const { container } = render(
      <Banner variant="warning" lead="This map is a hypothesis.">
        It comes from industry knowledge, not from evidence.
      </Banner>,
    );
    const note = screen.getByRole("status");
    const lead = screen.getByText("This map is a hypothesis.");
    expect(lead.tagName).toBe("STRONG");
    expect(note).toHaveTextContent(
      "This map is a hypothesis. It comes from industry knowledge, not from evidence.",
    );
    // the lead and the message share one block: the lead's parent holds the message too
    expect(lead.parentElement).toHaveTextContent("It comes from industry knowledge");
    expect(container.querySelectorAll("strong")).toHaveLength(1);
    await expectNoAxeViolations(container);
  });

  it("S-F8: a banner with a lead draws no icon unless it asks for one", () => {
    const { container, rerender } = render(
      <Banner variant="warning" lead="Note.">
        Words.
      </Banner>,
    );
    expect(container.querySelector("svg")).toBeNull();
    rerender(
      <Banner variant="warning" lead="Note." icon="default">
        Words.
      </Banner>,
    );
    expect(container.querySelector("svg")).not.toBeNull();
  });

  it("S-F8: a banner with no lead keeps the icon of its variant, as before", () => {
    const { container, rerender } = render(<Banner variant="info">Words.</Banner>);
    expect(container.querySelector("svg")).not.toBeNull();
    rerender(
      <Banner variant="info" icon="none">
        Words.
      </Banner>,
    );
    expect(container.querySelector("svg")).toBeNull();
  });

  it("F3: the teal success note has a tick on its left, then the bold lead and the counts", async () => {
    const { container } = render(
      <Banner variant="success" lead="Model added." icon="check">
        1 top level, 5 groups, 15 capabilities. The counts match the totals declared in the file.
      </Banner>,
    );
    const note = screen.getByRole("status");
    expect(note).toHaveTextContent("Model added. 1 top level, 5 groups, 15 capabilities.");
    expect(container.querySelectorAll("svg")).toHaveLength(1);
    expect(container.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
    const tick = container.querySelector("svg")?.parentElement;
    expect(tick?.className).toContain("check");
    // the tick comes first, to the left of the words
    expect(note.firstElementChild).toBe(tick);
    await expectNoAxeViolations(container);
  });

  it("S-F8: a note with a lead is announced the same way as any other banner, and an error at once", () => {
    const { rerender } = render(
      <Banner variant="success" lead="Done.">
        Saved.
      </Banner>,
    );
    expect(screen.getByRole("status")).toHaveTextContent("Done. Saved.");
    rerender(
      <Banner variant="error" lead="Could not read the file.">
        Nothing was kept.
      </Banner>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Could not read the file. Nothing was kept.",
    );
  });

  it("S-F8: an action still sits under the message of a note with a lead", async () => {
    const onRetry = vi.fn();
    render(
      <Banner
        variant="error"
        lead="Could not read the file."
        action={<Button onClick={onRetry}>Choose a different file</Button>}
      >
        Nothing was kept.
      </Banner>,
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Choose a different file" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});

describe("EmptyState", () => {
  it("HOM-02 (the component): it says what belongs here, why, and offers the one action", async () => {
    const { container } = render(
      <EmptyState
        icon="plus"
        title="No Initiatives Yet"
        description="An initiative holds your capability map, documents, findings and deliverables."
        action={<Button>Create Your First Initiative</Button>}
      />,
    );
    expect(screen.getByRole("region", { name: "No Initiatives Yet" })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Create Your First Initiative" }),
    ).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });
});

describe("Page, PageHeader and Panel", () => {
  it("HOM-01: a page has one level-1 heading, a description, badges and actions", async () => {
    const { container } = render(
      <Page>
        <PageHeader
          title="Initiatives"
          description="Everything you are working on, in one place."
          badges={<Badge kind="reference" />}
          actions={<Button>New Initiative</Button>}
        />
        <Panel title="Where They Are">Counts</Panel>
      </Page>,
    );
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("heading", { level: 1, name: "Initiatives" })).toBeInTheDocument();
    expect(screen.getByText("Everything you are working on, in one place.")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Where They Are" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "New Initiative" })).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it("a panel without a title is not announced as a region", () => {
    render(<Panel>Just content</Panel>);
    expect(screen.queryByRole("region")).toBeNull();
  });
});

describe("a banner that can be closed", () => {
  it("FND-13: a close button named Dismiss calls onDismiss and the banner passes axe", async () => {
    const onDismiss = vi.fn();
    const { container } = render(
      <Banner variant="warning" lead="Supplied model, imported as given." onDismiss={onDismiss}>
        Review it, then confirm it as the baseline.
      </Banner>,
    );
    await expectNoAxeViolations(container);
    await userEvent.setup().click(screen.getByRole("button", { name: "Dismiss" }));
    expect(onDismiss).toHaveBeenCalledOnce();
  });

  it("FND-13: without onDismiss there is no button", () => {
    render(<Banner variant="info">Nothing to close.</Banner>);
    expect(screen.queryByRole("button", { name: "Dismiss" })).toBeNull();
  });
});
