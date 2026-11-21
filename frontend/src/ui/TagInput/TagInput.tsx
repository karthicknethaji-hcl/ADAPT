import { useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import { cx } from "../cx";
import type { FieldControlProps } from "../Field/Field";
import { Icon } from "../Icon/Icon";
import styles from "./TagInput.module.css";

interface TagInputProps extends FieldControlProps {
  /** The tags, in the order they were added. Compared without regard to capitals. */
  value: readonly string[];
  onChange: (next: string[]) => void;
  /**
   * Returns a message to refuse a tag, or null to accept it. It is given the trimmed text. A
   * refused tag stays in the box; the message goes to onRefuse so the screen can show it in the
   * Field's error. The screen clears that error itself, for example when onChange runs.
   */
  validate?: (draft: string) => string | null;
  onRefuse?: (message: string) => void;
  /** The accessible name of a tag's remove button. */
  removeLabel?: (tag: string) => string;
  maxTags?: number;
  maxLength?: number;
  disabled?: boolean;
}

type Verdict =
  | { kind: "added"; tag: string }
  | { kind: "duplicate"; tag: string }
  | { kind: "empty" }
  | { kind: "refused"; message: string };

const defaultRemoveLabel = (tag: string) => `Remove ${tag}`;

/**
 * Tags and a text box in one bordered box. Enter or a comma adds what was typed; leaving the box
 * adds it too. A tag that is empty or already there is not added, and one the screen refuses stays
 * in the box with its reason. Put it inside a Field so it has a visible label.
 */
export function TagInput({
  id,
  value,
  onChange,
  validate,
  onRefuse,
  removeLabel = defaultRemoveLabel,
  maxTags = 30,
  maxLength = 120,
  disabled = false,
  "aria-describedby": describedBy,
  "aria-invalid": invalid,
  required,
}: TagInputProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [draft, setDraft] = useState("");
  // A counter, so the same sentence said twice in a row is still read out the second time.
  const [announcement, setAnnouncement] = useState({ text: "", count: 0 });

  function announce(text: string) {
    setAnnouncement((previous) => ({ text, count: previous.count + 1 }));
  }

  function judge(raw: string, tags: readonly string[]): Verdict {
    const tag = raw.trim();
    if (tag === "") return { kind: "empty" };
    const key = tag.toLowerCase();
    if (tags.some((existing) => existing.toLowerCase() === key)) return { kind: "duplicate", tag };
    if (tags.length >= maxTags) {
      return { kind: "refused", message: `No more than ${maxTags} can be added.` };
    }
    const message = validate?.(tag) ?? null;
    return message === null ? { kind: "added", tag } : { kind: "refused", message };
  }

  /**
   * Take the parts in order. The first part that is refused stops the run: it and everything after
   * it stay in the box, so nothing typed is lost. `rest` is the text after the last comma, which
   * is still being typed; Enter and blur have none.
   */
  function commit(parts: readonly string[], rest: string | null) {
    let tags: readonly string[] = value;
    const said: string[] = [];
    let refusal: { at: number; message: string } | null = null;
    for (const [index, part] of parts.entries()) {
      const verdict = judge(part, tags);
      if (verdict.kind === "refused") {
        refusal = { at: index, message: verdict.message };
        break;
      }
      if (verdict.kind === "added") {
        tags = [...tags, verdict.tag];
        said.push(`Added ${verdict.tag}`);
      } else if (verdict.kind === "duplicate") {
        said.push(`Already added: ${verdict.tag}`);
      }
    }
    if (tags !== value) onChange([...tags]);
    if (said.length > 0) announce(said.join(". "));
    if (refusal === null) {
      setDraft(rest ?? "");
      return;
    }
    const tail = rest === null || rest === "" ? [] : [rest];
    setDraft([...parts.slice(refusal.at), ...tail].join(","));
    if (onRefuse) onRefuse(refusal.message);
    else announce(refusal.message);
  }

  function handleChange(text: string) {
    if (!text.includes(",")) {
      setDraft(text);
      return;
    }
    // A comma ends a tag, typed or pasted. What follows the last one stays in the box.
    const parts = text.split(",");
    const rest = parts.pop() ?? "";
    commit(parts, rest);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key !== "Enter" || event.nativeEvent.isComposing) return;
    // Enter adds a tag; it never submits a form around the box.
    event.preventDefault();
    commit([draft], null);
  }

  function handleBlur() {
    if (draft !== "") commit([draft], null);
  }

  function remove(index: number) {
    const tag = value[index];
    if (tag === undefined) return;
    onChange(value.filter((_, position) => position !== index));
    announce(`Removed ${tag}`);
    inputRef.current?.focus();
  }

  // The whole box is the target, not only the strip of text box between the tags.
  function focusTextBox(event: MouseEvent<HTMLDivElement>) {
    if (event.target instanceof Element && event.target.closest("button")) return;
    inputRef.current?.focus();
  }

  return (
    <>
      <div
        className={cx(styles.box, invalid && styles.invalid, disabled && styles.disabled)}
        onClick={focusTextBox}
      >
        {value.length > 0 ? (
          <ul className={styles.tags}>
            {value.map((tag, index) => (
              <li key={`${index}:${tag}`} className={styles.tag}>
                <span className={styles.label}>{tag}</span>
                <button
                  type="button"
                  className={styles.remove}
                  aria-label={removeLabel(tag)}
                  disabled={disabled}
                  onClick={() => remove(index)}
                >
                  <Icon name="close" size="sm" />
                </button>
              </li>
            ))}
          </ul>
        ) : null}
        <input
          ref={inputRef}
          id={id}
          type="text"
          className={styles.text}
          value={draft}
          maxLength={maxLength}
          disabled={disabled}
          autoComplete="off"
          aria-describedby={describedBy}
          aria-invalid={invalid}
          aria-required={required || undefined}
          onChange={(event) => handleChange(event.target.value)}
          onKeyDown={handleKeyDown}
          onBlur={handleBlur}
        />
      </div>
      <span role="status" className="visually-hidden">
        {announcement.text !== "" ? (
          <span key={announcement.count}>{announcement.text}</span>
        ) : null}
      </span>
    </>
  );
}
