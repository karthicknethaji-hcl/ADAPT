// Catalogue entries for the shell components. AppShell is the page the reader is looking at, so it
// has no preview of its own (see SELF_HOSTING in the catalogue test). Synthetic content only.
import {
  DetailsContent,
  PhaseBar,
  Rail,
  SidePanel,
  TopBar,
  UserMenu,
  useSidePanel,
} from "../../../shell";
import type { ActorState } from "../../../shell/useActor";
import {
  AccountCard,
  ArtefactTitle,
  Button,
  Chip,
  DetailList,
  Icon,
  SectionLabel,
  Stack,
  Text,
  type StepNavStep,
} from "../../../ui";
import type { CatalogueEntry } from "../types";

const READY_ACTOR = {
  id: "local",
  name: "Karthick Nethaji",
  initials: "KN",
  role: "Discovery consultant",
};
const READY: ActorState = { status: "ready", actor: READY_ACTOR };
const LOADING: ActorState = { status: "loading" };
const FAILED: ActorState = {
  status: "error",
  message: "The backend could not be reached, so nothing was loaded.",
};
const INITIATIVE = { id: "ini-00000001", name: "Synthetic initiative" };

const noop = () => undefined;

/** Opens the real shell's right-hand panel for a synthetic item, and fills it with DetailsContent. */
function DetailsDemo() {
  const side = useSidePanel();
  return (
    <Stack gap="3">
      <Text>
        The catalogue page sits inside the shell, so this opens the real panel at the right of the
        window and draws its content there.
      </Text>
      <div>
        <Button
          variant="secondary"
          onClick={() => side?.openDetails({ chip: "1.1", heading: "Define the job and hazards" })}
        >
          Show details of a synthetic item
        </Button>
      </div>
      <DetailsContent>
        <DetailList items={[{ label: "Status", value: <Chip variant="blue">Hypothesis</Chip> }]} />
      </DetailsContent>
    </Stack>
  );
}

const STEP_LABELS = ["Describe", "Generate", "Review and Confirm"];

/** The three steps of Frame, the one at `current` (0 to 2) current; 3 means every step is done. A
 * done step goes back to its screen, so it is a button, as on the screen. */
function steps(current: number): StepNavStep[] {
  return STEP_LABELS.map((label, index) => ({
    label,
    state: index < current ? "done" : index === current ? "current" : "upcoming",
    onSelect: index < current ? noop : undefined,
  }));
}

export const SHELL_ENTRIES: CatalogueEntry[] = [
  {
    id: "detailscontent",
    title: "DetailsContent",
    covers: ["DetailsContent"],
    description:
      "How a screen fills the right-hand panel with the item that is selected. The content is drawn inside the panel but stays in the screen's own tree, so a form in it keeps its text while the screen redraws. It draws nothing while the panel is closed or shows Help. Press the button to open it.",
    states: [{ name: "Opened from a screen", render: () => <DetailsDemo /> }],
  },
  {
    id: "topbar",
    title: "TopBar",
    covers: ["TopBar"],
    description:
      "The breadcrumb (Blueprint Studio, then the initiative name when one is open) and Help. The account menu is not here: it is the user card at the foot of the Rail (UIR-11). There is no Restart Prototype and no Sign Out screen.",
    states: [
      {
        name: "No initiative open",
        render: () => (
          <TopBar
            initiativeName={null}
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
            helpOpen={false}
            helpPanelId="p2"
            breadcrumbLabel="Breadcrumb, preview p2"
            onToggleHelp={noop}
          />
        ),
      },
      {
        name: "A page name after Blueprint Studio",
        render: () => (
          <TopBar
            initiativeName={null}
            pageName="New Initiative"
            helpOpen={false}
            helpPanelId="p5"
            breadcrumbLabel="Breadcrumb, preview p5"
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
              helpOpen
              helpPanelId="p4"
              breadcrumbLabel="Breadcrumb, preview p4"
              onToggleHelp={noop}
            />
            <div id="p4" />
          </>
        ),
      },
    ],
  },
  {
    id: "accountcard",
    title: "AccountCard",
    covers: ["AccountCard"],
    description:
      "The trigger of the account menu, at the foot of the Rail (UIR-09): the initials in a purple circle, the name, the role and a chevron, on a light grey rounded card. Collapsed it is the circle alone. A blank role says Not recorded; while the user loads or fails there is a user icon and no role.",
    states: [
      {
        name: "Name and role",
        render: () => (
          <AccountCard initials="KN" name="Karthick Nethaji" roleLine="Discovery consultant" />
        ),
      },
      {
        name: "No role recorded",
        render: () => <AccountCard initials="KN" name="Karthick Nethaji" roleLine="Not recorded" />,
      },
      {
        name: "Collapsed: the circle alone",
        render: () => (
          <AccountCard
            initials="KN"
            name="Karthick Nethaji"
            roleLine="Discovery consultant"
            collapsed
            aria-label="Account menu for Karthick Nethaji KN"
          />
        ),
      },
      {
        name: "No user yet",
        render: () => <AccountCard initials={<Icon name="user" />} name="Loading…" />,
      },
    ],
  },
  {
    id: "usermenu",
    title: "UserMenu",
    covers: ["UserMenu"],
    description:
      "The account menu: the AccountCard, and above it a menu with the single local user's name and Profile, Settings and Sign Out, visible, disabled, and each saying Not available in this version. Collapsed, the card is the circle alone and the menu opens beside it. There is no sign-in.",
    states: [
      { name: "Ready", render: () => <UserMenu actor={READY} /> },
      {
        name: "Open: the local user and the three disabled items",
        tall: true,
        render: () => <UserMenu actor={READY} initiallyOpen />,
      },
      {
        name: "No role recorded",
        render: () => (
          <UserMenu actor={{ status: "ready", actor: { ...READY_ACTOR, role: null } }} />
        ),
      },
      {
        name: "Collapsed: the circle alone",
        render: () => <UserMenu actor={READY} collapsed />,
      },
      {
        name: "Collapsed and open: the menu beside the circle",
        tall: true,
        render: () => <UserMenu actor={READY} collapsed initiallyOpen />,
      },
      { name: "The user is still loading", render: () => <UserMenu actor={LOADING} /> },
      { name: "The user could not be loaded", render: () => <UserMenu actor={FAILED} /> },
    ],
  },
  {
    id: "rail",
    title: "Rail",
    covers: ["Rail"],
    description:
      "Home and the collapse toggle in the top row, then a divider. With an initiative open: Overview, Frame, Discover, Design and Validate, Decide, Deliver, a second divider, and Deliverables, in that order. The user card is at the foot. The initiative's name is not drawn: it is in the breadcrumb and in the navigation's accessible name. Collapsed, the same items stay in the same order and keep their names, with the toggle above Home.",
    states: [
      {
        name: "No initiative, expanded",
        render: () => (
          <Rail
            initiative={null}
            collapsed={false}
            onToggle={noop}
            label="Main, preview: no initiative, expanded"
            account={<UserMenu actor={READY} />}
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
            account={<UserMenu actor={READY} />}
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
            account={<UserMenu actor={READY} />}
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
            account={<UserMenu actor={READY} collapsed />}
          />
        ),
      },
      {
        name: "A narrow screen: collapsed with no toggle",
        render: () => (
          <Rail
            initiative={INITIATIVE}
            collapsed
            label="Main, preview: a narrow screen"
            account={<UserMenu actor={READY} collapsed />}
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
      "The phase header, one row: the phase title, the Reference run badge where the content has one, the phase's steps, and at the right whatever the screen offers, such as Download. It carries no status chip: that sits beside the heading of the artefact it describes (see ArtefactTitle, and the Tabs entry for the chip at the right end of a tab strip). An imported map has no badge.",
    states: [
      {
        name: "Describe current",
        render: () => (
          <PhaseBar
            title="Frame"
            steps={steps(0)}
            stepsLabel="Steps in Frame, Describe current"
            badge="live"
          />
        ),
      },
      {
        name: "Review and Confirm current",
        render: () => (
          <PhaseBar
            title="Frame"
            steps={steps(2)}
            stepsLabel="Steps in Frame, Review and Confirm current"
            badge="live"
          />
        ),
      },
      {
        name: "All done, with Download",
        render: () => (
          <PhaseBar
            title="Frame"
            steps={steps(3)}
            stepsLabel="Steps in Frame, all done"
            badge="live"
            actions={
              <Button variant="secondary" aria-haspopup="menu">
                Download
              </Button>
            }
          />
        ),
      },
      {
        name: "With the Live badge",
        render: () => (
          <PhaseBar
            title="Frame"
            steps={steps(1)}
            stepsLabel="Steps in Frame, with the Live badge"
            badge="live"
          />
        ),
      },
      {
        name: "With the Reference run badge",
        render: () => (
          <PhaseBar
            title="Frame"
            steps={steps(2)}
            stepsLabel="Steps in Frame, with the Reference run badge"
            badge="reference"
          />
        ),
      },
      {
        name: "Without a badge",
        render: () => (
          <PhaseBar title="Frame" steps={steps(2)} stepsLabel="Steps in Frame, with no badge" />
        ),
      },
    ],
  },
  {
    id: "artefacttitle",
    title: "ArtefactTitle",
    covers: ["ArtefactTitle"],
    description:
      "The title of what a phase produces, with its status chip beside it, and an optional line after the chip, such as the counts of the Capability Map. The chip says what state the artefact is in (UIR-04), so it is here and not in the phase header. With no status (a map not yet made) it is the title alone. Purple is in progress, green is approved.",
    states: [
      {
        name: "Baseline confirmed, with the counts",
        render: () => (
          <ArtefactTitle title="Capability Map" status="Baseline Version 0.1">
            7 groups, 22 capabilities, 55 sub-capabilities
          </ArtefactTitle>
        ),
      },
      {
        name: "Map to Confirm",
        render: () => (
          <ArtefactTitle title="Capability Map" status="Map to Confirm">
            7 groups, 22 capabilities, 55 sub-capabilities
          </ArtefactTitle>
        ),
      },
      {
        name: "A draft of the next version",
        render: () => (
          <ArtefactTitle title="Capability Map" status="Version 0.2, Draft">
            7 groups, 23 capabilities, 55 sub-capabilities
          </ArtefactTitle>
        ),
      },
      {
        name: "Approved, in green",
        render: () => (
          <ArtefactTitle
            title="Process Map"
            status="Process Map approved, Version 0.1"
            statusVariant="green"
          />
        ),
      },
      {
        name: "No status",
        render: () => <ArtefactTitle title="Capability Map" />,
      },
    ],
  },
  {
    id: "sidepanel",
    title: "SidePanel",
    covers: ["SidePanel"],
    description:
      "One panel, one mode at a time, with a label naming the mode. Help (M1) and Details (M4, the selected item of a screen, with an id chip, its name on one line, and what is known about it) are built; Refine with AI and Evidence arrive with M4b and M5.",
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
      {
        name: "Details, with a chip and a detail list",
        render: () => (
          <SidePanel
            open
            mode="details"
            id="side-3"
            chip="1.1"
            heading="Synthetic capability one"
            onClose={noop}
          >
            <SectionLabel first>Where It Sits</SectionLabel>
            <Text>Level 3, capability. Synthetic group one / Synthetic capability one</Text>
            <SectionLabel>Status and Basis</SectionLabel>
            <DetailList
              items={[
                { label: "Status", value: <Chip variant="blue">Hypothesis</Chip> },
                {
                  label: "Basis",
                  value: "Inferred from industry knowledge. Not from your documents.",
                },
                { label: "Why It Is Here", value: "Not recorded" },
              ]}
            />
          </SidePanel>
        ),
      },
      {
        name: "Details, a long name on one line",
        render: () => (
          <SidePanel
            open
            mode="details"
            id="side-4"
            chip="1.1.2"
            heading="A synthetic sub-capability whose name is far too long to fit on one line of the panel"
            onClose={noop}
          >
            <Text tone="muted">
              The name is cut with an ellipsis; its full text is the tooltip.
            </Text>
          </SidePanel>
        ),
      },
      {
        name: "Details, without a chip",
        render: () => (
          <SidePanel open mode="details" id="side-5" heading="Synthetic item" onClose={noop}>
            <Text>Synthetic content.</Text>
          </SidePanel>
        ),
      },
    ],
  },
];
