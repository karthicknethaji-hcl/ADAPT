// The top bar (spec 01 FND-01): the breadcrumb (Blueprint Studio, then the initiative name when one
// is open), the Help button, and the account menu, on a solid navy bar as in the prototype. No
// "Restart Prototype", no Sign Out screen.
import { Link } from "react-router";
import { Button } from "../ui";
import styles from "./TopBar.module.css";
import { UserMenu } from "./UserMenu";
import type { ActorState } from "./useActor";

interface TopBarProps {
  initiativeName: string | null;
  actor: ActorState;
  helpOpen: boolean;
  helpPanelId: string;
  onToggleHelp: () => void;
  onRetryActor?: () => void;
  /** The breadcrumb landmark name. Previews give each a different one. */
  breadcrumbLabel?: string;
}

export function TopBar({
  initiativeName,
  actor,
  helpOpen,
  helpPanelId,
  onToggleHelp,
  onRetryActor,
  breadcrumbLabel = "Breadcrumb",
}: TopBarProps) {
  return (
    <header className={styles.bar}>
      <nav aria-label={breadcrumbLabel}>
        <ol className={styles.crumbs}>
          <li className={styles.crumb}>
            {initiativeName === null ? (
              <span className={styles.product} aria-current="page">
                Blueprint Studio
              </span>
            ) : (
              <Link to="/" className={styles.product}>
                Blueprint Studio
              </Link>
            )}
          </li>
          {initiativeName === null ? null : (
            <li className={styles.crumb} aria-current="page">
              <span aria-hidden="true" className={styles.separator}>
                /
              </span>
              {initiativeName}
            </li>
          )}
        </ol>
      </nav>
      <div className={styles.actions}>
        <Button
          variant="inverse"
          icon="help"
          aria-expanded={helpOpen}
          aria-controls={helpOpen ? helpPanelId : undefined}
          onClick={onToggleHelp}
        >
          Help
        </Button>
        <UserMenu actor={actor} onRetry={onRetryActor} tone="onDark" />
      </div>
    </header>
  );
}
