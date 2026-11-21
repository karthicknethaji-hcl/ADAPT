// The counts of Home and where the initiatives stand (HOM-03), as the prototype lays them out: three
// tiles in a row, and under them the Where They Are bar. A count that is not recorded reads Not
// recorded, never 0; a total made from fewer initiatives than there are says so (gap 15).
import type { HomeEntry } from "../../api/client";
import { Grid, PhaseBar, StatTile, Text } from "../../ui";
import { computedNote, tileLabel, totals, whereTheyAre } from "./homeModel";

export function HomeSummary({ entries }: { entries: HomeEntry[] }) {
  const sums = totals(entries);
  const where = whereTheyAre(entries);
  return (
    <>
      <Grid three gap="3">
        <StatTile label="Initiatives" value={sums.initiatives} />
        <StatTile
          label={tileLabel("Deliverables Generated", sums.deliverables)}
          value={sums.deliverables.value}
        />
        <StatTile
          label={tileLabel("Open Items", sums.openItems)}
          value={sums.openItems.value}
          note={computedNote(sums.computedOpenItems)}
        />
      </Grid>
      <PhaseBar
        title="Where They Are"
        summary={`${where.inProgress} in progress`}
        segments={where.perPhase.map((phase) => ({ label: phase.name, count: phase.count }))}
        note={
          where.unplaced > 0 ? (
            <Text small>{where.unplaced} with no current phase recorded</Text>
          ) : null
        }
      />
    </>
  );
}
