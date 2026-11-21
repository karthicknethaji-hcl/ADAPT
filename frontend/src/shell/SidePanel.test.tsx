// FND-04, FND-17: the panel takes focus when a person opens it, and not from a page that loads with
// it already open (the catalogue previews).
import { render, screen } from "@testing-library/react";
import { StrictMode } from "react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../test/axe";
import { Chip, DetailList, SectionLabel } from "../ui";
import { SidePanel } from "./SidePanel";

describe("SidePanel", () => {
  it("FND-17: a panel that is open on first render leaves focus where it was, even in StrictMode", () => {
    render(
      <StrictMode>
        <button type="button">Elsewhere</button>
        <SidePanel open mode="help" id="p" onClose={() => {}} />
      </StrictMode>,
    );
    expect(screen.getByRole("complementary", { name: "Help" })).not.toHaveFocus();
    expect(document.body).toHaveFocus();
  });

  it("FND-17: opening it later moves focus in, and closing it puts focus back", () => {
    const { rerender } = render(
      <>
        <button type="button">Opener</button>
        <SidePanel open={false} mode="help" id="p" onClose={() => {}} />
      </>,
    );
    const opener = screen.getByRole("button", { name: "Opener" });
    opener.focus();
    rerender(
      <>
        <button type="button">Opener</button>
        <SidePanel open mode="help" id="p" onClose={() => {}} />
      </>,
    );
    expect(screen.getByRole("complementary", { name: "Help" })).toHaveFocus();
    rerender(
      <>
        <button type="button">Opener</button>
        <SidePanel open={false} mode="help" id="p" onClose={() => {}} />
      </>,
    );
    expect(opener).toHaveFocus();
  });

  it("FND-17: a panel that stays open while another item is chosen puts focus back on the item chosen last, not the first (M5 end-to-end check)", () => {
    const page = (open: boolean) => (
      <>
        <button type="button">First card</button>
        <button type="button">Second card</button>
        <SidePanel open={open} mode="help" id="p" onClose={() => {}} />
      </>
    );
    const { rerender } = render(page(false));
    const first = screen.getByRole("button", { name: "First card" });
    const second = screen.getByRole("button", { name: "Second card" });
    first.focus();
    rerender(page(true));
    second.focus(); // a click on another card while the panel is open
    rerender(page(false));
    expect(second).toHaveFocus();
  });

  it("FND-17: Escape closes it after a click in the page has taken focus out of the panel", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(
      <>
        <button type="button">Elsewhere</button>
        <SidePanel open mode="help" id="p" onClose={onClose} />
      </>,
    );
    await user.click(screen.getByRole("button", { name: "Elsewhere" }));
    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("S-F1, FND-04: help is unchanged: it is labelled Help, titled Help, and says so when it has nothing to say", () => {
    render(<SidePanel open mode="help" id="p" onClose={() => {}} />);
    const panel = screen.getByRole("complementary", { name: "Help" });
    expect(screen.getByRole("heading", { level: 2, name: "Help" })).toBeInTheDocument();
    expect(panel).toHaveTextContent("Help is not available for this screen yet.");
  });

  describe("details mode", () => {
    function details(onClose = () => {}) {
      return (
        <SidePanel
          open
          mode="details"
          id="d"
          chip="1.1"
          heading="Define the job and hazards"
          onClose={onClose}
        >
          <SectionLabel first>Where It Sits</SectionLabel>
          <p>Level 3, capability.</p>
          <SectionLabel>Status and Basis</SectionLabel>
          <DetailList
            items={[
              { label: "Status", value: <Chip variant="blue">Hypothesis</Chip> },
              { label: "Basis", value: "Inferred from industry knowledge." },
            ]}
          />
        </SidePanel>
      );
    }

    it("F4, FND-04: the panel is labelled as the details of the selected item", () => {
      render(details());
      expect(
        screen.getByRole("complementary", { name: "Details of the selected item" }),
      ).toBeInTheDocument();
      expect(screen.queryByRole("complementary", { name: "Help" })).toBeNull();
    });

    it("F4: the header shows the id chip, then the item's name as the panel's heading, then Close", () => {
      render(details());
      const heading = screen.getByRole("heading", { level: 2, name: "Define the job and hazards" });
      const chip = screen.getByText("1.1");
      const close = screen.getByRole("button", { name: "Close" });
      expect(chip.compareDocumentPosition(heading) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
      expect(
        heading.compareDocumentPosition(close) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    });

    it("F4: the name is on one line with its full text as a tooltip", () => {
      render(details());
      expect(
        screen.getByRole("heading", { name: "Define the job and hazards" }).parentElement,
      ).toHaveAttribute("title", "Define the job and hazards");
    });

    it("F4: without a chip only the name and Close are in the header", () => {
      render(<SidePanel open mode="details" id="d" heading="A name" onClose={() => {}} />);
      expect(screen.getByRole("heading", { name: "A name" })).toBeInTheDocument();
      expect(screen.getByRole("complementary").querySelector(".chip")).toBeNull();
      expect(screen.getByRole("button", { name: "Close" })).toBeInTheDocument();
    });

    it("F4: the body holds what it is given, such as sections and a detail list", () => {
      render(details());
      expect(screen.getByRole("heading", { level: 3, name: "Where It Sits" })).toBeInTheDocument();
      expect(
        screen.getByRole("heading", { level: 3, name: "Status and Basis" }),
      ).toBeInTheDocument();
      expect(screen.getByText("Hypothesis")).toBeInTheDocument();
      expect(screen.getByText("Inferred from industry knowledge.")).toBeInTheDocument();
    });

    it("F4: with nothing to show it does not say that help is missing", () => {
      render(<SidePanel open mode="details" id="d" heading="A name" onClose={() => {}} />);
      expect(screen.queryByText(/Help is not available/)).toBeNull();
    });

    it("F4, FND-17: Close closes it, and so does Escape", async () => {
      const user = userEvent.setup();
      const onClose = vi.fn();
      render(details(onClose));
      await user.click(screen.getByRole("button", { name: "Close" }));
      await user.keyboard("{Escape}");
      expect(onClose).toHaveBeenCalledTimes(2);
    });

    it("FND-17: opening it later moves focus in, as help does", () => {
      const { rerender } = render(
        <>
          <button type="button">Opener</button>
          <SidePanel open={false} mode="details" id="d" heading="A name" onClose={() => {}} />
        </>,
      );
      screen.getByRole("button", { name: "Opener" }).focus();
      rerender(
        <>
          <button type="button">Opener</button>
          <SidePanel open mode="details" id="d" heading="A name" onClose={() => {}} />
        </>,
      );
      expect(
        screen.getByRole("complementary", { name: "Details of the selected item" }),
      ).toHaveFocus();
    });

    it("FND-04: heading and chip are only for details, and details needs its heading (checked by the type)", () => {
      // Each line below must fail to compile; tsc fails this file if one of them stops failing.
      const refused: unknown[] = [
        // @ts-expect-error a help panel has no heading of its own
        <SidePanel open mode="help" id="p" heading="Nope" onClose={() => {}} />,
        // @ts-expect-error a help panel has no chip
        <SidePanel open mode="help" id="p" chip="1.1" onClose={() => {}} />,
        // @ts-expect-error a details panel needs its heading
        <SidePanel open mode="details" id="q" onClose={() => {}} />,
      ];
      expect(refused).toHaveLength(3);
    });

    it("S-F8, FND-17: it passes axe", async () => {
      const { container } = render(details());
      await expectNoAxeViolations(container);
    });
  });

  it("an open dialog takes the Escape, and the panel stays", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(
      <>
        <SidePanel open mode="help" id="p" onClose={onClose} />
        <div role="alertdialog" aria-label="Sure?" />
      </>,
    );
    await user.keyboard("{Escape}");
    expect(onClose).not.toHaveBeenCalled();
  });

  it("F4: an Escape that closes an open menu does not also close the panel", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(
      <>
        <SidePanel open mode="help" id="p" onClose={onClose} />
        <div
          role="menu"
          aria-label="Actions"
          tabIndex={0}
          onKeyDown={(event) => {
            if (event.key === "Escape") event.preventDefault();
          }}
        />
      </>,
    );
    screen.getByRole("menu").focus();
    await user.keyboard("{Escape}");
    expect(onClose).not.toHaveBeenCalled();
  });
});
