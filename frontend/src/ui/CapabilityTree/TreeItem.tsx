// One row of the capability tree and, while it is expanded, the list of its children. Used only by
// CapabilityTree, which owns the state: this holds none.
import { Button } from "../Button/Button";
import { cx } from "../cx";
import styles from "./CapabilityTree.module.css";
import type { TreeNode } from "./types";

interface TreeItemProps {
  node: TreeNode;
  /** Makes the id of this node's child list unique on the page. */
  idBase: string;
  expanded: ReadonlySet<string>;
  onToggle: (id: string) => void;
  selectedId: string | null;
  onSelect: (id: string) => void;
}

const NUMBER_STYLE = { 2: styles.number2, 3: styles.number3, 4: styles.number4 } as const;
const NAME_STYLE = { 2: styles.name2, 3: styles.name3, 4: styles.name4 } as const;

export function TreeItem({
  node,
  idBase,
  expanded,
  onToggle,
  selectedId,
  onSelect,
}: TreeItemProps) {
  const children = node.level === 4 ? [] : (node.children ?? []);
  const expandable = children.length > 0;
  const open = expandable && expanded.has(node.id);
  const listId = `${idBase}-${node.id}`;
  const selected = selectedId === node.id;

  // The toggle is the 44 px square with plus or minus. A group or capability with nothing under it
  // has nothing to open, so it gets a blank of the same width and its row lines up with the others.
  const toggle = expandable ? (
    <Button
      variant="secondary"
      iconOnly
      icon={open ? "minus" : "plus"}
      aria-expanded={open}
      aria-controls={open ? listId : undefined}
      onClick={() => onToggle(node.id)}
    >
      {`${open ? "Collapse" : "Expand"} ${node.name}`}
    </Button>
  ) : node.level === 4 ? null : (
    <span aria-hidden="true" className={styles.spacer} />
  );

  // The whole row is one button, so it is one target of at least 44 px. The spaces between the parts
  // are real text, so a screen reader hears "1.1 Define the job Hypothesis" and not one long word.
  const pick = (
    <button
      type="button"
      className={cx(
        styles.pick,
        node.level === 2 && styles.pickGroup,
        selected && styles.pickSelected,
      )}
      aria-current={selected ? "true" : undefined}
      onClick={() => onSelect(node.id)}
    >
      <span className={styles.title}>
        <span className={cx(styles.number, NUMBER_STYLE[node.level])}>{node.id}</span>{" "}
        <span className={cx(styles.name, NAME_STYLE[node.level])}>{node.name}</span>
      </span>
      {node.summary ? (
        <>
          {" "}
          <span className={styles.summary}>{node.summary}</span>
        </>
      ) : null}
      {node.chips ? (
        <>
          {" "}
          <span className={styles.chips}>{node.chips}</span>
        </>
      ) : null}
    </button>
  );

  const childList = open ? (
    <ul
      id={listId}
      className={cx(styles.list, node.level === 2 ? styles.capabilities : styles.subs)}
    >
      {children.map((child) => (
        <TreeItem
          key={child.id}
          node={child}
          idBase={idBase}
          expanded={expanded}
          onToggle={onToggle}
          selectedId={selectedId}
          onSelect={onSelect}
        />
      ))}
    </ul>
  ) : null;

  if (node.level === 2) {
    return (
      <li>
        <div className={cx(styles.group, selected && styles.groupSelected)}>
          {toggle}
          {pick}
        </div>
        {childList}
      </li>
    );
  }
  if (node.level === 3) {
    return (
      <li>
        <div className={styles.row}>
          {toggle}
          {pick}
        </div>
        {childList}
      </li>
    );
  }
  return <li className={styles.leaf}>{pick}</li>;
}
