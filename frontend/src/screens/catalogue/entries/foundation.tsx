// Catalogue entries for the building blocks. Every record typed Record<Variant, ...> below must
// list every variant, so adding a variant to a component without a catalogue entry fails to
// compile (FND-21, story S-F8 scenario 2). All content is synthetic.
import {
  Badge,
  Button,
  Chip,
  Cluster,
  Grid,
  Heading,
  ICON_NAMES,
  Icon,
  Stack,
  Text,
  Value,
  type BadgeKind,
  type ButtonVariant,
  type ChipVariant,
} from "../../../ui";
import type { CatalogueEntry } from "../types";
import { OnNavy } from "./OnNavy";

const BUTTON_VARIANTS: Record<ButtonVariant, string> = {
  primary: "Primary",
  secondary: "Secondary",
  tertiary: "Tertiary",
  danger: "Danger",
  pill: "Pill",
  inverse: "Inverse (on a navy bar)",
};

const CHIP_VARIANTS: Record<ChipVariant, string> = {
  green: "Verified",
  amber: "Needs review",
  red: "Rejected",
  blue: "Information",
  purple: "AI or reference",
  neutral: "Not started",
  plain: "Industry",
};

const BADGE_KINDS: Record<BadgeKind, true> = {
  reference: true,
  live: true,
  illustrative: true,
  synthetic: true,
};

const noop = () => undefined;

export const FOUNDATION_ENTRIES: CatalogueEntry[] = [
  {
    id: "icon",
    title: "Icon",
    covers: ["Icon"],
    description:
      "One component over one set. Beside text an icon is decorative; alone it needs a label.",
    states: [
      {
        name: "Every icon",
        render: () => (
          <Cluster gap="4">
            {ICON_NAMES.map((name) => (
              <Stack key={name} gap="1">
                <Icon name={name} />
                <Text small tone="muted">
                  {name}
                </Text>
              </Stack>
            ))}
          </Cluster>
        ),
      },
      { name: "Large", render: () => <Icon name="info" size="lg" /> },
      { name: "Alone, with a label", render: () => <Icon name="help" label="Help" /> },
    ],
  },
  {
    id: "button",
    title: "Button",
    covers: ["Button"],
    description:
      "One button with six variants, all bold as the prototype's buttons are; the secondary one has deep purple text. 44 px high at least. A toggle announces pressed. An icon-only button keeps its words as the accessible name and a tooltip.",
    states: [
      ...(Object.keys(BUTTON_VARIANTS) as ButtonVariant[]).map((variant) => ({
        name: `${BUTTON_VARIANTS[variant]}`,
        render: () => {
          const row = (
            <Cluster>
              <Button variant={variant}>{BUTTON_VARIANTS[variant]}</Button>
              <Button variant={variant} icon="plus">
                With an icon
              </Button>
              <Button variant={variant} icon="help" iconOnly>
                Icon only
              </Button>
              <Button variant={variant} disabled>
                Disabled
              </Button>
            </Cluster>
          );
          return variant === "inverse" ? <OnNavy>{row}</OnNavy> : row;
        },
      })),
      {
        name: "Pill, pressed and not pressed",
        render: () => (
          <Cluster>
            <Button variant="pill" pressed>
              Cards
            </Button>
            <Button variant="pill" pressed={false}>
              List
            </Button>
          </Cluster>
        ),
      },
    ],
  },
  {
    id: "chip",
    title: "Chip",
    covers: ["Chip"],
    description:
      "A short label. The text carries the meaning; the border and fill only add to it. Chip text uses the Text token, not the prototype's black.",
    states: [
      {
        name: "All variants",
        render: () => (
          <Cluster>
            {(Object.keys(CHIP_VARIANTS) as ChipVariant[]).map((variant) => (
              <Chip key={variant} variant={variant}>
                {CHIP_VARIANTS[variant]}
              </Chip>
            ))}
          </Cluster>
        ),
      },
    ],
  },
  {
    id: "badge",
    title: "Badge",
    covers: ["Badge"],
    description:
      "Reference run marks replayed content. Live marks content made now. Illustrative marks synthetic content. Never both Reference run and Live.",
    states: (Object.keys(BADGE_KINDS) as BadgeKind[]).map((kind) => ({
      name: kind,
      render: () => <Badge kind={kind} />,
    })),
  },
  {
    id: "value",
    title: "Value and Not recorded",
    covers: ["Value"],
    description:
      "A field with no recorded value says Not recorded. It is never 0, a dash or an example. A recorded zero is shown as 0.",
    states: [
      { name: "Recorded text", render: () => <Value value="Chemicals" /> },
      { name: "Recorded zero", render: () => <Value value={0} /> },
      { name: "Not recorded: no value", render: () => <Value value={null} /> },
      { name: "Not recorded: empty text", render: () => <Value value="" /> },
      {
        name: "Not recorded: in place of a large figure",
        render: () => <Value value={null} compact />,
      },
    ],
  },
  {
    id: "text",
    title: "Heading and Text",
    covers: ["Heading", "Text"],
    description:
      "Four heading levels with the type scale 26, 22, 18, 16, and body text in three tones.",
    states: [
      {
        name: "Headings",
        render: () => (
          <Stack gap="2">
            <Heading level={1}>Level one</Heading>
            <Heading level={2}>Level two</Heading>
            <Heading level={3}>Level three</Heading>
            <Heading level={4}>Level four</Heading>
          </Stack>
        ),
      },
      {
        name: "A large page title, and a small panel title",
        render: () => (
          <Stack gap="2">
            <Heading level={1} large>
              The title of Home, 26 px
            </Heading>
            <Heading level={2} small>
              A panel title as a bold label
            </Heading>
          </Stack>
        ),
      },
      {
        name: "A navy title for a whole region",
        render: () => (
          <Heading level={2} navy>
            Capability Map
          </Heading>
        ),
      },
      {
        name: "Text",
        render: () => (
          <Stack gap="1">
            <Text>Body text</Text>
            <Text tone="muted">Muted text</Text>
            <Text small>Small text, 12 px, the smallest size</Text>
          </Stack>
        ),
      },
    ],
  },
  {
    id: "layout",
    title: "Stack, Cluster and Grid",
    covers: ["Stack", "Cluster", "Grid"],
    description:
      "The layout helpers. Their gap is a step on the spacing scale; they are the only place an inline style is allowed.",
    states: [
      {
        name: "Stack",
        render: () => (
          <Stack gap="2">
            <Text>One</Text>
            <Text>Two</Text>
          </Stack>
        ),
      },
      {
        name: "Cluster",
        render: () => (
          <Cluster gap="3">
            <Button variant="secondary" onClick={noop}>
              One
            </Button>
            <Button variant="secondary" onClick={noop}>
              Two
            </Button>
          </Cluster>
        ),
      },
      {
        name: "Grid",
        render: () => (
          <Grid gap="3">
            <Text>Card one</Text>
            <Text>Card two</Text>
            <Text>Card three</Text>
          </Grid>
        ),
      },
      {
        name: "Grid, three equal columns",
        render: () => (
          <Grid three gap="3">
            <Text>One</Text>
            <Text>Two</Text>
            <Text>Three</Text>
          </Grid>
        ),
      },
    ],
  },
];
