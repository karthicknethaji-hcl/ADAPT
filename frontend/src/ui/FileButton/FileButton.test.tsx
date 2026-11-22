// S-F8 (the library), DIS-02, DIS-03: the button opens the file picker, a chosen file is reported,
// the same file can be chosen again, and a disabled button reports nothing. Synthetic files only.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { FileButton } from "./FileButton";

const pdf = (name: string) => new File(["x"], name, { type: "application/pdf" });

function setup(disabled = false) {
  const onFiles = vi.fn();
  const view = render(
    <FileButton accept=".pdf" multiple icon="plus" disabled={disabled} onFiles={onFiles}>
      Upload More Files
    </FileButton>,
  );
  const input = view.container.querySelector<HTMLInputElement>('input[type="file"]');
  if (input === null) throw new Error("the file input is missing");
  return { ...view, onFiles, input };
}

describe("FileButton", () => {
  it("S-F8: it is one button named by its words, and axe finds nothing", async () => {
    const { container } = setup();
    expect(screen.getByRole("button", { name: "Upload More Files" })).toBeEnabled();
    await expectNoAxeViolations(container);
  });

  it("DIS-02: the button opens the picker, and the files chosen are reported", async () => {
    const { input, onFiles } = setup();
    const open = vi.spyOn(input, "click");
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Upload More Files" }));
    expect(open).toHaveBeenCalledTimes(1);
    await user.upload(input, [pdf("a.pdf"), pdf("b.pdf")]);
    expect(onFiles).toHaveBeenCalledTimes(1);
    expect(onFiles.mock.calls[0]?.[0].map((file: File) => file.name)).toEqual(["a.pdf", "b.pdf"]);
  });

  it("DIS-02: choosing the same file again still counts", async () => {
    const { input, onFiles } = setup();
    const user = userEvent.setup();
    await user.upload(input, pdf("a.pdf"));
    await user.upload(input, pdf("a.pdf"));
    expect(onFiles).toHaveBeenCalledTimes(2);
  });

  it("FND-17: a disabled button reports nothing", async () => {
    const { input, onFiles } = setup(true);
    expect(screen.getByRole("button", { name: "Upload More Files" })).toBeDisabled();
    expect(input).toBeDisabled();
    expect(onFiles).not.toHaveBeenCalled();
  });
});
