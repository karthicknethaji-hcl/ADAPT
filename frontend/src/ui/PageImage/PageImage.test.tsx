// AIS-17 (the real page image in place of the prototype's placeholder): it says so while the image
// loads and when it could not be shown, so a missing image is never an empty box.
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { PageImage } from "./PageImage";

describe("PageImage", () => {
  it("AIS-17: the image has an alternative text that names the page, and loading is said in words", async () => {
    const { container } = render(<PageImage src="/page.png" alt="Page 3 of S1" />);
    const image = screen.getByAltText("Page 3 of S1");
    expect(image).toHaveAttribute("src", "/page.png");
    expect(screen.getByText("Loading the page image…")).toBeInTheDocument();
    await expectNoAxeViolations(container);
    fireEvent.load(image);
    expect(screen.queryByText("Loading the page image…")).toBeNull();
  });

  it("AIS-17: an image that cannot be shown says so and names the page", async () => {
    const { container } = render(<PageImage src="/missing.png" alt="Page 3 of S1" />);
    fireEvent.error(screen.getByAltText("Page 3 of S1"));
    expect(
      screen.getByText("The page image could not be shown. Page 3 of S1."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("img")).toBeNull();
    await expectNoAxeViolations(container);
  });
});
