// The counts of Home and where the initiatives stand (HOM-03). A count that is not recorded reads
// Not recorded, never 0; a total made from fewer initiatives than there are says so (gap 15). "Where
// They Are" shows five counts as text until the Designer approves a bar for it (gap 11).
import type { HomeEntry } from "../../api/client";
import { Cluster, Grid, Panel, StatTile, Stack, Text } from "../../ui";
import { tileLabel, totals, whereTheyAre } from "./homeModel";

export function HomeSummary({ entries }: { entries: HomeEntry[] }) {
  const sums = totals(entries);
  const where = whereTheyAre(entries);
  return (
    <Stack gap="4">
      <Grid>
        <StatTile label="Initiatives" value={sums.initiatives} />
        <StatTile
          label={tileLabel("Deliverables Generated", sums.deliverables)}
          value={sums.deliverables.value}
        />
        <StatTile label={tileLabel("Open Items", sums.openItems)} value={sums.openItems.value} />
      </Grid>
      <Panel title="Where They Are" titleLevel={2}>
        <Text tone="muted">{where.inProgress} in progress</Text>
        <Cluster as="ul" gap="4" aria-label="Initiatives in each phase">
          {where.perPhase.map((phase) => (
            <li key={phase.name}>
              <Text as="span">
                {phase.count} {phase.name}
              </Text>
            </li>
          ))}
        </Cluster>
        {where.unplaced > 0 ? (
          <Text tone="muted" small>
            {where.unplaced} with no current phase recorded
          </Text>
        ) : null}
      </Panel>
    </Stack>
  );
}
