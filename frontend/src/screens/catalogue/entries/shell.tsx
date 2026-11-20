// Catalogue entries for the shell components. AppShell is the page the reader is looking at, so it
// has no preview of its own (see SELF_HOSTING in the catalogue test). Synthetic content only.
import { PhaseBar, Rail, SidePanel, TopBar, UserMenu, type PhaseStatus } from "../../../shell";
import type { ActorState } from "../../../shell/useActor";
import { Stack, Text, type Step } from "../../../ui";
import type { CatalogueEntry } from "../types";

const READY: ActorState = {
  status: "ready",
  actor: { id: "local", name: "Local user", initials: "LU" },
};
const LOADING: ActorState = { status: "loading" };
const FAILED: ActorState = {
  status: "error",
  message: "The backend could not be reached, so nothing was loaded.",
};
const INITIATIVE = { id: "ini-00000001", name: "Synthetic initiative" };

const STATUSES: Record<PhaseStatus, Step[]> = {
  "Not Started": [
    { label: "Step 1", state: "todo" },
    { label: "Step 2", state: "todo" },
  ],
  "In Progress": [
    { label: "Step 1", state: "done" },
    { label: "Step 2", state: "current" },
    { label: "Step 3", state: "todo" },
  ],
  Approved: [
    { label: "Step 1", state: "done" },
    { label: "Step 2", state: "done" },
  ],
};

const noop = () => undefined;

export const SHELL_ENTRIES: CatalogueEntry[] = [
  {
    id: "topbar",
    title: "TopBar",
    covers: ["TopBar"],
    description:
      "The breadcrumb (Blueprint Studio, then the initiative name when one is open), Help, and the account menu. There is no Restart Prototype and no Sign Out screen.",
    states: [
      {
        name: "No initiative open",
        render: () => (
          <TopBar
            initiativeName={null}
            actor={READY}
            helpOpen={false}
            helpPanelId="p1"
            breadcrumbLabel="Breadcrumb, preview p1"
            onToggleHelp={noop}
          />
        ),
      },
      {
        name: "An initiative open",
        render: () => (
          <TopBar
            initiativeName={INITIATIVE.name}
            actor={READY}
            helpOpen={false}
            helpPanelId="p2"
            breadcrumbLabel="Breadcrumb, preview p2"
            onToggleHelp={noop}
          />
        ),
      },
      {
        name: "Help open",
        // The Help button points at the open panel (aria-controls), so the preview needs an element
        // with that id. In the app it is the real panel.
        render: () => (
          <>
            <TopBar
              initiativeName={INITIATIVE.name}
              actor={READY}
              helpOpen
              helpPanelId="p4"
              breadcrumbLabel="Breadcrumb, preview p4"
              onToggleHelp={noop}
            />
            <div id="p4" />
          </>
        ),
      },
      {
        name: "The local user is still loading",
        render: () => (
          <TopBar
            initiativeName={null}
            actor={LOADING}
            helpOpen={false}
            helpPanelId="p3"
            breadcrumbLabel="Breadcrumb, preview p3"
            onToggleHelp={noop}
          />
        ),
      },
    ],
  },
  {
    id: "usermenu",
    title: "UserMenu",
    covers: ["UserMenu"],
    description:
      "The single local user's initials and name. Profile, Preferences and Sign Out are visible, disabled, and each says Not available in this version.",
    states: [
      { name: "Ready", render: () => <UserMenu actor={READY} /> },
      {
        name: "Open: the local user and the three disabled items",
        tall: true,
        render: () => <UserMenu actor={READY} initiallyOpen />,
      },
      { name: "The user could not be loaded", render: () => <UserMenu actor={FAILED} /> },
    ],
  },
  {
    id: "rail",
    title: "Rail",
    covers: ["Rail"],
    description:
      "Home always. With an initiative open: Overview, Frame, Discover, Design and Validate, Decide, Deliver, Deliverables, in that order. Collapsed, the same items stay in the same order and keep their names.",
    states: [
      {
        name: "No initiative, expanded",
        render: () => (
          <Rail
            initiative={null}
            collapsed={false}
            onToggle={noop}
            label="Main, preview: no initiative, expanded"
          />
        ),
      },
      {
        name: "An initiative, expanded",
        render: () => (
          <Rail
            initiative={INITIATIVE}
            collapsed={false}
            onToggle={noop}
            label="Main, preview: an initiative, expanded"
          />
        ),
      },
      {
        name: "An initiative, a page current",
        render: () => (
          <Rail
            initiative={INITIATIVE}
            collapsed={false}
            onToggle={noop}
            label="Main, preview: an initiative, a page current"
            previewActivePath={`/initiatives/${INITIATIVE.id}/discover`}
          />
        ),
      },
      {
        name: "An initiative, collapsed",
        render: () => (
          <Rail
            initiative={INITIATIVE}
            collapsed
            onToggle={noop}
            label="Main, preview: an initiative, collapsed"
          />
        ),
      },
    ],
  },
  {
    id: "phasebar",
    title: "PhaseBar",
    covers: ["PhaseBar"],
    description:
      "The phase title, a status chip, a progress strip, the Reference run or Live badge, and Download where the screen has output.",
    states: [
      ...(Object.keys(STATUSES) as PhaseStatus[]).map((status) => ({
        name: status,
        render: () => (
          <PhaseBar
            title="Synthetic phase"
            status={status}
            steps={STATUSES[status]}
            badge="reference"
          />
        ),
      })),
      {
        name: "Live, with Download",
        render: () => (
          <PhaseBar
            title="Synthetic phase"
            status="In Progress"
            steps={STATUSES["In Progress"]}
            badge="live"
            onDownload={noop}
            downloadLabel="Download Map"
          />
        ),
      },
    ],
  },
  {
    id: "sidepanel",
    title: "SidePanel",
    covers: ["SidePanel"],
    description:
      "One panel, one mode at a time, with a label naming the mode. Only Help is built in M1; Refine with AI and Evidence arrive with M4 and M5.",
    states: [
      {
        name: "Help, with nothing to say yet",
        render: () => <SidePanel open mode="help" id="side-1" onClose={noop} />,
      },
      {
        name: "Help, with content",
        render: () => (
          <SidePanel open mode="help" id="side-2" onClose={noop}>
            <Stack gap="2">
              <Text>Synthetic help for a synthetic screen.</Text>
            </Stack>
          </SidePanel>
        ),
      },
    ],
  },
];
