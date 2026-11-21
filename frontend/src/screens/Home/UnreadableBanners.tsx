// An initiative that could not be read is said apart, with its folder and file, and never hides the
// others (spec 03 section 5.4, Partial). A banner list stands in for the unreadable card until the
// Designer approves one (gap 11).
import type { UnreadableEntry } from "../../api/client";
import { Banner, Stack } from "../../ui";

export function UnreadableBanners({ items }: { items: UnreadableEntry[] }) {
  if (items.length === 0) return null;
  return (
    <Stack gap="2">
      {items.map((item) => (
        <Banner key={item.folder} variant="warning" title="Could not be read">
          {item.folder}: {item.path} ({item.reason}). The other initiatives are shown.
        </Banner>
      ))}
    </Stack>
  );
}
