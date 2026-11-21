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
    segment: "frame",
    title: "Frame",
    milestone: "M4",
    holds:
      "The New Initiative form, the capability map and the baseline. An initiative with no generated map opens here (spec 04).",
  },
  {
    segment: "discover",
    title: "Discover",
    milestone: "M5 and M6",
    holds:
      "Evidence, the process map, roles and RACI, map against evidence, gaps and questions (spec 05).",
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
