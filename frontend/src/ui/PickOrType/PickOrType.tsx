import { useId, type InputHTMLAttributes, type Ref } from "react";
import { TextInput } from "../TextInput/TextInput";

type PickOrTypeProps = Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "className" | "style" | "type" | "list" | "width"
> & {
  /** The suggestions the browser offers. Any other text may still be typed. An option may carry a
   * label that the browser shows beside the value (a step's id and its description). */
  options: readonly (string | { value: string; label: string })[];
  /** Lets a screen move focus to the box. */
  ref?: Ref<HTMLInputElement>;
};

/**
 * A text box that offers a list to pick from and accepts anything else. Put it inside a Field so it
 * has a visible label; the hint "Pick from the list or type your own." belongs to the Field.
 */
export function PickOrType({ options, ...rest }: PickOrTypeProps) {
  const listId = useId();
  return (
    <>
      <TextInput {...rest} list={listId} />
      <datalist id={listId}>
        {options.map((option) =>
          typeof option === "string" ? (
            <option key={option} value={option} />
          ) : (
            <option key={option.value} value={option.value} label={option.label} />
          ),
        )}
      </datalist>
    </>
  );
}
