// DIS-13, R14, FND-17: the connect bar is a status region with the sentence, the rule and Cancel.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { ConnectBar } from "./ConnectBar";

describe("DIS-13, R14: the connect bar", () => {
  it("R14: it is a status region with the bold sentence and the rule of the prototype", () => {
    render(<ConnectBar onCancel={() => {}}>Choose the step that follows ST-04.</ConnectBar>);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("Choose the step that follows ST-04.");
    expect(status).toHaveTextContent(
      "Flows run left to right. Steps you can connect are outlined.",
    );
    expect(status.querySelector("strong")?.textContent).toBe("Choose the step that follows ST-04.");
  });

  it("DIS-13: Cancel cancels", async () => {
    const onCancel = vi.fn();
    render(<ConnectBar onCancel={onCancel}>Choose the step that follows ST-04.</ConnectBar>);
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("R14: Escape on Cancel cancels too", async () => {
    const onCancel = vi.fn();
    render(<ConnectBar onCancel={onCancel}>Choose the step that follows ST-04.</ConnectBar>);
    screen.getByRole("button", { name: "Cancel" }).focus();
    await userEvent.keyboard("{Escape}");
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("FND-17: it passes axe", async () => {
    const { container } = render(
      <ConnectBar onCancel={() => {}}>Choose the step that comes before ST-04.</ConnectBar>,
    );
    await expectNoAxeViolations(container);
  });
});
