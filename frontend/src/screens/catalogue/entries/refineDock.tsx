// The catalogue entry for Refine with AI, the chat in the dock (M4b, spec 02 AIS-18, AIS-19; spec 04
// FRM-16). Synthetic content only: no BASF text and no recorded value. Each state is a small working
// demo, so the panel can be opened, typed into and decided on here; nothing is sent anywhere.
import { useState } from "react";
import {
  Button,
  Dock,
  RefineDock,
  type ChatMessage,
  type Proposal,
  type ProposalStatus,
  type RefineFailure,
  type RefinePending,
} from "../../../ui";
import type { CatalogueEntry } from "../types";
import styles from "./RefineDockEntries.module.css";

const WHOLE_MAP = "Whole map";
const NODE = "1.1 Define the job and hazards";

const SUGGESTIONS = [
  "Add a missing capability",
  "Use our own terminology",
  "Split this capability",
  "Merge duplicates",
];

const ASK: ChatMessage = {
  id: "m1",
  role: "user",
  text: "Add a capability for coordinating with the site team under Control the work.",
  proposals: [],
};

function proposal(id: string, status: ProposalStatus, title?: string, canUndo = true): Proposal {
  return {
    id,
    title: title ?? 'Add "Coordinate with the site team" to 3 Control the work',
    detail:
      "With two sub-capabilities: notify the site team before work starts, and confirm they heard.",
    status,
    canUndo,
  };
}

function offer(...proposals: Proposal[]): ChatMessage {
  return {
    id: `offer-${proposals.map((item) => item.id).join("-")}`,
    role: "assistant",
    text: "Here is what I would change. Nothing changes until you apply it.",
    proposals,
  };
}

interface DemoProps {
  open?: boolean;
  scope?: string;
  messages?: ChatMessage[];
  draft?: string;
  pending?: RefinePending | null;
  failed?: RefineFailure | null;
  error?: string | null;
  /** Words of the link that widens the scope (the Process Map says "Use All Steps"). */
  clearScopeLabel?: string;
  /** Why Apply and Undo are off (an approved baseline). */
  blockedReason?: string | null;
  /** The label that stands for the widest scope. */
  wholeScope?: string;
  hint?: string;
  suggestions?: string[];
}

/** The panel in its dock with the state a screen would keep for it: open or closed, the scope, the
 * conversation and the draft. Send adds the person's message; there is no AI in the catalogue. */
function RefineDockDemo({
  open: initiallyOpen = true,
  scope: initialScope = WHOLE_MAP,
  messages: initialMessages = [],
  draft: initialDraft = "",
  pending = null,
  failed = null,
  error = null,
  clearScopeLabel,
  blockedReason = null,
  wholeScope = WHOLE_MAP,
  hint = "Ask for changes to the map in plain words.",
  suggestions = SUGGESTIONS,
}: DemoProps) {
  const [open, setOpen] = useState(initiallyOpen);
  const [scope, setScope] = useState(initialScope);
  const [messages, setMessages] = useState(initialMessages);
  const [draft, setDraft] = useState(initialDraft);

  function decide(id: string, status: ProposalStatus) {
    setMessages((list) =>
      list.map((message) => ({
        ...message,
        proposals: message.proposals.map((item) => (item.id === id ? { ...item, status } : item)),
      })),
    );
  }

  const pendingCount = messages.reduce(
    (count, message) =>
      count + message.proposals.filter((item) => item.status === "pending").length,
    0,
  );
  return (
    <Dock
      chat={
        <RefineDock
          scopeLabel={scope}
          canClearScope={scope !== wholeScope}
          clearScopeLabel={clearScopeLabel}
          onClearScope={() => setScope(wholeScope)}
          blockedReason={blockedReason}
          open={open}
          onOpen={() => setOpen(true)}
          onMinimize={() => setOpen(false)}
          hint={hint}
          messages={messages}
          suggestions={suggestions}
          draft={draft}
          onDraft={setDraft}
          onSend={() => {
            setMessages((list) => [
              ...list,
              { id: `m-${list.length + 1}`, role: "user", text: draft.trim(), proposals: [] },
            ]);
            setDraft("");
          }}
          pending={pending}
          onCancel={() => undefined}
          failed={failed}
          onRetry={() => undefined}
          error={error}
          onApply={(id) => decide(id, "applied")}
          onDiscard={(id) => decide(id, "discarded")}
          onUndo={(id) => decide(id, "undone")}
          pendingCount={pendingCount}
        />
      }
      hint="Review the map, refine it if needed, then confirm it as the baseline."
      action={<Button>Confirm as Baseline</Button>}
    />
  );
}

export const REFINE_DOCK_ENTRIES: CatalogueEntry[] = [
  {
    id: "refinedock",
    title: "RefineDock",
    covers: ["RefineDock"],
    description:
      "Refine with AI, the chat that fills the chat slot of the dock. Closed, it is one 52 px bar: the sparkle, the name, a hint, the scope and Open chat (or how many proposals wait). Open, it holds the scope, a log of the conversation (at most 210 px, then it scrolls), ready-made requests while it is empty, a rounded box with a round Send button, and a note that nothing changes until a proposal is applied. The AI proposes and the person decides: a proposal shows Apply and Discard, an applied one shows Applied and Undo. It is controlled and fetches nothing. Open it, press a pill, type, press Apply: each state works here with made-up content.",
    states: [
      { name: "Collapsed", render: () => <RefineDockDemo open={false} /> },
      {
        name: "Collapsed, with proposals to review",
        render: () => (
          <RefineDockDemo
            open={false}
            messages={[
              ASK,
              offer(
                proposal("p1", "pending"),
                proposal("p2", "pending", 'Rename "Plan the work" to "Plan the job"'),
              ),
            ]}
          />
        ),
      },
      {
        name: "Open and empty, with the four suggestion pills",
        render: () => <RefineDockDemo />,
      },
      {
        name: "Open, a chosen node as the scope",
        render: () => <RefineDockDemo scope={NODE} draft="Split this into two capabilities" />,
      },
      {
        name: "With a conversation and a pending proposal",
        render: () => <RefineDockDemo messages={[ASK, offer(proposal("p1", "pending"))]} />,
      },
      {
        name: "Thinking, with a stage name",
        render: () => (
          <RefineDockDemo messages={[ASK]} pending={{ stage: "Checking the proposal" }} />
        ),
      },
      {
        name: "Thinking, before a stage is named",
        render: () => <RefineDockDemo messages={[ASK]} pending={{ stage: null }} />,
      },
      {
        name: "An applied proposal, with Undo",
        render: () => <RefineDockDemo messages={[ASK, offer(proposal("p1", "applied"))]} />,
      },
      {
        name: "An applied proposal that can no longer be undone",
        render: () => (
          <RefineDockDemo messages={[ASK, offer(proposal("p1", "applied", undefined, false))]} />
        ),
      },
      {
        name: "A discarded and an undone proposal",
        render: () => (
          <RefineDockDemo
            messages={[
              ASK,
              offer(
                proposal("p1", "discarded"),
                proposal("p2", "undone", 'Rename "Plan the work" to "Plan the job"'),
              ),
            ]}
          />
        ),
      },
      {
        name: "A failed answer, with Retry",
        render: () => (
          <RefineDockDemo
            messages={[ASK]}
            failed={{
              message: "No reply within the configured time.",
              kept: "The map was not changed.",
              retryable: true,
            }}
          />
        ),
      },
      {
        name: "A failed answer a repeat may not fix",
        render: () => (
          <RefineDockDemo
            messages={[ASK]}
            failed={{
              message: "The API rejected the credentials.",
              kept: "The map was not changed.",
              retryable: false,
            }}
          />
        ),
      },
      {
        name: "A refused send, with the error line",
        render: () => (
          <RefineDockDemo
            messages={[ASK]}
            draft="Remove everything"
            error="That change is outside the chosen scope, so it was not sent."
          />
        ),
      },
      {
        name: "On the Process Map: steps as the scope, Use All Steps, only the pills the backend returns",
        render: () => (
          <RefineDockDemo
            scope="ST-05"
            wholeScope="All steps"
            clearScopeLabel="Use All Steps"
            hint="Ask for changes to steps, roles or order."
            suggestions={["Check the roles"]}
          />
        ),
      },
      {
        name: "Apply and Undo off with a reason (an approved baseline), Discard still on",
        render: () => (
          <RefineDockDemo
            messages={[
              ASK,
              offer(
                proposal("p1", "pending"),
                proposal("p2", "applied", 'Rename "Plan the work" to "Plan the job"'),
              ),
            ]}
            blockedReason="Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it."
          />
        ),
      },
      {
        name: "In a narrow container, with long text",
        render: () => (
          <div className={styles.narrow}>
            <RefineDockDemo
              scope="1.1.2 A synthetic sub-capability whose name is long enough to wrap in a narrow panel"
              messages={[
                {
                  ...ASK,
                  text: "Rename it to AReallyLongSyntheticNameWithNoBreaksInItAtAllSoItHasToWrapInsideTheBubble please.",
                },
                offer(
                  proposal(
                    "p1",
                    "pending",
                    'Rename "A synthetic capability with a long name" to "A synthetic capability with another long name"',
                  ),
                ),
              ]}
            />
          </div>
        ),
      },
    ],
  },
];
