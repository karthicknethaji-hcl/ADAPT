// An accessibility check for tests: axe-core run on rendered markup (spec 01 FND-17, story S-F8).
//
// jsdom has no layout, so axe cannot compute colour contrast here. That rule is switched off, and
// contrast is proven from the token values instead (src/ui/tokens/contrast.test.ts) and checked by
// hand in Edge (docs/checks/M1b-manual-visual-checklist.md). Focus-ring visibility is manual too.
import axe from "axe-core";
import { expect } from "vitest";

interface AxeOptions {
  /** A fragment is not a whole page, so the landmark rules are off unless the test renders one. */
  wholePage?: boolean;
  /**
   * The catalogue page previews a top bar, a rail and a panel on a page that already has them, so
   * a landmark appears twice by construction. Those rules are off for it. Each shell component is
   * checked alone, as a whole page, in its own test.
   */
  previews?: boolean;
}

export async function expectNoAxeViolations(
  container: Element,
  { wholePage = false, previews = false }: AxeOptions = {},
): Promise<void> {
  const duplicates = !previews;
  const result = await axe.run(container, {
    rules: {
      "color-contrast": { enabled: false },
      region: { enabled: wholePage },
      "landmark-one-main": { enabled: wholePage },
      "page-has-heading-one": { enabled: wholePage },
      "landmark-unique": { enabled: duplicates },
      "heading-order": { enabled: duplicates },
      "landmark-no-duplicate-banner": { enabled: duplicates },
      "landmark-banner-is-top-level": { enabled: duplicates },
      "landmark-complementary-is-top-level": { enabled: duplicates },
    },
  });
  const summary = result.violations.map(
    (violation) =>
      `${violation.id}: ${violation.help} (${violation.nodes.map((node) => node.target.join(" ")).join(", ")})`,
  );
  expect(summary, "accessibility violations").toEqual([]);
}
