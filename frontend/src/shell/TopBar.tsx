// The top bar (spec 01 FND-01, changed by UIR-11): the breadcrumb (Blueprint Studio, then the initiative
// name when one is open) and the Help button, on a solid navy bar as in the prototype. The account
// menu is the user card at the foot of the left rail, so there is no avatar here. No "Restart
// Prototype", no Sign Out screen.
import { Link } from "react-router";
import { Button } from "../ui";
import styles from "./TopBar.module.css";

interface TopBarProps {
  initiativeName: string | null;
  /** The name of the page when no initiative is open and the page is not Home, for example "New
   * Initiative" (the prototype's breadcrumb on the form). An open initiative's name wins. */
  pageName?: string;
  helpOpen: boolean;
  helpPanelId: string;
  onToggleHelp: () => void;
  /** The breadcrumb landmark name. Previews give each a different one. */
  breadcrumbLabel?: string;
}

export function TopBar({
  initiativeName,
  pageName,
  helpOpen,
  helpPanelId,
  onToggleHelp,
  breadcrumbLabel = "Breadcrumb",
}: TopBarProps) {
  // The second crumb is the open initiative, or else the page. Home has neither.
  const trail = initiativeName ?? pageName ?? null;
  return (
    <header className={styles.bar}>
      <nav aria-label={breadcrumbLabel}>
        <ol className={styles.crumbs}>
          <li className={styles.crumb}>
            {trail === null ? (
              <span className={styles.product} aria-current="page">
                Blueprint Studio
              </span>
            ) : (
              <Link to="/" className={styles.product}>
                Blueprint Studio
              </Link>
            )}
          </li>
          {trail === null ? null : (
            <li className={styles.crumb} aria-current="page">
              <span aria-hidden="true" className={styles.separator}>
                /
              </span>
              {trail}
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
      </div>
    </header>
  );
}
