// A5 (AIS-18, AIS-19): a proposal is shown with Apply and Discard, nothing changes until Apply, and
// Undo takes an applied one back. F4 (FRM-16): Refine with AI on the map, with the whole map or a
// chosen node as its scope. S-F8 (FND-20 to FND-23): the chat of the dock is one library part.
// FND-17: every control is a real, labelled control, and every state passes axe. AIS-11: a running
// request shows "Thinking…", the stage and Cancel. AIS-13: a failed answer names what failed and
// what was kept, and offers Retry.
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState, type ComponentProps } from "react";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { RefineDock, type ChatMessage, type Proposal } from "./RefineDock";

type DockProps = ComponentProps<typeof RefineDock>;

const SUGGESTIONS = [
  "Add a missing capability",
  "Use our own terminology",
  "Split this capability",
  "Merge duplicates",
];

function proposal(overrides: Partial<Proposal> = {}): Proposal {
  return {
    id: "prop-1",
    title: 'Add "Coordinate with the control room" to 3 Control the work',
    detail: "With two sub-capabilities: notify the control room, and confirm the acknowledgement.",
    status: "pending",
    canUndo: true,
    ...overrides,
  };
}

const ASK: ChatMessage = {
  id: "m1",
  role: "user",
  text: "Add a capability for coordinating with the control room under Control the work.",
  proposals: [],
};

function offer(overrides: Partial<Proposal> = {}): ChatMessage {
  return {
    id: "m2",
    role: "assistant",
    text: "Here is what I would change. Nothing changes until you apply it.",
    proposals: [proposal(overrides)],
  };
}

/** Every handler is a spy, so a test can say which one was called and with what. */
function dockProps(overrides: Partial<DockProps> = {}): DockProps {
  return {
    scopeLabel: "Whole map",
    canClearScope: false,
    onClearScope: vi.fn(),
    open: true,
    onOpen: vi.fn(),
    onMinimize: vi.fn(),
    hint: "Ask for changes to the map in plain words.",
    messages: [],
    suggestions: SUGGESTIONS,
    draft: "",
    onDraft: vi.fn(),
    onSend: vi.fn(),
    pending: null,
    onCancel: vi.fn(),
    failed: null,
    onRetry: vi.fn(),
    error: null,
    onApply: vi.fn(),
    onDiscard: vi.fn(),
    onUndo: vi.fn(),
    pendingCount: 0,
    ...overrides,
  };
}

/** The screen owns the draft; this does what the screen does, so typing can be tested. */
function Typing({ overrides = {} }: { overrides?: Partial<DockProps> }) {
  const [draft, setDraft] = useState("");
  return <RefineDock {...dockProps({ ...overrides, draft, onDraft: setDraft })} />;
}

describe("RefineDock, closed", () => {
  it("F4: the whole bar is one button that names the panel and the scope, and opens it", async () => {
    const onOpen = vi.fn();
    render(<RefineDock {...dockProps({ open: false, onOpen })} />);
    const bar = screen.getByRole("button", { name: "Refine with AI, scope Whole map" });
    expect(bar).toHaveAttribute("aria-expanded", "false");
    expect(bar).toHaveTextContent("Refine with AI");
    expect(bar).toHaveTextContent("Ask for changes to the map in plain words.");
    expect(bar).toHaveTextContent("Scope: Whole map");
    expect(bar).toHaveTextContent("Open chat");
    expect(screen.queryByRole("region", { name: "Refine with AI" })).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
    await userEvent.setup().click(bar);
    expect(onOpen).toHaveBeenCalledTimes(1);
  });

  it("F4: proposals that wait for a decision are counted on the bar, in words and in its name", () => {
    render(<RefineDock {...dockProps({ open: false, pendingCount: 2 })} />);
    const bar = screen.getByRole("button", { name: /^Refine with AI, scope Whole map/ });
    expect(bar).toHaveTextContent("2 to review");
    expect(bar).not.toHaveTextContent("Open chat");
    expect(bar).toHaveAccessibleName("Refine with AI, scope Whole map, 2 to review");
  });

  it("F4: a chosen node is the scope, in words", () => {
    render(
      <RefineDock {...dockProps({ open: false, scopeLabel: "1.1 Define the job and hazards" })} />,
    );
    expect(
      screen.getByRole("button", { name: "Refine with AI, scope 1.1 Define the job and hazards" }),
    ).toHaveTextContent("Scope: 1.1 Define the job and hazards");
  });
});

describe("RefineDock, open", () => {
  it("F4, S-F8: it is a region named Refine with AI, with the scope, a labelled box and Send", () => {
    render(<RefineDock {...dockProps()} />);
    const region = screen.getByRole("region", { name: "Refine with AI" });
    expect(within(region).getByText("Scope: Whole map")).toBeInTheDocument();
    const box = within(region).getByRole("textbox", { name: "Message to the AI" });
    expect(box).toHaveAttribute("placeholder", "Ask for a change");
    expect(within(region).getByRole("button", { name: "Send" })).toBeInTheDocument();
    expect(within(region).queryByRole("button", { name: /Refine with AI/ })).toBeNull();
  });

  it("A5: the note under the box says nothing changes until a proposal is applied, and describes the box", () => {
    render(<RefineDock {...dockProps()} />);
    const note = screen.getByText("Nothing changes until you apply a proposal.");
    expect(note).toBeInTheDocument();
    expect(screen.queryByText(/recorded examples/)).toBeNull();
    expect(screen.getByRole("textbox", { name: "Message to the AI" })).toHaveAccessibleDescription(
      "Nothing changes until you apply a proposal.",
    );
  });

  it("F4: Minimize chat is an icon button, expanded, and it calls the handler", async () => {
    const onMinimize = vi.fn();
    render(<RefineDock {...dockProps({ onMinimize })} />);
    const minimize = screen.getByRole("button", { name: "Minimize chat" });
    expect(minimize).toHaveAttribute("aria-expanded", "true");
    await userEvent.setup().click(minimize);
    expect(onMinimize).toHaveBeenCalledTimes(1);
  });

  it("F4: Use the Whole Map is offered only when the scope is narrower than the whole map", async () => {
    const onClearScope = vi.fn();
    const { rerender } = render(<RefineDock {...dockProps({ canClearScope: false })} />);
    expect(screen.queryByRole("button", { name: "Use the Whole Map" })).toBeNull();
    rerender(
      <RefineDock
        {...dockProps({
          canClearScope: true,
          onClearScope,
          scopeLabel: "1.1 Define the job and hazards",
        })}
      />,
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Use the Whole Map" }));
    expect(onClearScope).toHaveBeenCalledTimes(1);
  });

  it("A5, DIS-38: a screen can word the link that widens the scope, and the default words stay", async () => {
    const onClearScope = vi.fn();
    render(
      <RefineDock
        {...dockProps({
          canClearScope: true,
          onClearScope,
          scopeLabel: "ST-05",
          clearScopeLabel: "Use All Steps",
        })}
      />,
    );
    expect(screen.getByText("Scope: ST-05")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Use the Whole Map" })).toBeNull();
    await userEvent.setup().click(screen.getByRole("button", { name: "Use All Steps" }));
    expect(onClearScope).toHaveBeenCalledTimes(1);
  });

  it("FND-17: the conversation is a labelled log in the page before anything is in it, and it stays the same element", () => {
    const { rerender } = render(<RefineDock {...dockProps()} />);
    const log = screen.getByRole("log", { name: "Conversation with the AI" });
    expect(log).toBeEmptyDOMElement();
    rerender(<RefineDock {...dockProps({ messages: [ASK] })} />);
    expect(screen.getByRole("log", { name: "Conversation with the AI" })).toBe(log);
    expect(log).toHaveTextContent(ASK.text);
  });

  it("FND-17: a log with something in it can take focus, so a keyboard user can scroll it", () => {
    const { rerender } = render(<RefineDock {...dockProps()} />);
    expect(screen.getByRole("log")).not.toHaveAttribute("tabindex");
    rerender(<RefineDock {...dockProps({ messages: [ASK] })} />);
    expect(screen.getByRole("log")).toHaveAttribute("tabindex", "0");
  });
});

describe("RefineDock, the conversation", () => {
  it("F4: the person's words and the AI's are both shown, and each says who spoke", () => {
    render(<RefineDock {...dockProps({ messages: [ASK, offer()] })} />);
    const log = screen.getByRole("log");
    expect(within(log).getByText(ASK.text)).toBeInTheDocument();
    expect(within(log).getByText(/Here is what I would change/)).toBeInTheDocument();
    expect(log).toHaveTextContent("You: Add a capability");
    expect(log).toHaveTextContent("The AI: Here is what I would change");
  });

  it("F4: a message is plain text: markup in it is shown as typed and never read as HTML", () => {
    const text = 'Rename it to <b>Bold</b> <img src="x" onerror="alert(1)"> now';
    render(<RefineDock {...dockProps({ messages: [{ ...ASK, text }] })} />);
    const log = screen.getByRole("log");
    expect(within(log).getByText(text)).toBeInTheDocument();
    expect(log.querySelector("b")).toBeNull();
    expect(log.querySelector("img")).toBeNull();
  });

  it("F4: a long message with no break in it is kept whole in the page", () => {
    const text = "x".repeat(400);
    render(<RefineDock {...dockProps({ messages: [{ ...ASK, text }] })} />);
    expect(screen.getByText(text)).toBeInTheDocument();
  });

  it("F4: the newest message is scrolled into view when one arrives", () => {
    const height = vi.spyOn(HTMLElement.prototype, "scrollHeight", "get").mockReturnValue(640);
    try {
      const { rerender } = render(<RefineDock {...dockProps({ messages: [ASK] })} />);
      const log = screen.getByRole("log");
      expect(log.scrollTop).toBe(640);
      log.scrollTop = 0;
      rerender(<RefineDock {...dockProps({ messages: [ASK, offer()] })} />);
      expect(log.scrollTop).toBe(640);
    } finally {
      height.mockRestore();
    }
  });
});

describe("RefineDock, suggestions", () => {
  it("F4: four suggestion pills are shown while the conversation is empty, and one fills the box", async () => {
    const onDraft = vi.fn();
    render(<RefineDock {...dockProps({ onDraft })} />);
    const group = screen.getByRole("group", { name: "Suggested requests" });
    const pills = within(group).getAllByRole("button");
    expect(pills.map((pill) => pill.textContent)).toEqual(SUGGESTIONS);
    await userEvent.setup().click(within(group).getByRole("button", { name: "Merge duplicates" }));
    expect(onDraft).toHaveBeenCalledWith("Merge duplicates");
    expect(screen.getByRole("textbox", { name: "Message to the AI" })).toHaveFocus();
  });

  it("F4: the pills go once the conversation has begun", () => {
    render(<RefineDock {...dockProps({ messages: [ASK] })} />);
    expect(screen.queryByRole("group", { name: "Suggested requests" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Merge duplicates" })).toBeNull();
  });
});

describe("RefineDock, sending", () => {
  it("F4: Enter sends and Shift+Enter starts a new line", async () => {
    const onSend = vi.fn();
    const user = userEvent.setup();
    render(<Typing overrides={{ onSend }} />);
    const box = screen.getByRole("textbox", { name: "Message to the AI" });
    await user.type(box, "first line");
    await user.keyboard("{Shift>}{Enter}{/Shift}");
    expect(onSend).not.toHaveBeenCalled();
    await user.type(box, "second line");
    expect(box).toHaveValue("first line\nsecond line");
    await user.keyboard("{Enter}");
    expect(onSend).toHaveBeenCalledTimes(1);
  });

  it("F4: Enter in an empty box sends nothing and adds no line", async () => {
    const onSend = vi.fn();
    const user = userEvent.setup();
    render(<Typing overrides={{ onSend }} />);
    const box = screen.getByRole("textbox", { name: "Message to the AI" });
    await user.click(box);
    await user.keyboard("{Enter}");
    await user.type(box, "   ");
    await user.keyboard("{Enter}");
    expect(onSend).not.toHaveBeenCalled();
    expect(box).toHaveValue("   ");
  });

  it("F4: Send is off while the box is empty or only spaces, and on once there are words", async () => {
    const onSend = vi.fn();
    const user = userEvent.setup();
    render(<Typing overrides={{ onSend }} />);
    const send = screen.getByRole("button", { name: "Send" });
    expect(send).toBeDisabled();
    await user.type(screen.getByRole("textbox", { name: "Message to the AI" }), "  ");
    expect(send).toBeDisabled();
    await user.type(screen.getByRole("textbox", { name: "Message to the AI" }), "split 1.2");
    expect(send).toBeEnabled();
    await user.click(send);
    expect(onSend).toHaveBeenCalledTimes(1);
  });

  it("AIS-11: while a request runs Send is off and Enter sends nothing, though the box can still be typed in", async () => {
    const onSend = vi.fn();
    const user = userEvent.setup();
    render(<Typing overrides={{ onSend, pending: { stage: null } }} />);
    const box = screen.getByRole("textbox", { name: "Message to the AI" });
    await user.type(box, "another change{Enter}");
    expect(box).toHaveValue("another change");
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    expect(onSend).not.toHaveBeenCalled();
  });

  it("F4: a refused send is said in an alert under the box, and the box is marked invalid", () => {
    const { rerender } = render(<RefineDock {...dockProps({ draft: "x" })} />);
    expect(screen.queryByRole("alert")).toBeNull();
    const box = screen.getByRole("textbox", { name: "Message to the AI" });
    expect(box).not.toHaveAttribute("aria-invalid");
    rerender(
      <RefineDock
        {...dockProps({ draft: "x", error: "That change is outside the chosen scope." })}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("That change is outside the chosen scope.");
    expect(box).toHaveAttribute("aria-invalid", "true");
    expect(box).toHaveAccessibleDescription(
      /That change is outside the chosen scope\..*Nothing changes until you apply a proposal\./,
    );
  });
});

describe("RefineDock, a request that is running or has failed", () => {
  it("AIS-11: Thinking… shows the stage in words and Cancel, and Cancel calls the handler", async () => {
    const onCancel = vi.fn();
    render(
      <RefineDock
        {...dockProps({
          messages: [ASK],
          pending: { stage: "Checking the proposal" },
          onCancel,
        })}
      />,
    );
    const log = screen.getByRole("log");
    expect(log).toHaveTextContent("Thinking…");
    expect(within(log).getByText("Checking the proposal")).toBeInTheDocument();
    await userEvent.setup().click(within(log).getByRole("button", { name: "Cancel" }));
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("AIS-11: before any stage is named it shows Thinking… and Cancel only", () => {
    render(<RefineDock {...dockProps({ messages: [ASK], pending: { stage: null } })} />);
    const log = screen.getByRole("log");
    expect(log).toHaveTextContent("Thinking…");
    expect(within(log).getByRole("button", { name: "Cancel" })).toBeInTheDocument();
    expect(screen.queryByText("Checking the proposal")).toBeNull();
  });

  it("AIS-11: with nothing running there is no Thinking… and no Cancel", () => {
    render(<RefineDock {...dockProps({ messages: [ASK] })} />);
    expect(screen.queryByText("Thinking…")).toBeNull();
    expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
  });

  it("AIS-13: a failed answer names what failed and what was kept, and Retry calls the handler", async () => {
    const onRetry = vi.fn();
    render(
      <RefineDock
        {...dockProps({
          messages: [ASK],
          failed: {
            message: "No reply within the configured time.",
            kept: "The map was not changed.",
            retryable: true,
          },
          onRetry,
        })}
      />,
    );
    const log = screen.getByRole("log");
    expect(
      within(log).getByText(
        "I could not answer that: No reply within the configured time. The map was not changed.",
      ),
    ).toBeInTheDocument();
    await userEvent.setup().click(within(log).getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("AIS-13: a failure a repeat may not fix still offers Retry, and says so", async () => {
    const onRetry = vi.fn();
    render(
      <RefineDock
        {...dockProps({
          failed: {
            message: "The API rejected the credentials.",
            kept: "The map was not changed.",
            retryable: false,
          },
          onRetry,
        })}
      />,
    );
    expect(screen.getByRole("log")).toHaveTextContent(
      "A repeat may fail the same way until the cause is fixed.",
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("AIS-13: a failure a repeat is likely to fix does not add the warning", () => {
    render(
      <RefineDock
        {...dockProps({
          failed: { message: "No reply.", kept: "Nothing was kept.", retryable: true },
        })}
      />,
    );
    expect(screen.getByRole("log")).not.toHaveTextContent("A repeat may fail");
  });
});

describe("RefineDock, proposals", () => {
  it("A5, AIS-18: a pending proposal shows what would change, with Apply and Discard, and no result word", () => {
    render(<RefineDock {...dockProps({ messages: [ASK, offer()] })} />);
    const card = screen.getByRole("group", { name: proposal().title });
    expect(card).toHaveTextContent(proposal().detail);
    expect(within(card).getByRole("button", { name: "Apply" })).toBeEnabled();
    expect(within(card).getByRole("button", { name: "Discard" })).toBeEnabled();
    expect(within(card).queryByText("Applied")).toBeNull();
    expect(within(card).queryByRole("button", { name: "Undo" })).toBeNull();
  });

  it("A5, AIS-18: Apply and Discard call their handlers with the id of the proposal", async () => {
    const onApply = vi.fn();
    const onDiscard = vi.fn();
    const user = userEvent.setup();
    render(
      <RefineDock
        {...dockProps({
          messages: [ASK, offer({ id: "prop-7" })],
          onApply,
          onDiscard,
        })}
      />,
    );
    await user.click(screen.getByRole("button", { name: "Apply" }));
    expect(onApply).toHaveBeenCalledExactlyOnceWith("prop-7");
    expect(onDiscard).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Discard" }));
    expect(onDiscard).toHaveBeenCalledExactlyOnceWith("prop-7");
  });

  it("A5: each button of a proposal is described by its title, so several proposals can be told apart", () => {
    const second = proposal({ id: "prop-2", title: 'Rename "Plan the work" to "Plan the job"' });
    render(
      <RefineDock
        {...dockProps({
          messages: [ASK, { ...offer(), proposals: [proposal(), second] }],
        })}
      />,
    );
    const apply = screen.getAllByRole("button", { name: "Apply" });
    expect(apply).toHaveLength(2);
    expect(apply[0]).toHaveAccessibleDescription(proposal().title);
    expect(apply[1]).toHaveAccessibleDescription(second.title);
  });

  it("A5: with two proposals, a button acts on the one it sits in", async () => {
    const onApply = vi.fn();
    const second = proposal({ id: "prop-2", title: 'Rename "Plan the work" to "Plan the job"' });
    render(
      <RefineDock
        {...dockProps({
          messages: [ASK, { ...offer(), proposals: [proposal(), second] }],
          onApply,
        })}
      />,
    );
    const card = screen.getByRole("group", { name: second.title });
    await userEvent.setup().click(within(card).getByRole("button", { name: "Apply" }));
    expect(onApply).toHaveBeenCalledExactlyOnceWith("prop-2");
  });

  it("A5, FND-17: an applied proposal says Applied in words and offers Undo, which calls its handler", async () => {
    const onUndo = vi.fn();
    render(
      <RefineDock
        {...dockProps({
          messages: [ASK, offer({ id: "prop-3", status: "applied" })],
          onUndo,
        })}
      />,
    );
    const card = screen.getByRole("group", { name: proposal().title });
    expect(within(card).getByText("Applied")).toBeInTheDocument();
    expect(within(card).queryByRole("button", { name: "Apply" })).toBeNull();
    expect(within(card).queryByRole("button", { name: "Discard" })).toBeNull();
    await userEvent.setup().click(within(card).getByRole("button", { name: "Undo" }));
    expect(onUndo).toHaveBeenCalledExactlyOnceWith("prop-3");
  });

  it("A5: an applied proposal that can no longer be undone offers no Undo", () => {
    render(
      <RefineDock
        {...dockProps({ messages: [ASK, offer({ status: "applied", canUndo: false })] })}
      />,
    );
    expect(screen.getByText("Applied")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Undo" })).toBeNull();
  });

  it("A5: a discarded proposal says Discarded, and an undone one says Undone, with no buttons", () => {
    const { rerender } = render(
      <RefineDock {...dockProps({ messages: [ASK, offer({ status: "discarded" })] })} />,
    );
    const card = screen.getByRole("group", { name: proposal().title });
    expect(within(card).getByText("Discarded")).toBeInTheDocument();
    expect(within(card).queryByRole("button")).toBeNull();
    rerender(<RefineDock {...dockProps({ messages: [ASK, offer({ status: "undone" })] })} />);
    expect(within(card).getByText("Undone")).toBeInTheDocument();
    expect(within(card).queryByText("Discarded")).toBeNull();
    expect(within(card).queryByRole("button")).toBeNull();
  });
});

describe("RefineDock, Apply and Undo switched off with a reason (A5, DIS-38)", () => {
  const REASON =
    "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it.";

  it("AIS-18: a pending proposal's Apply is disabled and described by the reason, said once; Discard still works", async () => {
    const onApply = vi.fn();
    const onDiscard = vi.fn();
    render(
      <RefineDock
        {...dockProps({
          messages: [ASK, offer({ id: "p-1" }), { ...offer({ id: "p-2" }), id: "m3" }],
          blockedReason: REASON,
          onApply,
          onDiscard,
        })}
      />,
    );
    expect(screen.getAllByText(REASON)).toHaveLength(1);
    const apply = screen.getAllByRole("button", { name: "Apply" });
    expect(apply).toHaveLength(2);
    for (const button of apply) {
      expect(button).toBeDisabled();
      expect(button).toHaveAccessibleDescription(expect.stringContaining(REASON));
    }
    const user = userEvent.setup();
    await user.click(apply[0] as HTMLElement);
    expect(onApply).not.toHaveBeenCalled();
    const discard = screen.getAllByRole("button", { name: "Discard" });
    expect(discard[0]).toBeEnabled();
    await user.click(discard[0] as HTMLElement);
    expect(onDiscard).toHaveBeenCalledExactlyOnceWith("p-1");
  });

  it("AIS-18: an applied proposal keeps an Undo that is disabled and says why, even when it could not be undone", async () => {
    const onUndo = vi.fn();
    render(
      <RefineDock
        {...dockProps({
          messages: [ASK, offer({ status: "applied", canUndo: false })],
          blockedReason: REASON,
          onUndo,
        })}
      />,
    );
    const undo = screen.getByRole("button", { name: "Undo" });
    expect(undo).toBeDisabled();
    expect(undo).toHaveAccessibleDescription(expect.stringContaining(REASON));
    await userEvent.setup().click(undo);
    expect(onUndo).not.toHaveBeenCalled();
  });

  it("A5: with nothing blocked, or with no proposal to act on, the reason is not shown", () => {
    const { rerender } = render(<RefineDock {...dockProps({ messages: [ASK, offer()] })} />);
    expect(screen.queryByText(REASON)).toBeNull();
    expect(screen.getByRole("button", { name: "Apply" })).toBeEnabled();
    rerender(<RefineDock {...dockProps({ messages: [ASK], blockedReason: REASON })} />);
    expect(screen.queryByText(REASON)).toBeNull();
    rerender(
      <RefineDock
        {...dockProps({ messages: [ASK, offer({ status: "discarded" })], blockedReason: REASON })}
      />,
    );
    expect(screen.queryByText(REASON)).toBeNull();
  });

  it("FND-17: the blocked state passes axe", async () => {
    const { container } = render(
      <RefineDock
        {...dockProps({
          messages: [ASK, offer(), { ...offer({ id: "p-2", status: "applied" }), id: "m3" }],
          blockedReason: REASON,
        })}
      />,
    );
    await expectNoAxeViolations(container);
  });
});

describe("RefineDock, focus", () => {
  function Toggling() {
    const [open, setOpen] = useState(false);
    return (
      <RefineDock
        {...dockProps({ open, onOpen: () => setOpen(true), onMinimize: () => setOpen(false) })}
      />
    );
  }

  it("FND-17: opening the panel puts the cursor in the box, and minimising puts focus back on the bar", async () => {
    const user = userEvent.setup();
    render(<Toggling />);
    await user.click(screen.getByRole("button", { name: /^Refine with AI, scope/ }));
    expect(screen.getByRole("textbox", { name: "Message to the AI" })).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Minimize chat" }));
    expect(screen.getByRole("button", { name: /^Refine with AI, scope/ })).toHaveFocus();
  });

  it("FND-17: a panel that is open when it first appears does not take focus from the screen", () => {
    render(<RefineDock {...dockProps()} />);
    expect(screen.getByRole("textbox", { name: "Message to the AI" })).not.toHaveFocus();
  });
});

describe("RefineDock, accessibility", () => {
  const states: [string, Partial<DockProps>][] = [
    ["closed", { open: false }],
    ["closed, with proposals to review", { open: false, pendingCount: 2 }],
    ["open and empty", {}],
    ["open with a node as scope", { canClearScope: true, scopeLabel: "1.1 Define the job" }],
    ["a pending proposal", { messages: [ASK, offer()], pendingCount: 1 }],
    ["thinking, with a stage", { messages: [ASK], pending: { stage: "Checking the proposal" } }],
    ["thinking, no stage", { messages: [ASK], pending: { stage: null } }],
    ["an applied proposal", { messages: [ASK, offer({ status: "applied" })] }],
    ["a discarded proposal", { messages: [ASK, offer({ status: "discarded" })] }],
    ["an undone proposal", { messages: [ASK, offer({ status: "undone" })] }],
    [
      "a failed answer",
      {
        messages: [ASK],
        failed: { message: "No reply.", kept: "Nothing was kept.", retryable: false },
      },
    ],
    ["a refused send", { draft: "x", error: "That change is outside the chosen scope." }],
  ];

  it.each(states)("FND-17, S-F8: %s passes axe", async (_name, overrides) => {
    const { container } = render(<RefineDock {...dockProps(overrides)} />);
    await expectNoAxeViolations(container);
  });
});

describe("RefineDock, the height of the conversation (user request)", () => {
  const handle = () => screen.getByRole("separator", { name: "Resize the chat" });
  const log = () => screen.getByRole("log", { name: "Conversation with the AI" });
  // jsdom has no stylesheet and a 768 px window: the usual height is 210 and the most 768 - 380.
  const USUAL = 210;
  const MOST = 388;
  const LEAST = 96;

  it("F4, FND-17: a separator with a grip sits at the top of the panel; the arrow keys move it, Home and End go to the ends, a double press resets", async () => {
    window.localStorage.clear();
    render(<RefineDock {...dockProps({ messages: [ASK, offer()] })} />);
    const user = userEvent.setup();
    expect(handle()).toHaveAttribute("aria-orientation", "horizontal");
    expect(handle()).toHaveAttribute("aria-valuenow", String(USUAL));
    expect(log().style.maxHeight).toBe("");
    handle().focus();
    await user.keyboard("{ArrowUp}");
    expect(handle()).toHaveAttribute("aria-valuenow", String(USUAL + 40));
    expect(log().style.maxHeight).toBe(`${USUAL + 40}px`);
    await user.keyboard("{End}");
    expect(handle()).toHaveAttribute("aria-valuenow", String(MOST));
    await user.keyboard("{ArrowUp}"); // no taller than the most
    expect(handle()).toHaveAttribute("aria-valuenow", String(MOST));
    await user.keyboard("{Home}");
    expect(handle()).toHaveAttribute("aria-valuenow", String(LEAST));
    await user.keyboard("{ArrowDown}"); // no shorter than the least
    expect(handle()).toHaveAttribute("aria-valuenow", String(LEAST));
    fireEvent.doubleClick(handle());
    expect(handle()).toHaveAttribute("aria-valuenow", String(USUAL));
    expect(log().style.maxHeight).toBe("");
    window.localStorage.clear();
  });

  it("F4: dragging the grip up makes the conversation taller, down shorter, and it follows the pointer smoothly", () => {
    window.localStorage.clear();
    render(<RefineDock {...dockProps({ messages: [ASK, offer()] })} />);
    const grip = handle();
    fireEvent.pointerDown(grip, { pointerId: 1, clientY: 400 });
    fireEvent.pointerMove(grip, { pointerId: 1, clientY: 330 }); // 70 px up
    expect(grip).toHaveAttribute("aria-valuenow", String(USUAL + 70));
    expect(log().style.maxHeight).toBe(`${USUAL + 70}px`);
    fireEvent.pointerMove(grip, { pointerId: 1, clientY: 430 }); // 30 px below the start
    expect(grip).toHaveAttribute("aria-valuenow", String(USUAL - 30));
    fireEvent.pointerMove(grip, { pointerId: 1, clientY: 900 }); // far down: no shorter than the least
    expect(grip).toHaveAttribute("aria-valuenow", String(LEAST));
    fireEvent.pointerUp(grip, { pointerId: 1 });
    fireEvent.pointerMove(grip, { pointerId: 1, clientY: 0 }); // after the drop, nothing follows
    expect(grip).toHaveAttribute("aria-valuenow", String(LEAST));
    window.localStorage.clear();
  });

  it("F4: the chosen height is kept for the next visit, and a browser that refuses storage still works", async () => {
    window.localStorage.clear();
    const first = render(<RefineDock {...dockProps()} />);
    handle().focus();
    await userEvent.setup().keyboard("{ArrowUp}");
    first.unmount();
    render(<RefineDock {...dockProps()} />);
    expect(handle()).toHaveAttribute("aria-valuenow", String(USUAL + 40));
    window.localStorage.clear();
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    handle().focus();
    await userEvent.setup().keyboard("{ArrowUp}");
    expect(handle()).toHaveAttribute("aria-valuenow", String(USUAL + 80));
    vi.restoreAllMocks();
  });

  it("FND-17: the separator passes axe", async () => {
    const { container } = render(<RefineDock {...dockProps({ messages: [ASK, offer()] })} />);
    await expectNoAxeViolations(container);
  });
});
