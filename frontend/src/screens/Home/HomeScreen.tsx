// Home (spec 03): the initiatives, where each stands, what needs the user, and a way to open one.
//   HOM-01  title, line and New Initiative        HOM-02  the empty state
//   HOM-03  counts and Where They Are             HOM-04  Needs Your Attention
//   HOM-05  search, phase filter, sort, view      HOM-06  cards       HOM-07  list
//   HOM-08  nothing matches                       HOM-09  opening an initiative
//   HOM-10  rename                                HOM-11  delete      HOM-12  the reference initiative
// A value the backend sends as null reads Not recorded. Waiting, failing and the data that could not
// be read are each said in words (spec 03 section 5.4).
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import type { HomeEntry } from "../../api/client";
import { useInitiatives } from "../../initiatives/useInitiatives";
import { focusPageTitle } from "../../shell/focusPageTitle";
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import {
  Banner,
  Button,
  Columns,
  ConfirmDialog,
  EmptyState,
  Page,
  PageHeader,
  Stack,
  useToast,
} from "../../ui";
import { AttentionPanel } from "./AttentionPanel";
import { HomeFilters } from "./HomeFilters";
import { HomeSummary } from "./HomeSummary";
import {
  attentionItems,
  openPath,
  visibleInitiatives,
  type Query,
  type ViewKey,
} from "./homeModel";
import { InitiativeCards } from "./InitiativeCards";
import { InitiativeList } from "./InitiativeList";
import { ReferenceStatusBanner } from "./ReferenceStatusBanner";
import { UnreadableBanners } from "./UnreadableBanners";
import { useNow } from "./useNow";

const NEW_INITIATIVE_PATH = "/initiatives/new";
const LEFTOVER_NOTE =
  " Some files could not be removed yet and will be removed when the app next starts.";

export function HomeScreen() {
  useDocumentTitle("Initiatives");
  const { state, slow, reload, rename, remove } = useInitiatives();
  const navigate = useNavigate();
  const toast = useToast();
  const now = useNow();
  const [query, setQuery] = useState<Query>({ search: "", phase: "all", sort: "updated" });
  const [view, setView] = useState<ViewKey>("cards");
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<HomeEntry | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  // Which initiative gets focus back when its rename form closes. A ref: it is not shown.
  const focusAfter = useRef<string | null>(null);
  const searchBox = useRef<HTMLInputElement>(null);

  // When the rename form closes, put focus back on the initiative it was for, not on nothing.
  useEffect(() => {
    if (renamingId !== null || focusAfter.current === null) return;
    document.getElementById(`initiative-${focusAfter.current}`)?.querySelector("button")?.focus();
    focusAfter.current = null;
  }, [renamingId]);

  const open = (entry: HomeEntry) => void navigate(openPath(entry));

  function cancelRename() {
    focusAfter.current = renamingId;
    setRenamingId(null);
  }

  async function saveRename(entry: HomeEntry, name: string): Promise<string | null> {
    try {
      await rename(entry.id, name);
    } catch (error) {
      return error instanceof Error ? error.message : "The name could not be saved.";
    }
    focusAfter.current = entry.id;
    setRenamingId(null);
    toast.show({ message: "Initiative renamed." });
    return null;
  }

  async function confirmDelete() {
    const target = pendingDelete;
    setPendingDelete(null);
    if (target === null) return;
    try {
      const result = await remove(target.id);
      // The dialog gave focus back to the card's menu button, and that card is now gone, so focus
      // would fall to the page body. Put it on the page title, as a route change does (FND-17).
      focusPageTitle();
      toast.show({
        message: `Initiative deleted.${result.leftover === null ? "" : LEFTOVER_NOTE}`,
      });
    } catch (error) {
      setProblem(error instanceof Error ? error.message : "The initiative could not be deleted.");
    }
  }

  const header = (
    <PageHeader
      large
      title="Initiatives"
      description="Everything you are working on, in one place."
      actions={<Button onClick={() => void navigate(NEW_INITIATIVE_PATH)}>New Initiative</Button>}
    />
  );

  if (state.status !== "ready") {
    return (
      <Page>
        {header}
        {state.status === "error" ? (
          <Banner
            variant="error"
            title="The initiatives could not be loaded"
            action={
              <Button
                variant="secondary"
                onClick={() => {
                  reload();
                  focusPageTitle(); // the button is replaced by the loading state
                }}
              >
                Retry
              </Button>
            }
          >
            {state.message}
          </Banner>
        ) : slow ? (
          <Banner variant="info" title="Loading initiatives">
            This takes a moment.
          </Banner>
        ) : null}
      </Page>
    );
  }

  const { initiatives, unreadable, reference } = state.data;
  const shown = visibleInitiatives(initiatives, query);
  const waiting = attentionItems(initiatives);
  const handlers = {
    entries: shown,
    now,
    renamingId,
    onOpen: open,
    onStartRename: (entry: HomeEntry) => setRenamingId(entry.id),
    onCancelRename: cancelRename,
    onSaveRename: saveRename,
    onAskDelete: setPendingDelete,
  };

  return (
    <Page>
      {header}
      <Stack gap="4">
        <ReferenceStatusBanner status={reference} />
        <UnreadableBanners items={unreadable} />
        {problem === null ? null : (
          <Banner
            variant="error"
            title="That did not work"
            action={
              <Button
                variant="secondary"
                onClick={() => {
                  setProblem(null);
                  focusPageTitle(); // the banner, and this button with it, is gone
                }}
              >
                Dismiss
              </Button>
            }
          >
            {problem}
          </Banner>
        )}
        {initiatives.length === 0 ? (
          <EmptyState
            title="No Initiatives Yet"
            description="An initiative holds everything for one discovery exercise: the capability map, your documents, the findings, the business case and the roadmap."
            action={
              <Button onClick={() => void navigate(NEW_INITIATIVE_PATH)}>
                Create Your First Initiative
              </Button>
            }
          />
        ) : (
          <>
            {waiting.length === 0 ? (
              <Stack gap="3">
                <HomeSummary entries={initiatives} />
              </Stack>
            ) : (
              <Columns
                main={<HomeSummary entries={initiatives} />}
                side={
                  <AttentionPanel
                    items={waiting}
                    onOpen={(id) => {
                      const entry = initiatives.find((item) => item.id === id);
                      if (entry) open(entry);
                    }}
                  />
                }
              />
            )}
            <HomeFilters
              query={query}
              view={view}
              onQuery={setQuery}
              onView={setView}
              searchRef={searchBox}
            />
            {shown.length === 0 ? (
              <EmptyState
                description="No initiatives match. Clear the search or the phase filter."
                action={
                  <Button
                    variant="secondary"
                    onClick={() => {
                      setQuery({ ...query, search: "", phase: "all" });
                      searchBox.current?.focus(); // this box goes; the search box stays
                    }}
                  >
                    Clear Search and Filter
                  </Button>
                }
              />
            ) : view === "cards" ? (
              <InitiativeCards {...handlers} />
            ) : (
              <InitiativeList {...handlers} />
            )}
          </>
        )}
      </Stack>
      <ConfirmDialog
        open={pendingDelete !== null}
        title={`Delete “${pendingDelete?.name ?? ""}”?`}
        removes="its capability map, documents, findings and deliverables"
        canUndo={false}
        confirmLabel="Delete"
        onConfirm={() => void confirmDelete()}
        onCancel={() => setPendingDelete(null)}
      />
    </Page>
  );
}
