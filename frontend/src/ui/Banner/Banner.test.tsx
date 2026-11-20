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
