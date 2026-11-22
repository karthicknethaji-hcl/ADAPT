import { useId, useRef, useState, type ChangeEvent, type DragEvent, type ReactNode } from "react";
import { Button } from "../Button/Button";
import { cx } from "../cx";
import { Text } from "../Text/Text";
import styles from "./FileDrop.module.css";

interface FileDropProps {
  /** The bold line, which also names the zone for a screen reader. */
  title: string;
  /** One paragraph, or several that are drawn one under another (the prototype's evidence screen).
   * An empty string draws no description, as the prototype's target-document zone has none. */
  description: string | readonly string[];
  /** The kinds of file the picker offers, for example ".xlsx". A dropped file is not filtered. */
  accept: string;
  /**
   * Called with the files chosen or dropped. The picker offers one file when `multiple` is false,
   * but a drop can carry several: the screen decides what to say about them.
   */
  onFiles: (files: File[]) => void;
  multiple?: boolean;
  disabled?: boolean;
  /**
   * roomy: the title at 16 px and the description at a reading width, as the prototype draws the
   * evidence screen's zone. The default is the compact zone of the import form.
   */
  size?: "default" | "roomy";
  /** A file is being checked: the Browse button gives way to a message and input is ignored. */
  busy?: boolean;
  browseLabel?: string;
  dropHint?: string;
  /** Extra content under the row, for example a link to a template. */
  children?: ReactNode;
  /**
   * Starts in the state of a file held over the zone. For the catalogue, which cannot hold a file
   * over the page.
   */
  initiallyOver?: boolean;
}

const BUSY_TEXT = "Checking the file…";

const carriesFiles = (event: DragEvent) => Array.from(event.dataTransfer.types).includes("Files");

/**
 * A dashed zone that takes files by the Browse button or by dropping them. The Browse button is
 * the one control: the zone itself is a labelled group, so everything is done by keyboard.
 */
export function FileDrop({
  title,
  description,
  accept,
  onFiles,
  multiple = false,
  disabled = false,
  size = "default",
  busy = false,
  browseLabel = "Browse Files",
  dropHint = "or drop a file here",
  children,
  initiallyOver = false,
}: FileDropProps) {
  const titleId = useId();
  const descriptionId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(initiallyOver);
  const idle = !disabled && !busy;

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? []);
    // Emptied, so choosing the same file again still counts as a choice.
    event.target.value = "";
    if (idle && files.length > 0) onFiles(files);
  }

  // A file let go of anywhere but a drop target is opened by the browser, in place of the page.
  // So the zone always takes the drag, and only acts on it when it is idle.
  function handleDragOver(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    if (idle && carriesFiles(event)) setOver(true);
  }

  function handleDragLeave(event: DragEvent<HTMLDivElement>) {
    // Moving onto something inside the zone is not leaving it.
    if (event.relatedTarget instanceof Node && event.currentTarget.contains(event.relatedTarget)) {
      return;
    }
    setOver(false);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setOver(false);
    const files = Array.from(event.dataTransfer.files);
    if (idle && files.length > 0) onFiles(files);
  }

  return (
    <div
      role="group"
      aria-labelledby={titleId}
      aria-describedby={description === "" ? undefined : descriptionId}
      aria-busy={busy || undefined}
      className={cx(
        styles.zone,
        over && idle && styles.over,
        disabled && styles.disabled,
        size === "roomy" && styles.roomy,
      )}
      onDragEnter={handleDragOver}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
    >
      <div className={styles.words}>
        <strong id={titleId}>{title}</strong>
        {description === "" ? null : typeof description === "string" ? (
          <Text id={descriptionId}>{description}</Text>
        ) : (
          <div id={descriptionId} className={styles.paragraphs}>
            {description.map((paragraph) => (
              <Text key={paragraph}>{paragraph}</Text>
            ))}
          </div>
        )}
      </div>
      <div className={styles.row}>
        {/* Always here, so a screen reader hears the words arrive; it takes no room while empty. */}
        <span role="status" className={styles.status}>
          {busy ? BUSY_TEXT : null}
        </span>
        {busy ? null : (
          <>
            <Button disabled={disabled} onClick={() => inputRef.current?.click()}>
              {browseLabel}
            </Button>
            <Text as="span">{dropHint}</Text>
          </>
        )}
      </div>
      {children}
      <input
        ref={inputRef}
        type="file"
        hidden
        tabIndex={-1}
        accept={accept}
        multiple={multiple}
        disabled={!idle}
        onChange={handleChange}
      />
    </div>
  );
}
