// The notice of a screen, or a part of one, that a later milestone builds: which milestone and what it
// will hold. It is the body of a pending page and of a tab of the Discover findings screen.
import { Banner } from "../../ui";
import type { PendingPageSpec } from "./pages";

interface PendingNoticeProps {
  page: PendingPageSpec;
  /** The title of the notice; "Built in milestone <milestone>" when left out. */
  title?: string;
}

export function PendingNotice({ page, title }: PendingNoticeProps) {
  return (
    <Banner variant="info" title={title ?? `Built in milestone ${page.milestone}`}>
      This screen is not built yet. It will hold: {page.holds}
    </Banner>
  );
}
