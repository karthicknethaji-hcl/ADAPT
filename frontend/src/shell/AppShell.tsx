// The shell around every screen (spec 01 FND-01 to FND-05): top bar, left rail, the screen, and the
// one right-hand panel. It owns two pieces of state, whether the rail is collapsed and whether the
// panel is open, and nothing else. With an initiative open the caller passes it in; M1 has no way
// to open one, so the app passes null and the tests and the catalogue pass a synthetic one.
import { useId, useState, type ReactNode } from "react";
import { cx } from "../ui";
import styles from "./AppShell.module.css";
import { Rail, type RailInitiative } from "./Rail";
import { SidePanel } from "./SidePanel";
import { TopBar } from "./TopBar";
import type { ActorState } from "./useActor";
import { useNarrowScreen } from "./useNarrowScreen";

interface AppShellProps {
  initiative?: RailInitiative | null;
  actor: ActorState;
  /** Try loading the local user again after a failure. */
  onRetryActor?: () => void;
  /** What this screen has to say in the Help panel. Without it the panel says there is none. */
  help?: ReactNode;
  children: ReactNode;
}

export function AppShell({
  initiative = null,
  actor,
  onRetryActor,
  help,
  children,
}: AppShellProps) {
  const [chosenCollapsed, setCollapsed] = useState(false);
  // On a narrow screen (or at high zoom) the rail stays collapsed and its toggle is not offered.
  const narrow = useNarrowScreen();
  const collapsed = chosenCollapsed || narrow;
  const [helpOpen, setHelpOpen] = useState(false);
  const helpPanelId = useId();
  return (
    <div className={cx(styles.shell, collapsed && styles.collapsed, helpOpen && styles.withPanel)}>
      <a href="#main-content" className={styles.skip}>
        Skip to main content
      </a>
      <div className={styles.top}>
        <TopBar
          initiativeName={initiative?.name ?? null}
          actor={actor}
          onRetryActor={onRetryActor}
          helpOpen={helpOpen}
          helpPanelId={helpPanelId}
          onToggleHelp={() => setHelpOpen((open) => !open)}
        />
      </div>
      <Rail
        initiative={initiative}
        collapsed={collapsed}
        onToggle={narrow ? undefined : () => setCollapsed((c) => !c)}
      />
      <main id="main-content" tabIndex={-1} className={styles.main}>
        {children}
      </main>
      <SidePanel open={helpOpen} mode="help" id={helpPanelId} onClose={() => setHelpOpen(false)}>
        {help}
      </SidePanel>
    </div>
  );
}
