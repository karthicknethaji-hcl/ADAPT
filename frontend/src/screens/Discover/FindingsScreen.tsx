// The findings screen, Validate Findings (spec 05 DIS-10, DIS-38; the prototype's tab strip): the five
// tabs under the phase header, the strip fixed while the panel scrolls. The Process Map is another
// slice's component (ProcessMapTab); the four tabs after it are M6 and open the pending notice. The
// reference initiative opens here with its Reference run badge and its handling note.
import { useId, useState, type ReactNode } from "react";
import type { DiscoverState } from "../../api/discover";
import { ScreenFrame, Stack, TabList, TabPanel } from "../../ui";
import { DISCOVER_TAB_PAGES } from "../Initiative/pages";
import { PendingNotice } from "../Initiative/PendingNotice";
import { FINDINGS_TABS } from "./discoverModel";
import { GateNotes } from "./GateNotes";
import { ProcessMapTab } from "./ProcessMapTab";

interface FindingsScreenProps {
  state: DiscoverState;
  /** The phase header, which this screen fixes above its tab strip. */
  header: ReactNode;
}

export function FindingsScreen({ state, header }: FindingsScreenProps) {
  const base = useId();
  const [tab, setTab] = useState<string>(FINDINGS_TABS[0].id);
  return (
    <ScreenFrame
      header={
        <>
          {header}
          <TabList
            look="underline"
            label="Discover findings"
            tabs={FINDINGS_TABS}
            value={tab}
            onChange={setTab}
            idBase={base}
          />
        </>
      }
    >
      <Stack gap="3">
        <GateNotes state={state} />
        {FINDINGS_TABS.map((entry) => {
          const page = DISCOVER_TAB_PAGES[entry.id];
          return (
            <TabPanel key={entry.id} idBase={base} id={entry.id} selected={entry.id === tab}>
              {entry.id === "process" ? (
                <ProcessMapTab state={state} />
              ) : page === undefined ? null : (
                <PendingNotice page={page} />
              )}
            </TabPanel>
          );
        })}
      </Stack>
    </ScreenFrame>
  );
}
