// Tabs with the WAI-ARIA keyboard pattern: one tab stop, Left and Right move between tabs, Home and
// End jump to the ends, and the tab under focus is the one shown.
import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { cx } from "../cx";
import styles from "./Tabs.module.css";

export interface TabItem {
  id: string;
  label: string;
  panel: ReactNode;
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
}

export function Tabs({ label, tabs, initial, value, onChange }: TabsProps) {
  const base = useId();
  const [internal, setInternal] = useState(initial ?? tabs[0]?.id ?? "");
  // A selected id that matches no tab (a stale value) falls back to the first, so the tab list
  // always has one tab stop and one visible panel.
  const wanted = value ?? internal;
  const selected = tabs.some((tab) => tab.id === wanted) ? wanted : (tabs[0]?.id ?? "");
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);

  function select(index: number) {
    const tab = tabs[index];
    if (!tab) return;
    setInternal(tab.id);
    onChange?.(tab.id);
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

  return (
    <div>
      <div role="tablist" aria-label={label} className={styles.list}>
        {tabs.map((tab, index) => {
          const active = tab.id === selected;
          return (
            <button
              key={tab.id}
              ref={(element) => {
                buttons.current[index] = element;
              }}
              type="button"
              role="tab"
              id={`${base}-tab-${tab.id}`}
              aria-selected={active}
              aria-controls={`${base}-panel-${tab.id}`}
              tabIndex={active ? 0 : -1}
              className={cx(styles.tab, active && styles.active)}
              onClick={() => select(index)}
              onKeyDown={(event) => onKeyDown(event, index)}
            >
              {tab.label}
            </button>
          );
        })}
      </div>
      {tabs.map((tab) => (
        <div
          key={tab.id}
          role="tabpanel"
          id={`${base}-panel-${tab.id}`}
          aria-labelledby={`${base}-tab-${tab.id}`}
          hidden={tab.id !== selected}
          tabIndex={0}
          className={styles.panel}
        >
          {tab.id === selected ? tab.panel : null}
        </div>
      ))}
    </div>
  );
}
