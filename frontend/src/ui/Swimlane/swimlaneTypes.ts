import type { StepBadgeSpec } from "../StepBadge/StepBadge";
import type { ConnectDirection, ConnectState } from "./connect";
import type { SwimlaneLayout } from "./layoutSwimlane";

/** What a card shows besides what the layout knows (its label, stage, role and shape). */
export interface SwimlaneStepInfo {
  /** Where the step comes from, for example "S1, page 6". Null: Not recorded. */
  source: string | null;
  badges?: readonly StepBadgeSpec[];
}

export interface SwimlaneProps {
  /** Names the scrolling region for a screen reader, for example "Process map, swimlane". */
  label: string;
  layout: SwimlaneLayout;
  /** Display data by step id. A step with no entry shows Not recorded as its source. */
  steps: Readonly<Record<string, SwimlaneStepInfo>>;
  selectedId?: string | null;
  /** Steps dimmed by a filter, for example "Needs Review". */
  dimmedIds?: ReadonlySet<string>;
  rejectedIds?: ReadonlySet<string>;
  /** Connect mode, from connectTargets. */
  connect?: ConnectState | null;
  onSelect: (stepId: string) => void;
  onConnectStart?: (stepId: string, direction: ConnectDirection) => void;
  onConnectComplete?: (stepId: string) => void;
  onConnectCancel?: () => void;
  /** Gives the selected step's arrows a remove button each. */
  onRemoveFlow?: (from: string, to: string) => void;
  /** The tallest the map grows before it scrolls inside its card, in pixels. */
  maxHeight?: number;
  /** Take the height its parent has left and scroll inside it (the parent is a column with a set
   * height and `min-height: 0`), as the Process Map's card does. */
  fill?: boolean;
  /** Bring this step into view, in the middle of the map. A new object asks again for the same
   * step (Review Next pressed twice on the only step that needs a look). */
  reveal?: { stepId: string } | null;
  /** No connect buttons: the map is frozen (an approved baseline). Steps can still be chosen. */
  readOnly?: boolean;
}
