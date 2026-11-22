// The columns of the Deliverables table (spec 07 DLV-02): Name with its description, Kind, Output type,
// Status, Contents and the Open and Download actions. A blank is "Not recorded" (FND-06). A disabled
// Download says why in words in the Contents cell, and the button points at that line (DLV-05).
import type { ChipVariant } from "../../ui";
import type { DeliverableRow } from "../../api/deliverables";
import { Button, Chip, DownloadMenu, type Column, Cluster, Stack, Text } from "../../ui";

const NOT_RECORDED = "Not recorded";

function outputVariant(outputType: string): ChipVariant {
  if (outputType === NOT_RECORDED) return "neutral";
  return outputType === "Deterministic" ? "plain" : "purple";
}

interface ColumnActions {
  onOpen: (row: DeliverableRow) => void;
  onDownload: (row: DeliverableRow, format: string) => void;
}

export function deliverableColumns({
  onOpen,
  onDownload,
}: ColumnActions): Column<DeliverableRow>[] {
  return [
    {
      key: "name",
      header: "Name",
      rowHeader: true,
      render: (row) => (
        <Stack gap="1">
          <strong>{row.name}</strong>
          <Text small>{row.description}</Text>
        </Stack>
      ),
    },
    {
      key: "kind",
      header: "Kind",
      fit: true,
      render: (row) => <Chip variant="plain">{row.kind}</Chip>,
    },
    {
      key: "output",
      header: "Output type",
      render: (row) => <Chip variant={outputVariant(row.output_type)}>{row.output_type}</Chip>,
    },
    {
      key: "status",
      header: "Status",
      render: (row) => (
        <Stack gap="1">
          <Cluster gap="1">
            <Chip variant={row.status_variant}>{row.status}</Chip>
            {row.stale === "stale" ? <Chip variant="amber">Stale</Chip> : null}
          </Cluster>
          {row.exists && row.stale === "not_evaluated" ? (
            <Text small>Staleness not evaluated</Text>
          ) : null}
        </Stack>
      ),
    },
    {
      key: "contents",
      header: "Contents",
      render: (row) => (
        <Stack gap="1">
          <Text small>{row.contents ?? NOT_RECORDED}</Text>
          {row.reason ? (
            <Text small id={`reason-${row.key}`}>
              {row.reason}
            </Text>
          ) : null}
        </Stack>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      align: "end",
      fit: true,
      render: (row) => (
        <Cluster gap="2" justify="end" wrap={false}>
          <Button
            variant="secondary"
            disabled={!row.open_enabled}
            onClick={() => onOpen(row)}
            aria-label={`Open ${row.name}`}
          >
            Open
          </Button>
          {row.ready && row.formats.length > 0 ? (
            <DownloadMenu
              title={row.name}
              formats={row.formats.map((format) => ({
                label: format.label,
                onSelect: () => onDownload(row, format.id),
              }))}
            />
          ) : (
            <Button
              variant="secondary"
              disabled
              aria-label={`Download ${row.name}`}
              aria-describedby={row.reason ? `reason-${row.key}` : undefined}
            >
              Download
            </Button>
          )}
        </Cluster>
      ),
    },
  ];
}
