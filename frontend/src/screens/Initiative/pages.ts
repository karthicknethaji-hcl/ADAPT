// The screens of an initiative that later milestones build (spec README_Execution_Order). Until
// then each route shows a page that says so and which milestone builds it, never an empty list that
// could be mistaken for "nothing here" (M2 change request, decision D6).
export interface PendingPageSpec {
  /** The last segment of /initiatives/:id/<segment>, as the rail links it. */
  segment: string;
  title: string;
  milestone: string;
  /** What the screen will hold, from the specs. */
  holds: string;
}

export const PENDING_PAGES: PendingPageSpec[] = [
  {
    segment: "overview",
    title: "Overview",
    milestone: "M8",
    holds:
      "The next action, the pipeline, what is in this initiative, what needs your decision and recent activity (spec 07).",
  },
  {
    segment: "design",
    title: "Design and Validate",
    milestone: "M7",
    holds: "The target solution, the fit-gap and the requirements (spec 06).",
  },
  {
    segment: "decide",
    title: "Decide",
    milestone: "M8",
    holds: "A preview of the business case template, labelled Upcoming (spec 07).",
  },
  {
    segment: "deliver",
    title: "Deliver",
    milestone: "M8",
    holds: "A preview of the roadmap and features view, labelled Upcoming (spec 07).",
  },
  {
    segment: "deliverables",
    title: "Deliverables",
    milestone: "M8",
    holds: "Everything generated in this initiative, with real downloads (spec 07).",
  },
];

/**
 * The parts of the Discover findings screen that are not built yet: the tabs other than the Process
 * Map are M6, and the Process Map itself is the next slice of M5 (M5 plan section 1). The Discover
 * route itself is built (screens/Discover); these fill its tabs until then.
 */
export const DISCOVER_TAB_PAGES: Record<string, PendingPageSpec> = {
  process: {
    segment: "discover",
    title: "Process Map",
    milestone: "M5",
    holds:
      "The swimlane of steps by role and stage, with control points, handovers and the evidence behind each step (spec 05, DIS-10 to DIS-19).",
  },
  roles: {
    segment: "discover",
    title: "Roles and RACI",
    milestone: "M6",
    holds: "The Matrix, the Roles, and the Rules and Conflicts (spec 05, DIS-20 to DIS-30).",
  },
  coverage: {
    segment: "discover",
    title: "Map vs Evidence",
    milestone: "M6",
    holds:
      "Each capability group and capability with its evidence status and the units behind it (spec 05, DIS-31, DIS-32).",
  },
  gaps: {
    segment: "discover",
    title: "Gaps and Questions",
    milestone: "M6",
    holds: "The open items and the workshop questions made from them (spec 05, DIS-33 to DIS-35).",
  },
  options: {
    segment: "discover",
    title: "Solution Options",
    milestone: "M6",
    holds:
      "The solution suggestions by category, each tied to the findings behind it (spec 05, DIS-36).",
  },
};
