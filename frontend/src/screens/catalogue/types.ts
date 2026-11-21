import type { ReactNode } from "react";

export interface CatalogueState {
  /** What this state is, in words, for example "Disabled" or "Not recorded". */
  name: string;
  render: () => ReactNode;
  /** Leave room under the preview, because it opens something below itself, such as a menu. */
  tall?: boolean;
}

export interface CatalogueEntry {
  id: string;
  title: string;
  /** The exported component names this entry documents. A test fails if one has no entry. */
  covers: readonly string[];
  description: string;
  states: CatalogueState[];
}
