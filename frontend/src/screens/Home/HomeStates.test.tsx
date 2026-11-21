// Home's states (spec 03 section 5.4; spec 10 section 5.5; spec 01 FND-13): waiting, failing, the
// reference data loading with named steps, a file that is missing, and folders that cannot be read.
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, type InitiativesResponse } from "../../api/client";
import { POLL_MS, SLOW_MS } from "../../initiatives/InitiativesProvider";
import { expectNoAxeViolations } from "../../test/axe";
import { homeEntry, referenceEntry, response } from "../../test/fixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

const never = () => new Promise<InitiativesResponse>(() => undefined);

describe("waiting (spec 03 section 5.4: Loading)", () => {
  it("shows the page header at once and says it is waiting only after 400 ms", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    stubBackend(never);
    renderApp();
    expect(screen.getByRole("heading", { level: 1, name: "Initiatives" })).toBeInTheDocument();
    expect(screen.queryByText("Loading initiatives")).toBeNull();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(SLOW_MS + 50);
    });
    expect(screen.getByText("Loading initiatives")).toBeInTheDocument();
    // a banner that is not an error is announced politely, as a status
    expect(screen.getByText("Loading initiatives").closest('[role="status"]')).not.toBeNull();
  });

  it("shows no count and no card while it waits, so a blank is never mistaken for none", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    stubBackend(never);
    renderApp();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(SLOW_MS + 50);
    });
    expect(screen.queryByText("Not recorded")).toBeNull();
    expect(screen.queryByRole("list", { name: "Initiatives" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "No Initiatives Yet" })).toBeNull();
  });
});

describe("failing (spec 03 section 5.4: Error)", () => {
  it("says what failed and offers Retry; Retry loads again", async () => {
    const answers = [
      () =>
        Promise.reject(
          new ApiError("The backend could not be reached, so nothing was loaded.", null),
        ),
      () => Promise.resolve(response([homeEntry({ name: "Bravo" })])),
    ];
    const spies = stubBackend(() => {
      const next = answers.shift();
      return next ? next() : never();
    });
    renderApp();
    expect(await screen.findByText("The initiatives could not be loaded")).toBeInTheDocument();
    expect(screen.getByText(/could not be reached/)).toBeInTheDocument();
    expect(screen.getByRole("alert")).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByRole("button", { name: "Bravo" })).toBeInTheDocument();
    expect(spies.getInitiatives).toHaveBeenCalledTimes(2);
    expect(screen.queryByText("The initiatives could not be loaded")).toBeNull();
  });

  it("a data folder that cannot be read is said with its path and a Retry", async () => {
    stubBackend(() =>
      Promise.reject(
        new ApiError(
          "The backend refused the request (HTTP 503). Home could not read the data folder. The data folder initiatives could not be read: not a folder. Retry once fixed.",
          503,
        ),
      ),
    );
    renderApp();
    expect(await screen.findByText(/could not read the data folder/)).toBeInTheDocument();
    expect(screen.getByText(/initiatives could not be read/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });

  it("an error page passes axe as a whole page", async () => {
    stubBackend(() => Promise.reject(new ApiError("The backend could not be reached.", null)));
    const { container } = renderApp();
    await screen.findByText("The initiatives could not be loaded");
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

describe("the reference data (spec 10 section 5.5)", () => {
  it("while it loads, Home names the step and keeps asking until it is done", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const answers = [
      response([], {
        reference: {
          state: "loading",
          step: "Reading the data blocks",
          steps_done: 1,
          steps_total: 7,
        },
      }),
      response([referenceEntry()], { reference: { state: "loaded" } }),
    ];
    const spies = stubBackend(() =>
      Promise.resolve(answers.shift() ?? response([referenceEntry()])),
    );
    renderApp();
    expect(await screen.findByText("Loading the SWIFT PTW reference data")).toBeInTheDocument();
    expect(screen.getByText("Step 2 of 7: Reading the data blocks.")).toBeInTheDocument();
    expect(spies.getInitiatives).toHaveBeenCalledTimes(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(POLL_MS + 50);
    });
    const list = await screen.findByRole("list", { name: "Initiatives" });
    expect(within(list).getByRole("button", { name: "SWIFT PTW" })).toBeInTheDocument();
    expect(screen.queryByText("Loading the SWIFT PTW reference data")).toBeNull();
    expect(spies.getInitiatives).toHaveBeenCalledTimes(2);
    // it stops asking once the load is done
    await act(async () => {
      await vi.advanceTimersByTimeAsync(POLL_MS * 5);
    });
    expect(spies.getInitiatives).toHaveBeenCalledTimes(2);
  });

  it("HOM-10: a list that was already on its way does not undo a rename made meanwhile", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const alpha = homeEntry({ id: "ini-00000002", name: "Alpha", industry: "Insurance" });
    let release: (answer: InitiativesResponse) => void = () => undefined;
    const late = new Promise<InitiativesResponse>((resolve) => {
      release = resolve;
    });
    const answers = [
      () => Promise.resolve(response([alpha], { reference: { state: "loading" } })),
      () => late,
    ];
    const spies = stubBackend(() =>
      (answers.shift() ?? (() => Promise.resolve(response([alpha, referenceEntry()]))))(),
    );
    spies.renameInitiative.mockResolvedValue({ ...alpha, name: "Alpha two" });
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(POLL_MS + 50);
    });
    expect(spies.getInitiatives).toHaveBeenCalledTimes(2); // the second answer is still on its way
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    await user.click(screen.getByRole("button", { name: "Actions for Alpha" }));
    await user.click(screen.getByRole("menuitem", { name: "Rename" }));
    const box = screen.getByRole("textbox", { name: "Rename Initiative" });
    await user.clear(box);
    await user.type(box, "Alpha two");
    await user.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByRole("button", { name: "Alpha two" });
    // now the old answer arrives, from before the rename, saying the load is finished
    await act(async () => {
      release(response([alpha, referenceEntry()], { reference: { state: "loaded" } }));
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(screen.getByRole("button", { name: "Alpha two" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Alpha" })).toBeNull();
  });

  it("a load that starts without a step yet says it is starting", async () => {
    stubBackend(response([], { reference: { state: "loading" } }));
    renderApp();
    expect(await screen.findByText("Starting.")).toBeInTheDocument();
  });

  it("a load another start is running is said, and Home keeps asking", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const spies = stubBackend(response([], { reference: { state: "busy" } }));
    renderApp();
    expect(await screen.findByText("The reference data is loading")).toBeInTheDocument();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(POLL_MS + 50);
    });
    await waitFor(() => expect(spies.getInitiatives.mock.calls.length).toBeGreaterThan(1));
  });

  it("a missing file is named with where to place it, beside the empty state", async () => {
    stubBackend(
      response([], {
        reference: {
          state: "file_missing",
          message:
            "The reference file WS1_AsIsProcessMap_RoleMatrix.html was not found. Place it in the demo data folder and restart the app.",
        },
      }),
    );
    renderApp();
    expect(await screen.findByText("The reference file was not found")).toBeInTheDocument();
    expect(
      screen.getByText(/Place it in the demo data folder and restart the app/),
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "No Initiatives Yet" })).toBeInTheDocument();
  });

  it("a changed file says nothing was created, in an alert", async () => {
    stubBackend(
      response([], {
        reference: {
          state: "failed",
          message: "The reference file is not the recorded one, so nothing was loaded.",
        },
      }),
    );
    renderApp();
    expect(await screen.findByText("The reference data could not be loaded")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("so nothing was loaded");
  });

  it("an incomplete load is said on the initiative's card, not twice", async () => {
    stubBackend(
      response(
        [
          referenceEntry({
            load: { state: "incomplete", problems: ["source_files: expected 8, found 7"] },
          }),
        ],
        { reference: { state: "incomplete" } },
      ),
    );
    renderApp();
    expect(await screen.findAllByText("Could not be fully loaded")).toHaveLength(1);
    expect(screen.getByText("source_files: expected 8, found 7")).toBeInTheDocument();
  });

  it("a loaded or idle reference shows no banner", async () => {
    stubBackend(response([homeEntry()], { reference: { state: "loaded" } }));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    expect(screen.queryByText(/reference/i, { selector: "strong" })).toBeNull();
  });
});

describe("a folder that cannot be read (spec 03 section 5.4: Partial)", () => {
  it("is named with its folder, file and reason, and the other initiatives still load", async () => {
    stubBackend(
      response([homeEntry({ name: "Bravo" })], {
        unreadable: [
          {
            folder: "ini-0000ffff",
            path: "initiatives/ini-0000ffff/initiative.json",
            reason: "the file is not valid JSON (line 1)",
          },
        ],
      }),
    );
    renderApp();
    expect(await screen.findByRole("button", { name: "Bravo" })).toBeInTheDocument();
    expect(screen.getByText("Could not be read")).toBeInTheDocument();
    expect(
      screen.getByText(
        /ini-0000ffff: initiatives\/ini-0000ffff\/initiative\.json \(the file is not valid JSON/,
      ),
    ).toBeInTheDocument();
  });

  it("with only an unreadable folder Home still shows the empty state for the readable ones", async () => {
    stubBackend(
      response([], {
        unreadable: [
          { folder: "ini-0000ffff", path: "initiatives/ini-0000ffff", reason: "missing" },
        ],
      }),
    );
    renderApp();
    expect(await screen.findByText("Could not be read")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "No Initiatives Yet" })).toBeInTheDocument();
  });
});
