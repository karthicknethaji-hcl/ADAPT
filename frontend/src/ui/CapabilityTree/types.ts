import type { ReactNode } from "react";

/**
 * One row of the capability map. The map has four levels (spec 04): level 1 is the single top
 * level the tree sits under and is not drawn as a row; a level 2 row is a group, level 3 a
 * capability, level 4 a sub-capability.
 */
export interface TreeNode {
  /** The node's stored id, which is also the number shown (for example "1.1.2"). */
  id: string;
  name: string;
  level: 2 | 3 | 4;
  /** A short line after the name on a group, for example "3 capabilities". */
  summary?: string;
  /** The chips at the end of the row (status, Refined). The screen words them. */
  chips?: ReactNode;
  /** Shown only while this node is expanded. A level 4 node has none. */
  children?: TreeNode[];
}
