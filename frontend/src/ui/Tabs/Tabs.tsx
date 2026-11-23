// Tabs with the WAI-ARIA keyboard pattern: one tab stop, Left and Right move between tabs, Home and
// End jump to the ends, and the tab under focus is the one shown. `Tabs` is a list and its panels
// together. `TabList` and `TabPanel` are the same two parts for a screen that keeps the list fixed
// under its header while the panel scrolls (the Discover findings screen, the prototype's `utab`).
import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { cx } from "../cx";
import styles from "./Tabs.module.css";

export interface TabItem {
  id: string;
  label: string;
  panel: ReactNode;
}

/** boxed: the bordered tabs of the library. underline: the prototype's `utab` strip, plain words
 * with a 3 px purple bar under the chosen one, on a white band with a hairline under it. */
type TabLook = "boxed" | "underline";

interface TabListProps {
  /** Names the tab list for a screen reader. */
  label: string;
  tabs: readonly { id: string; label: string }[];
  /** The id of the chosen tab. */
  value: string;
  onChange: (id: string) => void;
  /** Ties each tab to its panel; give the same value to the TabPanel of each tab. */
  idBase: string;
  look?: TabLook;
  /** Drawn at the right end of the strip, on the same line as the tabs and adding no height: the
   * status chip of what the tabs are about (UIR-04). It is not a tab, so it stays outside the
   * tablist element. Only for the underline look. */
  trailing?: ReactNode;
  /** Names the trailing item for a screen reader, for example "State of the findings". */
  trailingLabel?: string;
}

export function TabList({
  label,
  tabs,
  value,
  onChange,
  idBase,
  look = "boxed",
  trailing,
  trailingLabel,
}: TabListProps) {
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);

  function select(index: number) {
    const tab = tabs[index];
    if (!tab) return;
    onChange(tab.id);
    buttons.current[index]?.focus();
  }

  function onKeyDown(event: KeyboardEvent, index: number) {
    const last = tabs.length - 1;
    const target: Record<string, number> = {
      ArrowRight: index === last ? 0 : index + 1,
      ArrowLeft: index === 0 ? last : index - 1,
      Home: 0,
      End: last,
    };
    const next = target[event.key];
    if (next === undefined) return;
    event.preventDefault();
    select(next);
  }

  const list = (
    <div
      role="tablist"
      aria-label={label}
      className={cx(
        styles.list,
        look === "underline" && styles.underlineList,
        trailing !== undefined && styles.listWithTrailing,
      )}
    >
      {tabs.map((tab, index) => {
        const active = tab.id === value;
        return (
          <button
            key={tab.id}
            ref={(element) => {
              buttons.current[index] = element;
            }}
            type="button"
            role="tab"
            id={`${idBase}-tab-${tab.id}`}
            aria-selected={active}
            aria-controls={`${idBase}-panel-${tab.id}`}
            tabIndex={active ? 0 : -1}
            className={cx(
              look === "underline" ? styles.underlineTab : styles.tab,
              active && (look === "underline" ? styles.underlineActive : styles.active),
            )}
            onClick={() => select(index)}
            onKeyDown={(event) => onKeyDown(event, index)}
          >
            {tab.label}
          </button>
        );
      })}
    </div>
  );
  if (trailing === undefined) return list;
  return (
    <div className={styles.strip}>
      {list}
      <div
        className={styles.trailing}
        role={trailing ? "group" : undefined}
        aria-label={trailing ? trailingLabel : undefined}
      >
        {trailing}
      </div>
    </div>
  );
}

interface TabPanelProps {
  idBase: string;
  id: string;
  selected: boolean;
  /** The panel is a column that takes the height its parent has left, for content that scrolls
   * inside itself (the Process Map). */
  fill?: boolean;
  /** Keep the content in the page, hidden, while the tab is not chosen, so what the person was doing
   * in it (a view, a selection, a draft) is there when they come back. */
  keepMounted?: boolean;
  children: ReactNode;
}

/** The panel of one tab. Only the chosen one holds its content, unless it is kept mounted. */
export function TabPanel({
  idBase,
  id,
  selected,
  fill = false,
  keepMounted = false,
  children,
}: TabPanelProps) {
  return (
    <div
      role="tabpanel"
      id={`${idBase}-panel-${id}`}
      aria-labelledby={`${idBase}-tab-${id}`}
      hidden={!selected}
      tabIndex={0}
      className={cx(styles.panel, fill && styles.fillPanel)}
    >
      {selected || keepMounted ? children : null}
    </div>
  );
}

interface TabsProps {
  /** Names the tab list for a screen reader. */
  label: string;
  tabs: TabItem[];
  /** The tab shown first when uncontrolled. Defaults to the first. */
  initial?: string;
  /** Pass both value and onChange to control it from outside. */
  value?: string;
  onChange?: (id: string) => void;
  look?: TabLook;
  /** See TabList: an item at the right end of the strip, such as a status chip. */
  trailing?: ReactNode;
  trailingLabel?: string;
}

export function Tabs({
  label,
  tabs,
  initial,
  value,
  onChange,
  look = "boxed",
  trailing,
  trailingLabel,
}: TabsProps) {
  const base = useId();
  const [internal, setInternal] = useState(initial ?? tabs[0]?.id ?? "");
  // A selected id that matches no tab (a stale value) falls back to the first, so the tab list
  // always has one tab stop and one visible panel.
  const wanted = value ?? internal;
  const selected = tabs.some((tab) => tab.id === wanted) ? wanted : (tabs[0]?.id ?? "");

  return (
    <div>
      <TabList
        label={label}
        tabs={tabs}
        value={selected}
        idBase={base}
        look={look}
        trailing={trailing}
        trailingLabel={trailingLabel}
        onChange={(id) => {
          setInternal(id);
          onChange?.(id);
        }}
      />
      {tabs.map((tab) => (
        <TabPanel key={tab.id} idBase={base} id={tab.id} selected={tab.id === selected}>
          {tab.panel}
        </TabPanel>
      ))}
    </div>
  );
}
