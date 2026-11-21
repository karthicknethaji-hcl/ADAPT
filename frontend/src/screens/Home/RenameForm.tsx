// Rename an initiative in place, with Save and Cancel (HOM-10). An empty name is refused with a
// message and the name is unchanged. The refusal can also come from the backend (a name that is too
// long, an initiative that cannot be renamed), and is shown in the backend's own words.
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Button, Card, Cluster, Field, Stack, TextInput } from "../../ui";

interface RenameFormProps {
  name: string;
  /** Save the name. Resolves with a message if it was refused, or null if it was saved. */
  onSave: (name: string) => Promise<string | null>;
  onCancel: () => void;
}

export function RenameForm({ name, onSave, onCancel }: RenameFormProps) {
  const [value, setValue] = useState(name);
  const [error, setError] = useState<string | undefined>(undefined);
  const [saving, setSaving] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  // Put the cursor in the box and select the name, so typing replaces it.
  useEffect(() => {
    input.current?.focus();
    input.current?.select();
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (value.trim() === "") {
      setError("Enter a name for the initiative. The name was not changed.");
      input.current?.focus();
      return;
    }
    setSaving(true);
    const refusal = await onSave(value);
    setSaving(false);
    if (refusal !== null) {
      setError(refusal);
      input.current?.focus();
    }
  }

  function cancelOnEscape(event: KeyboardEvent) {
    if (event.key === "Escape") {
      event.preventDefault();
      onCancel();
    }
  }

  return (
    <Card tone="editing" size="roomy">
      <form onSubmit={(event) => void submit(event)} onKeyDown={cancelOnEscape} noValidate>
        <Stack gap="3" grow>
          <Field label="Rename Initiative" error={error}>
            {(control) => (
              <TextInput
                {...control}
                ref={input}
                value={value}
                onChange={(event) => {
                  setValue(event.target.value);
                  setError(undefined);
                }}
              />
            )}
          </Field>
          <Cluster bottom>
            <Button type="submit" disabled={saving}>
              Save
            </Button>
            <Button variant="secondary" onClick={onCancel}>
              Cancel
            </Button>
          </Cluster>
        </Stack>
      </form>
    </Card>
  );
}
