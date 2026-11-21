// The findings screen, Validate Findings (spec 05 DIS-10, DIS-37, DIS-38; the prototype's tab strip): the
// five tabs under the phase header, the strip fixed while the panel scrolls, and the foot with the
// approval of the Process Map baseline. The four tabs after the Process Map are M6 and open the
// pending notice. The reference initiative opens here with its Reference run badge and its handling
// note. The Process Map's card fills the height of the area and scrolls inside itself (the prototype).
import { useId, useState, type ReactNode } from "react";
import type { DiscoverState } from "../../api/discover";
import { Banner, Button, Dock, ScreenFrame, Stack, TabList, TabPanel } from "../../ui";
import { DISCOVER_TAB_PAGES } from "../Initiative/pages";
import { PendingNotice } from "../Initiative/PendingNotice";
import { FINDINGS_TABS } from "./discoverModel";
import { GateNotes } from "./GateNotes";
import { ProcessMapTab } from "./ProcessMapTab";
import { APPROVE_LABEL, processFoot } from "./processMapModel";

interface FindingsScreenProps {
  state: DiscoverState;
  /** The phase header, which this screen fixes above its tab strip. */
  header: ReactNode;
  /** A change was kept: read the state again. */
  onChanged: () => Promise<void>;
  onApprove: () => Promise<void>;
  onOpenNextVersion: () => Promise<void>;
  /** Why the last approval did not go through, in the backend's words. */
  problem?: { title: string; text: string } | null;
  approving?: boolean;
}

export function FindingsScreen({
  state,
  header,
  onChanged,
  onApprove,
  onOpenNextVersion,
  problem = null,
  approving = false,
}: FindingsScreenProps) {
  const base = useId();
  const [tab, setTab] = useState<string>(FINDINGS_TABS[0].id);
  const foot = processFoot(state);
  const notice = state.live_ai?.notice ?? null;
  return (
    <ScreenFrame
      fill
      dock={
        <Dock
          hint={
            <Stack gap="1">
              <span>{foot.hint}</span>
              {notice ? <span>{notice}</span> : null}
            </Stack>
          }
          action={
            foot.approveShown ? (
              <Button disabled={!foot.approveEnabled || approving} onClick={() => void onApprove()}>
                {APPROVE_LABEL}
              </Button>
            ) : undefined
          }
        />
      }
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
        {problem ? (
          <Banner variant="error" title={problem.title}>
            {problem.text}
          </Banner>
        ) : null}
        {FINDINGS_TABS.map((entry) => {
          const page = DISCOVER_TAB_PAGES[entry.id];
          return (
            <TabPanel key={entry.id} idBase={base} id={entry.id} selected={entry.id === tab} fill>
              {entry.id === "process" ? (
                <ProcessMapTab
                  state={state}
                  onChanged={onChanged}
                  onOpenNextVersion={onOpenNextVersion}
                />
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
