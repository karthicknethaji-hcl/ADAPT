import { useId } from "react";
import { cx } from "../cx";
import styles from "./CapabilityTree.module.css";
import { TreeItem } from "./TreeItem";
import type { TreeNode } from "./types";

export type { TreeNode } from "./types";

interface CapabilityTreeProps {
  /** Names the list for a screen reader, for example "Capability map". */
  label: string;
  nodes: readonly TreeNode[];
  /** The ids of the nodes that are open. Controlled: Expand All and Collapse All are the screen's. */
  expanded: ReadonlySet<string>;
  onToggle: (id: string) => void;
  selectedId: string | null;
  onSelect: (id: string) => void;
}

/**
 * The capability map as an indented list (the prototype's tree): groups on a tinted bar, capabilities
 * under them, sub-capabilities under those. A group and a capability open and close with a plus or
 * minus button, and the whole row is a button that selects the node. Children are in the page only
 * while their parent is open. It holds no state of its own.
 */
export function CapabilityTree({
  label,
  nodes,
  expanded,
  onToggle,
  selectedId,
  onSelect,
}: CapabilityTreeProps) {
  const idBase = useId();
  return (
    <ul aria-label={label} className={cx(styles.list, styles.tree)}>
      {nodes.map((node) => (
        <TreeItem
          key={node.id}
          node={node}
          idBase={idBase}
          expanded={expanded}
          onToggle={onToggle}
          selectedId={selectedId}
          onSelect={onSelect}
        />
      ))}
    </ul>
  );
}
