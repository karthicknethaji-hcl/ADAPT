// The shell components (spec 01 section 5.5: top bar, rail, phase bar, panel). Like src/ui, every
// one appears in the catalogue page in every state, except AppShell, which hosts the catalogue.
export { AppShell } from "./AppShell";
export { DetailsContent } from "./DetailsContent";
export { PhaseBar } from "./PhaseBar";
export { Rail, type RailInitiative } from "./Rail";
export { ShellRoute } from "./ShellRoute";
export { SidePanel, type PanelMode } from "./SidePanel";
export { useHelp } from "./useHelp";
export { useSidePanel, type DetailsSpec } from "./SidePanelContext";
export { TopBar } from "./TopBar";
export { UserMenu } from "./UserMenu";
