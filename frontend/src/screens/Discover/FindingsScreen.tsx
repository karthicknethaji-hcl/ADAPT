// The findings screen, Validate Findings (spec 05 DIS-10, DIS-37, DIS-38; the prototype's tab strip): the
// five tabs under the phase header, the strip fixed while the panel scrolls, and the foot with the
// approval of the Process Map baseline. The four tabs after the Process Map are M6 and open the
// pending notice. The reference initiative opens here with its Reference run badge and its handling
// note. The Process Map's card fills the height of the area and scrolls inside itself (the prototype).
import { useCallback, useId, useState, type ReactNode } from "react";
import type { DiscoverState } from "../../api/discover";
import {
  Banner,
  Button,
  Chip,
  Cluster,
  ConfirmDialog,
  Dock,
  ScreenFrame,
  Stack,
  TabList,
  TabPanel,
} from "../../ui";
import { useInitialTab } from "../../shell/useInitialTab";
import { nextVersion } from "../Frame/frameModel";
import { FINDINGS_TABS } from "./discoverModel";
import { CoverageTab } from "./findings/CoverageTab";
import { FindingsRefineDock, type RefineScopeChoice } from "./findings/FindingsRefineDock";
import { GapsTab } from "./findings/GapsTab";
import { RolesTab } from "./findings/RolesTab";
import { GateNotes } from "./GateNotes";
import { ProcessMapTab } from "./ProcessMapTab";
import { ProcessRefineDock } from "./ProcessRefineDock";
import { APPROVE_CONFIRM_LABEL, APPROVE_LABEL, approveWords, processFoot } from "./processMapModel";

interface FindingsScreenProps {
  state: DiscoverState;
  /** The phase header, which this screen fixes above its tab strip. */
  header: ReactNode | ((tab: string) => ReactNode);
  /** A change was kept: read the state again. */
  onChanged: () => Promise<void>;
  onApprove: () => Promise<void>;
  onOpenNextVersion: () => Promise<void>;
  /** Run the stages that did not finish again. The foot offers it while the backend says it can. */
  onRetry?: () => void;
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
  onRetry,
  problem = null,
  approving = false,
}: FindingsScreenProps) {
  const base = useId();
  const [tab, setTab] = useState<string>(useInitialTab(FINDINGS_TABS));
  // The chosen step lives here: Refine's scope follows it, and it is still chosen when the person
  // comes back to the Process Map from another tab. Choosing a step narrows the scope again.
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [widened, setWidened] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [asking, setAsking] = useState(false);
  const [opening, setOpening] = useState(false);
  const [focusItemId, setFocusItemId] = useState<string | null>(null);
  const [openProblem, setOpenProblem] = useState<{ title: string; text: string } | null>(null);
  const [refineProblem, setRefineProblem] = useState<{ title: string; text: string } | null>(null);
  // Refine on the Roles tab follows what is selected there; both Refine docks make their tab read
  // its data again after a proposal is applied or undone.
  const [rolesScope, setRolesScope] = useState<RefineScopeChoice | null>(null);
  const [rolesWidened, setRolesWidened] = useState(false);
  const [rolesExtracted, setRolesExtracted] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const chooseRolesScope = useCallback((choice: RefineScopeChoice | null) => {
    setRolesScope(choice);
    setRolesWidened(false);
  }, []);
  const refineChanged = useCallback(async () => {
    setRefreshKey((count) => count + 1);
    await onChanged();
  }, [onChanged]);
  const choose = useCallback((stepId: string | null) => {
    setSelectedId(stepId);
    setWidened(false);
  }, []);
  // The findings tabs send a person to a step on the Process Map, or to an open item on Gaps and
  // Questions: the tab changes and the step or item is the chosen one there.
  const showStep = useCallback(
    (stepId: string) => {
      setTab("process");
      choose(stepId);
    },
    [choose],
  );
  const openItem = useCallback((itemId: string) => {
    setFocusItemId(itemId);
    setTab("gaps");
  }, []);
  const findings = state.findings;
  const scopeStepId =
    !widened && selectedId !== null && findings?.steps.some((step) => step.id === selectedId)
      ? selectedId
      : null;
  const foot = processFoot(state);
  const approveText = approveWords(state.approval);
  const notice = state.live_ai?.notice ?? null;
  const nextLabel = nextVersion(state.approval.version);
  const hasHint = foot.hint !== "" || notice !== null;

  // Opening the next version is the foot's one action once the baseline is frozen. The map itself
  // carries no note about it, so the card has the whole height (Nethaji, 22 Nov 2026).
  const openNext = async () => {
    setAsking(false);
    setOpening(true);
    setOpenProblem(null);
    try {
      await onOpenNextVersion();
    } catch (failure: unknown) {
      setOpenProblem({
        title: `Version ${nextLabel} was not opened`,
        text: failure instanceof Error ? failure.message : "The next version could not be opened.",
      });
    } finally {
      setOpening(false);
    }
  };
  return (
    <ScreenFrame
      fill
      dock={
        <Dock
          chat={
            tab === "process" && findings !== null ? (
              <ProcessRefineDock
                key={state.initiative_id}
                initiativeId={state.initiative_id}
                scopeStepId={scopeStepId}
                onWiden={() => setWidened(true)}
                onMapChanged={onChanged}
                onProblem={setRefineProblem}
              />
            ) : (tab === "roles" && rolesExtracted) || tab === "gaps" ? (
              <FindingsRefineDock
                key={`${state.initiative_id}-${tab}`}
                initiativeId={state.initiative_id}
                kind={tab === "roles" ? "roles" : "questions"}
                scope={tab === "roles" && !rolesWidened ? rolesScope : null}
                onWiden={() => setRolesWidened(true)}
                onChanged={refineChanged}
                onProblem={setRefineProblem}
              />
            ) : undefined
          }
          hint={
            hasHint ? (
              <Stack gap="1">
                {foot.hint !== "" ? <span>{foot.hint}</span> : null}
                {notice ? <span>{notice}</span> : null}
              </Stack>
            ) : undefined
          }
          action={
            foot.approveShown ? (
              <Cluster gap="3">
                {state.can_retry && onRetry !== undefined ? (
                  <Button variant="secondary" disabled={approving} onClick={onRetry}>
                    Retry
                  </Button>
                ) : null}
                <Button
                  disabled={!foot.approveEnabled || approving}
                  onClick={() => setConfirming(true)}
                >
                  {APPROVE_LABEL}
                </Button>
              </Cluster>
            ) : (
              <Button disabled={opening} onClick={() => setAsking(true)}>
                Open Version {nextLabel}
              </Button>
            )
          }
        />
      }
      header={
        <>
          {typeof header === "function" ? header(tab) : header}
          <TabList
            look="underline"
            label="Discover findings"
            // UIR-04: the state of the findings (all four tabs are versioned and approved together)
            // sits at the right of the strip, on the line the tabs already take.
            trailingLabel="State of the findings"
            trailing={
              state.phase.chip ? (
                <Chip variant={state.phase.approved ? "green" : "purple"}>{state.phase.chip}</Chip>
              ) : null
            }
            tabs={FINDINGS_TABS}
            value={tab}
            onChange={(next) => {
              setTab(next);
              if (next !== "gaps") setFocusItemId(null);
            }}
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
        {openProblem ? (
          <Banner variant="error" title={openProblem.title} onDismiss={() => setOpenProblem(null)}>
            {openProblem.text}
          </Banner>
        ) : null}
        {refineProblem ? (
          <Banner
            variant="error"
            title={refineProblem.title}
            onDismiss={() => setRefineProblem(null)}
          >
            {refineProblem.text}
          </Banner>
        ) : null}
        {FINDINGS_TABS.map((entry) => (
          <TabPanel
            key={entry.id}
            idBase={base}
            id={entry.id}
            selected={entry.id === tab}
            keepMounted={entry.id === "process"}
            fill
          >
            {entry.id === "process" ? (
              <ProcessMapTab
                state={state}
                onChanged={onChanged}
                selectedId={selectedId}
                setSelectedId={choose}
                active={entry.id === tab}
              />
            ) : entry.id === "roles" ? (
              <RolesTab
                state={state}
                active={entry.id === tab}
                onShowStep={showStep}
                onOpenItem={openItem}
                onScopeChange={chooseRolesScope}
                onExtractedChange={setRolesExtracted}
                refreshKey={refreshKey}
              />
            ) : entry.id === "coverage" ? (
              <CoverageTab state={state} active={entry.id === tab} onShowStep={showStep} />
            ) : (
              <GapsTab
                state={state}
                active={entry.id === tab}
                focusItemId={focusItemId}
                refreshKey={refreshKey}
              />
            )}
          </TabPanel>
        ))}
      </Stack>
      <ConfirmDialog
        open={confirming}
        title={approveText.title}
        effect={approveText.effect}
        confirmVariant="primary"
        canUndo={false}
        confirmLabel={APPROVE_CONFIRM_LABEL}
        onCancel={() => setConfirming(false)}
        onConfirm={() => {
          setConfirming(false);
          void onApprove();
        }}
      />
      <ConfirmDialog
        open={asking}
        title={`Open version ${nextLabel}?`}
        effect={`This opens version ${nextLabel}. The frozen version ${state.phase.version} stays as it is.`}
        confirmVariant="primary"
        canUndo={false}
        confirmLabel={`Open Version ${nextLabel}`}
        onCancel={() => setAsking(false)}
        onConfirm={() => void openNext()}
      />
    </ScreenFrame>
  );
}
