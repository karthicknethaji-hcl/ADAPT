// Catalogue entries for the parts of the Details panel of a process step (M5b; spec 05 DIS-15 to
// DIS-18): QuoteBox, PageImage, CheckList, HistoryList and LinkButton. Synthetic content only: no BASF text. The
// page image is a small drawing made here, so nothing is fetched.
import { CheckList, HistoryList, LinkButton, PageImage, QuoteBox, Stack, Text } from "../../../ui";
import type { CatalogueEntry } from "../types";
import PAGE from "./synthetic-page.svg";

const noop = () => undefined;

export const DETAIL_PART_ENTRIES: CatalogueEntry[] = [
  {
    id: "quotebox",
    title: "QuoteBox",
    covers: ["QuoteBox"],
    description:
      "A passage from a source document in a bordered box: Source Text (the passage highlighted, with an amber mark that is also a heavier underline) and Evidence (the passage in quotation marks). The text is document content and is only shown as text. Synthetic.",
    states: [
      {
        name: "Highlighted, as Source Text",
        render: () => (
          <QuoteBox highlight>
            A synthetic sentence that a step rests on, as the source wrote it.
          </QuoteBox>
        ),
      },
      {
        name: "Quoted, as Evidence",
        render: () => <QuoteBox quoted>A synthetic sentence quoted as evidence.</QuoteBox>,
      },
      {
        name: "A step added by a person: no source text",
        render: () => (
          <QuoteBox>
            <Stack gap="1">
              <Text tone="muted">Not stated in source. Added by you.</Text>
              <Text>Reason: a synthetic reason the documents do not show it.</Text>
            </Stack>
          </QuoteBox>
        ),
      },
    ],
  },
  {
    id: "pageimage",
    title: "PageImage",
    covers: ["PageImage"],
    description:
      "The real image of a source page, drawn from the stored file (AIS-17), where the prototype draws a dashed placeholder. It says so while the image loads and when it could not be shown, so a missing image is never an empty box. Synthetic drawing, not a document page.",
    states: [
      {
        name: "Shown",
        render: () => <PageImage src={PAGE} alt="Page 3 of S1" />,
      },
      {
        name: "Could not be shown",
        render: () => <PageImage src="data:image/png;base64,AAAA" alt="Page 3 of S1" />,
      },
    ],
  },
  {
    id: "checklist",
    title: "CheckList",
    covers: ["CheckList"],
    description:
      "What was checked about a step, one line each: a tick for a check that passed and a warning for one that needs a look. Each has a word for a screen reader and the line says which it is.",
    states: [
      {
        name: "Passed and needing a look",
        render: () => (
          <CheckList
            label="Checks on SY-04"
            items={[
              { ok: true, text: "Quote found on page 3" },
              { ok: true, text: "Location matches the source" },
              { ok: false, text: "Image-read page: the page has not been checked by a person" },
            ]}
          />
        ),
      },
    ],
  },
  {
    id: "historylist",
    title: "HistoryList",
    covers: ["HistoryList"],
    description:
      "What was done to a step, oldest first: the action in words, who, when, the reason or note, and for an edit each field that changed with its value before and after. It is where an edit's original stays visible (FND-11) and where a change an applied Refine proposal made is recorded. The prototype draws no such list; it was added because the history is stored and would otherwise be shown nowhere. Synthetic.",
    states: [
      {
        name: "Edited, accepted and commented",
        render: () => (
          <HistoryList
            label="History of SY-04"
            items={[
              {
                action: "Edited",
                who: "You",
                when: "22 Nov 2026, 14:05 UTC",
                at: "2026-11-22T14:05:00.000Z",
                note: "A synthetic reason the source names another role.",
                noteLabel: "Reason",
                changes: [
                  {
                    field: "Description",
                    before: "“Check the form”",
                    after: "“Check the form twice”",
                  },
                  { field: "Role", before: "Clerk", after: "Manager" },
                ],
              },
              {
                action: "Accepted",
                who: "You",
                when: "22 Nov 2026, 14:06 UTC",
                at: "2026-11-22T14:06:00.000Z",
              },
              {
                action: "Comment",
                who: "You",
                when: "22 Nov 2026, 14:07 UTC",
                at: "2026-11-22T14:07:00.000Z",
                note: "A synthetic comment.",
              },
            ]}
          />
        ),
      },
      {
        name: "Recorded by an applied Refine proposal",
        render: () => (
          <HistoryList
            label="History of SY-05"
            items={[
              {
                action: "Edited",
                who: "You",
                when: "22 Nov 2026, 15:10 UTC",
                at: "2026-11-22T15:10:00.000Z",
                note: "Lane changed by an applied proposal",
                noteLabel: "Reason",
                changes: [{ field: "Role", before: "Clerk", after: "Store keeper" }],
              },
            ]}
          />
        ),
      },
    ],
  },
  {
    id: "linkbutton",
    title: "LinkButton",
    covers: ["LinkButton"],
    description:
      "An action that reads as a link (blue, underlined) and does something on this page: choose a step, start a connection. A real button, at least 44 px high. Going to another page is a real link, not this.",
    states: [
      {
        name: "Default",
        render: () => <LinkButton onClick={noop}>SY-04 Confirm the area is ready</LinkButton>,
      },
      {
        name: "Disabled",
        render: () => <LinkButton disabled>Add Previous Step</LinkButton>,
      },
    ],
  },
];
