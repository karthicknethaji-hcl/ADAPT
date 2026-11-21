// FND-09, FND-12: the evidence shows source, location, basis, confidence, provenance and
// verification in the same place and the same words. Display only; the content is synthetic.
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { EvidenceBlock } from "./EvidenceBlock";

const BASE = {
  sourceId: "S1",
  location: "p. 6",
  excerpt: "A synthetic quoted sentence.",
  basis: "Stated",
  confidence: "High",
  provenance: "Automated",
  verification: "verified",
} as const;

function term(name: string): HTMLElement {
  const dt = screen.getByText(name, { selector: "dt" });
  const dd = dt.nextElementSibling;
  if (!(dd instanceof HTMLElement)) throw new Error(`no value for ${name}`);
  return dd;
}

describe("EvidenceBlock", () => {
  it("FND-09 (display): it shows source ID, location, basis, confidence, provenance and verification", async () => {
    const { container } = render(<EvidenceBlock {...BASE} />);
    expect(screen.getByRole("region", { name: "Evidence" })).toBeInTheDocument();
    expect(screen.getByText("A synthetic quoted sentence.")).toBeInTheDocument();
    expect(term("Source")).toHaveTextContent("S1");
    expect(term("Location")).toHaveTextContent("p. 6");
    expect(term("Basis")).toHaveTextContent("Stated");
    expect(term("Confidence")).toHaveTextContent("High");
    expect(term("Provenance")).toHaveTextContent("Automated");
    expect(term("Verification")).toHaveTextContent("Verified");
    await expectNoAxeViolations(container);
  });

  it("FND-09, REF-04: the stored word Not recorded shows as a neutral chip, and a blank source reads Not recorded", async () => {
    const { container } = render(
      <EvidenceBlock
        {...BASE}
        sourceId=""
        location=""
        excerpt=""
        basis="Not recorded"
        confidence="Not recorded"
        provenance="Not recorded"
      />,
    );
    expect(term("Source")).toHaveTextContent("Not recorded");
    expect(term("Location")).toHaveTextContent("Not recorded");
    for (const name of ["Basis", "Confidence", "Provenance"]) {
      // the words carry the meaning, never the colour alone
      expect(within(term(name)).getByText("Not recorded")).toBeInTheDocument();
    }
    expect(screen.getByText("Not stated in source")).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it("FND-12: a unit with no source statement says Not stated in source, and the reason a person gave", () => {
    render(
      <EvidenceBlock
        {...BASE}
        excerpt=""
        provenance="Manual"
        addedReason="Raised in the workshop."
      />,
    );
    expect(screen.getByText("Not stated in source")).toBeInTheDocument();
    expect(screen.getByText(/Raised in the workshop\./)).toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).toBeNull();
  });

  it("FND-12: a unit that has a quote does not show Not stated in source", () => {
    render(<EvidenceBlock {...BASE} />);
    expect(screen.queryByText("Not stated in source")).toBeNull();
  });

  it.each([
    ["proposed", "Proposed"],
    ["verified", "Verified"],
    ["vision_spot_check_pending", "Spot-check pending"],
    ["verified_by_human", "Verified by a person"],
    ["rejected", "Rejected"],
  ] as const)("FND-17: verification %s is shown in words as %s", (verification, label) => {
    render(<EvidenceBlock {...BASE} verification={verification} />);
    expect(within(term("Verification")).getByText(label)).toBeInTheDocument();
  });

  it("CLAUDE.md rule 10: a legal or audit reference is flagged Verify externally", () => {
    const { rerender } = render(<EvidenceBlock {...BASE} />);
    expect(screen.queryByText("Verify externally")).toBeNull();
    rerender(<EvidenceBlock {...BASE} verifyExternally />);
    expect(screen.getByText("Verify externally")).toBeInTheDocument();
  });

  it("an empty source ID or location is Not recorded, not a blank", () => {
    render(<EvidenceBlock {...BASE} sourceId="" location="  " />);
    expect(term("Source")).toHaveTextContent("Not recorded");
    expect(term("Location")).toHaveTextContent("Not recorded");
  });

  it("FND-06, FND-09: a value that is not recorded says Not recorded, never a guess", () => {
    render(
      <EvidenceBlock
        {...BASE}
        basis={null}
        confidence={null}
        provenance={null}
        verification={null}
      />,
    );
    for (const name of ["Basis", "Confidence", "Provenance", "Verification"]) {
      expect(term(name)).toHaveTextContent("Not recorded");
    }
  });

  it("FND-06: a unit a person added with no reason on file says the reason is Not recorded", () => {
    render(<EvidenceBlock {...BASE} excerpt="" provenance="Manual" />);
    expect(screen.getByText(/Added by you. Your reason:/)).toHaveTextContent("Not recorded");
  });

  it("FND-17: the block is named by its own heading, so two on one page are not both just Evidence", () => {
    render(
      <>
        <EvidenceBlock {...BASE} />
        <EvidenceBlock {...BASE} sourceId="S2" />
      </>,
    );
    const blocks = screen.getAllByRole("region", { name: "Evidence" });
    expect(blocks).toHaveLength(2);
    for (const block of blocks) {
      const label = block.getAttribute("aria-labelledby");
      expect(label).not.toBeNull();
      expect(block.querySelector(`[id="${label}"]`)).toHaveTextContent("Evidence");
      expect(block).not.toHaveAttribute("aria-label");
    }
  });
});
