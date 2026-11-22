import type { CatalogueEntry } from "../types";
import { CONTENT_ENTRIES } from "./content";
import { CONTROL_ENTRIES } from "./controls";
import { DELIVERABLES_ENTRIES } from "./deliverables";
import { DESIGN_ENTRIES } from "./design";
import { DETAIL_PART_ENTRIES } from "./detailParts";
import { FINDINGS_ENTRIES } from "./findings";
import { FOUNDATION_ENTRIES } from "./foundation";
import { REFINE_DOCK_ENTRIES } from "./refineDock";
import { SCREEN_PART_ENTRIES } from "./screenParts";
import { SHELL_ENTRIES } from "./shell";
import { SWIMLANE_ENTRIES } from "./swimlane";

export const CATALOGUE_ENTRIES: CatalogueEntry[] = [
  ...FOUNDATION_ENTRIES,
  ...CONTROL_ENTRIES,
  ...CONTENT_ENTRIES,
  ...SHELL_ENTRIES,
  ...SCREEN_PART_ENTRIES,
  ...REFINE_DOCK_ENTRIES,
  ...SWIMLANE_ENTRIES,
  ...DETAIL_PART_ENTRIES,
  ...FINDINGS_ENTRIES,
  ...DESIGN_ENTRIES,
  ...DELIVERABLES_ENTRIES,
];
