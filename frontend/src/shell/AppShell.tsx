// The shell around every screen (spec 01 FND-01 to FND-05): top bar, left rail (with the user card at its
// foot), the screen, and the one right-hand panel. It owns two pieces of state, whether the rail is collapsed and whether the
// panel is open, and nothing else. With an initiative open the caller passes it in; M1 has no way
// to open one, so the app passes null and the tests and the catalogue pass a synthetic one.
import { useCallback, useId, useMemo, useState, type ReactNode } from "react";
import { cx } from "../ui";
import styles from "./AppShell.module.css";
import { Rail, type RailInitiative } from "./Rail";
import { SidePanel } from "./SidePanel";
import {
  SidePanelContext,
  type DetailsSpec,
  type PanelState,
  type SidePanelApi,
} from "./SidePanelContext";
import { TopBar } from "./TopBar";
import type { ActorState } from "./useActor";
import { UserMenu } from "./UserMenu";
import { useNarrowScreen } from "./useNarrowScreen";

interface AppShellProps {
  initiative?: RailInitiative | null;
  /** The page's name for the breadcrumb when no initiative is open, for example "New Initiative". */
  pageName?: string;
  actor: ActorState;
  /** Try loading the local user again after a failure. */
  onRetryActor?: () => void;
  /** What this screen has to say in the Help panel. Without it the panel says there is none. */
  help?: ReactNode;
  children: ReactNode;
}

export function AppShell({
  initiative = null,
  pageName,
  actor,
  onRetryActor,
  help,
  children,
}: AppShellProps) {
  const [chosenCollapsed, setCollapsed] = useState(false);
  // On a narrow screen (or at high zoom) the rail stays collapsed and its toggle is not offered.
  const narrow = useNarrowScreen();
  const collapsed = chosenCollapsed || narrow;
  const [panel, setPanel] = useState<PanelState>("closed");
  const [details, setDetails] = useState<DetailsSpec | null>(null);
  const [slot, setSlot] = useState<HTMLElement | null>(null);
  // What the open screen says in the Help panel (a screen gives it with useHelp).
  const [screenHelp, setScreenHelp] = useState<ReactNode | null>(null);
  const helpOpen = panel === "help";
  const helpPanelId = useId();
  const openDetails = useCallback((spec: DetailsSpec) => {
    setDetails(spec);
    setPanel("details");
  }, []);
  const closeDetails = useCallback(() => {
    setPanel((current) => (current === "details" ? "closed" : current));
  }, []);
  const panelApi = useMemo<SidePanelApi>(
    () => ({ panel, openDetails, closeDetails, slot, setHelp: setScreenHelp }),
    [panel, openDetails, closeDetails, slot],
  );
  return (
    <SidePanelContext.Provider value={panelApi}>
      <div
        className={cx(
          styles.shell,
          collapsed && styles.collapsed,
          panel !== "closed" && styles.withPanel,
        )}
      >
        <a href="#main-content" className={styles.skip}>
          Skip to main content
        </a>
        <div className={styles.top}>
          <TopBar
            initiativeName={initiative?.name ?? null}
            pageName={pageName}
            helpOpen={helpOpen}
            helpPanelId={helpPanelId}
            onToggleHelp={() => setPanel((current) => (current === "help" ? "closed" : "help"))}
          />
        </div>
        <Rail
          initiative={initiative}
          collapsed={collapsed}
          onToggle={narrow ? undefined : () => setCollapsed((c) => !c)}
          account={<UserMenu actor={actor} onRetry={onRetryActor} collapsed={collapsed} />}
        />
        <main id="main-content" tabIndex={-1} className={styles.main}>
          {children}
        </main>
        {panel === "details" && details !== null ? (
          <SidePanel
            open
            mode="details"
            id={helpPanelId}
            heading={details.heading}
            chip={details.chip}
            onClose={() => setPanel("closed")}
          >
            <div ref={setSlot} />
          </SidePanel>
        ) : (
          <SidePanel
            open={helpOpen}
            mode="help"
            id={helpPanelId}
            onClose={() => setPanel("closed")}
          >
            {help ?? screenHelp}
          </SidePanel>
        )}
      </div>
    </SidePanelContext.Provider>
  );
}
