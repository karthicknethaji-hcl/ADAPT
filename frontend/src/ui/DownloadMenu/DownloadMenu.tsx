import { Button } from "../Button/Button";
import { Menu, type MenuItem } from "../Menu/Menu";

export interface DownloadFormat {
  /** The format as the person reads it, for example "Excel Workbook (.xlsx)". */
  label: string;
  onSelect: () => void;
  disabled?: boolean;
  /** Why a disabled format is unavailable. Shown under its label. */
  disabledReason?: string;
}

interface DownloadMenuProps {
  /** What is being downloaded, as a title line above the formats, for example "Capability Map,
   * Version 0.1". It is the menu's accessible name. */
  title: string;
  formats: readonly DownloadFormat[];
  /** The button's words. */
  label?: string;
  /** Open and kept open, for the catalogue. A screen leaves it closed. */
  initiallyOpen?: boolean;
}

/**
 * The Download control of a phase header (the prototype's Download button and its menu): a
 * secondary button with no icon that opens a title line and one item per format. The button and the
 * menu behave as every other menu does: arrow keys, Escape to close, focus back on the button.
 */
export function DownloadMenu({
  title,
  formats,
  label = "Download",
  initiallyOpen,
}: DownloadMenuProps) {
  const items: MenuItem[] = formats.map((format, index) => ({
    id: `format-${index}`,
    label: format.label,
    disabled: format.disabled,
    disabledReason: format.disabledReason,
    onSelect: format.onSelect,
  }));
  return (
    <Menu
      triggerLabel={label}
      heading={title}
      items={items}
      align="end"
      initiallyOpen={initiallyOpen}
      renderTrigger={(trigger) => (
        <Button variant="secondary" {...trigger}>
          {label}
        </Button>
      )}
    />
  );
}
