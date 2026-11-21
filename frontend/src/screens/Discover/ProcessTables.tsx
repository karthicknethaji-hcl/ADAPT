// The Control Points and Handovers views of the Process Map (spec 05 DIS-10, DIS-11, DIS-14; the
// prototype's two tables): real tables whose rows choose a step. Control Points: Step, Control,
// Role, Stage, Source. Handovers: the purple H chip, From Role, To Role, Steps, Source, and a Variant
// column while all variants are shown (R10). With nothing to list they say so in plain words, never 0.
import type { DiscoverFindings } from "../../api/discover";
import { DataTable, StepBadge, type Column } from "../../ui";
import { controlRows, handoverRows, NONE_FOUND } from "./processMapModel";
import type { ControlRow, HandoverRow } from "./processMapModel";

interface TablesProps {
  findings: DiscoverFindings;
  /** undefined: all variants. */
  variant: string | null | undefined;
  selectedId: string | null;
  onSelect: (stepId: string) => void;
}

export function ControlPointsTable({ findings, variant, selectedId, onSelect }: TablesProps) {
  const rows = controlRows(findings, variant);
  const columns: Column<ControlRow>[] = [
    { key: "step", header: "Step", fit: true, render: (row) => row.id },
    {
      key: "control",
      header: "Control",
      render: (row) =>
        row.paths.length > 0 ? `${row.label} (control path: ${row.paths.join(", ")})` : row.label,
    },
    { key: "role", header: "Role", render: (row) => row.role },
    { key: "stage", header: "Stage", render: (row) => row.stage },
    { key: "source", header: "Source", fit: true, render: (row) => row.source },
  ];
  return (
    <DataTable
      bare
      caption="Control points"
      columns={columns}
      rows={rows}
      rowKey={(row) => row.id}
      empty={NONE_FOUND}
      selectedKey={selectedId}
      selectLabel={(row) => `Select ${row.id} ${row.label}`}
      onSelectRow={(row) => onSelect(row.id)}
    />
  );
}

export function HandoversTable({ findings, variant, selectedId, onSelect }: TablesProps) {
  const rows = handoverRows(findings, variant);
  const columns: Column<HandoverRow>[] = [
    {
      key: "id",
      header: "Handover",
      fit: true,
      render: (row) => <StepBadge badge={{ kind: "handover", label: row.id }} />,
    },
    ...(variant === undefined
      ? [{ key: "variant", header: "Variant", render: (row: HandoverRow) => row.variant }]
      : []),
    { key: "from", header: "From Role", render: (row) => row.fromRole },
    { key: "to", header: "To Role", render: (row) => row.toRole },
    {
      key: "steps",
      header: "Steps",
      render: (row) => (row.backward ? `${row.steps} (goes back to an earlier stage)` : row.steps),
    },
    { key: "source", header: "Source", fit: true, render: (row) => row.source },
  ];
  return (
    <DataTable
      bare
      caption="Handovers"
      columns={columns}
      rows={rows}
      rowKey={(row) => row.key}
      empty={NONE_FOUND}
      selectedKey={rows.find((row) => row.stepId === selectedId)?.key ?? null}
      selectLabel={(row) => `Select ${row.id}, from ${row.stepId}`}
      onSelectRow={(row) => onSelect(row.stepId)}
    />
  );
}
