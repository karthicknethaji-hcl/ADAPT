// Catalogue entries for the parts Design and Validate adds (M7; spec 06 DSV-01, DSV-03, DSV-11):
// RadioCardGroup (the two choices of "Which Target Solution?" and the list of suggested solutions) and
// FilterChips (the disposition chips above the fit-gap table). Synthetic content only: no BASF text and
// no recorded value. Each state is a small working demo; nothing is sent anywhere.
import { useState } from "react";
import { Chip, FilterChips, RadioCardGroup, type FilterChipOption } from "../../../ui";
import type { CatalogueEntry } from "../types";
import styles from "./DesignEntries.module.css";

const CHOICES = [
  {
    value: "have",
    title: "Yes, I Have One",
    description: "Describe the product so we can find the right documents.",
  },
  {
    value: "suggest",
    title: "No, Suggest Options",
    description: "See products that fit, based on your findings.",
  },
];

const SUGGESTIONS = [
  {
    value: "0.0",
    title: "Example Permit Suite",
    aside: "Example Vendor One, Cloud (COTS product)",
    description: "Built around the permit life cycle, with configurable permit types.",
    notes: [
      "Watch out for: It may need integration with other systems.",
      "Commonly considered for: Permit issue, Isolation",
    ],
    extra: (
      <>
        <Chip variant="purple">Basis: General Knowledge</Chip>
        <Chip variant="amber">Verify Externally</Chip>
      </>
    ),
  },
  {
    value: "0.1",
    title: "Example Work Platform",
    aside: "Example Vendor Two, Hybrid (Configurable platform)",
    description: "Low-code workflows with audit trails.",
    notes: ["Watch out for: The controls are built and tested by you."],
    extra: (
      <>
        <Chip variant="purple">Basis: General Knowledge</Chip>
        <Chip variant="amber">Verify Externally</Chip>
      </>
    ),
  },
];

function Cards({
  layout,
  initial,
  disabled = false,
}: {
  layout: "columns" | "list";
  initial: string | null;
  disabled?: boolean;
}) {
  const [value, setValue] = useState<string | null>(initial);
  return (
    <div className={styles.cards}>
      <RadioCardGroup
        label={layout === "columns" ? "Target solution" : "Suggested solutions"}
        layout={layout}
        options={layout === "columns" ? CHOICES : SUGGESTIONS}
        value={value}
        disabled={disabled}
        onChange={setValue}
      />
    </div>
  );
}

const OPTIONS: FilterChipOption[] = [
  { value: "Standard Fit", label: "Standard Fit", count: 4, variant: "green" },
  { value: "Configurable", label: "Configurable", count: 4, variant: "green" },
  { value: "Local Process Change", label: "Local Process Change", count: 2, variant: "amber" },
  { value: "Unsupported", label: "Unsupported", count: 2, variant: "red" },
  { value: "Not Evidenced", label: "Not Evidenced", count: 4, variant: "neutral" },
];

function Chips({
  initial,
  more = false,
  compact = false,
}: {
  initial: string[];
  more?: boolean;
  compact?: boolean;
}) {
  const [pressed, setPressed] = useState<string[]>(initial);
  const options = more
    ? [
        ...OPTIONS,
        { value: "Not Recorded", label: "Not Recorded", count: 3, variant: "neutral" as const },
      ]
    : OPTIONS;
  return (
    <FilterChips
      label="Filter by disposition"
      options={options}
      pressed={pressed}
      compact={compact}
      onToggle={(value) =>
        setPressed((current) =>
          current.includes(value) ? current.filter((word) => word !== value) : [...current, value],
        )
      }
    />
  );
}

export const DESIGN_ENTRIES: CatalogueEntry[] = [
  {
    id: "radiocardgroup",
    title: "RadioCardGroup",
    covers: ["RadioCardGroup"],
    description:
      "Choices drawn as cards, one chosen at a time: the two choices of Which Target Solution? and the list of suggested solutions. Each card is a label around a real radio input, so the whole card is one target and the arrow keys move between the cards. The chosen card has the tint, the purple edge and a heavier lower edge, and its radio is filled, so it is never colour alone. Synthetic.",
    states: [
      { name: "Two choices, none chosen", render: () => <Cards layout="columns" initial={null} /> },
      {
        name: "Two choices, the second chosen",
        render: () => <Cards layout="columns" initial="suggest" />,
      },
      {
        name: "A list with a name, a fit line, notes and chips, the first chosen",
        render: () => <Cards layout="list" initial="0.0" />,
      },
      {
        name: "A list, none chosen",
        render: () => <Cards layout="list" initial={null} />,
      },
      {
        name: "Disabled, as a confirmed version shows it",
        render: () => <Cards layout="columns" initial="have" disabled />,
      },
    ],
  },
  {
    id: "filterchips",
    title: "FilterChips",
    covers: ["FilterChips"],
    description:
      "Toggle chips that each filter a table by one value and say how many rows have it, announced as pressed or not pressed. One or several may be on; none on means every row. The edge is the colour of the Chip of that meaning, and Not Evidenced and Not Recorded keep the dashed edge. The counts come from the data, never typed. Synthetic.",
    states: [
      { name: "None on", render: () => <Chips initial={[]} /> },
      { name: "One on", render: () => <Chips initial={["Unsupported"]} /> },
      { name: "Two on", render: () => <Chips initial={["Standard Fit", "Not Evidenced"]} /> },
      {
        name: "With a Not Recorded chip, shown only when some rows have no value",
        render: () => <Chips initial={[]} more />,
      },
      {
        name: "Compact, for a filter row that stays on one line: closer padding, the count without brackets",
        render: () => <Chips initial={["Local Process Change"]} compact />,
      },
    ],
  },
];
