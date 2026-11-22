import { useRef, type ChangeEvent } from "react";
import { Button, type ButtonVariant } from "../Button/Button";
import type { IconName } from "../Icon/Icon";

interface FileButtonProps {
  /** The words of the button, which also name it for a screen reader. */
  children: string;
  /** The kinds of file the picker offers, for example ".pdf". */
  accept: string;
  /** Called with the files chosen. */
  onFiles: (files: File[]) => void;
  multiple?: boolean;
  disabled?: boolean;
  variant?: ButtonVariant;
  icon?: IconName;
}

/**
 * A button that opens the file picker, for the place where a zone to drop files on would take too
 * much room (the heading of a list that more files can be added to). The picker is the one control;
 * the choice is reported and the input is emptied, so choosing the same file again still counts.
 */
export function FileButton({
  children,
  accept,
  onFiles,
  multiple = false,
  disabled = false,
  variant = "secondary",
  icon,
}: FileButtonProps) {
  const inputRef = useRef<HTMLInputElement>(null);

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (!disabled && files.length > 0) onFiles(files);
  }

  return (
    <>
      <Button
        variant={variant}
        icon={icon}
        disabled={disabled}
        onClick={() => inputRef.current?.click()}
      >
        {children}
      </Button>
      <input
        ref={inputRef}
        type="file"
        hidden
        tabIndex={-1}
        accept={accept}
        multiple={multiple}
        disabled={disabled}
        onChange={handleChange}
      />
    </>
  );
}
