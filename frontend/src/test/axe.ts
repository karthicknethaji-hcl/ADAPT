// An accessibility check for tests: axe-core run on rendered markup (spec 01 FND-17, story S-F8).
//
// jsdom has no layout, so axe cannot compute colour contrast here. That rule is switched off, and
// contrast is proven from the token values instead (src/ui/tokens/contrast.test.ts) and checked by
// hand in Edge (docs/checks/M1b-manual-visual-checklist.md). Focus-ring visibility is manual too.
import axe from "axe-core";
import { expect } from "vitest";

interface AxeOptions {
  /** A fragment is not a whole page, so the landmark rule is off unless the test renders one. */
  wholePage?: boolean;
}

export async function expectNoAxeViolations(
  container: Element,
  { wholePage = false }: AxeOptions = {},
): Promise<void> {
  const result = await axe.run(container, {
    rules: {
      "color-contrast": { enabled: false },
      region: { enabled: wholePage },
      "landmark-one-main": { enabled: wholePage },
      "page-has-heading-one": { enabled: wholePage },
    },
  });
  const summary = result.violations.map(
    (violation) =>
      `${violation.id}: ${violation.help} (${violation.nodes.map((node) => node.target.join(" ")).join(", ")})`,
  );
  expect(summary, "accessibility violations").toEqual([]);
}
