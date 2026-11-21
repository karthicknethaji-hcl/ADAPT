// Needs Your Attention (HOM-04): the initiatives waiting on the user, each with what is needed. The
// panel is hidden, not shown empty, when nothing is waiting. Which initiatives belong here is the
// backend's call (spec 03 section 5.2); this only lists them.
import { Button, Panel, Stack, Text } from "../../ui";
import type { AttentionItem } from "./homeModel";

interface AttentionPanelProps {
  items: AttentionItem[];
  onOpen: (id: string) => void;
}

export function AttentionPanel({ items, onOpen }: AttentionPanelProps) {
  if (items.length === 0) return null;
  return (
    <Panel title="Needs Your Attention" titleLevel={2}>
      <Stack as="ul" gap="2">
        {items.map((item) => (
          <li key={item.id}>
            <Stack gap="1">
              <Button
                variant="tertiary"
                aria-label={`Open ${item.name}: ${item.action}`}
                onClick={() => onOpen(item.id)}
              >
                {item.name}
              </Button>
              <Text tone="muted">{item.action}</Text>
            </Stack>
          </li>
        ))}
      </Stack>
    </Panel>
  );
}
