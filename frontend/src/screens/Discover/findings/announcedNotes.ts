// A note that explains why a kind of item is missing (for example "Roles, rules and RACI were not
// extracted") is said once as a toast and not brought back, however it left: dismissed, or gone by
// itself after ten seconds. "Once" is remembered in this browser for the initiative (a per-viewer
// convenience), and in memory where the browser keeps nothing, so the screen never repeats it.
const announcedInMemory = new Set<string>();

function keyOf(initiativeId: string, note: string): string {
  return `blueprint-studio.announced-note.${initiativeId}.${note}`;
}

export function wasAnnounced(initiativeId: string, note: string): boolean {
  const key = keyOf(initiativeId, note);
  if (announcedInMemory.has(key)) return true;
  try {
    return window.localStorage.getItem(key) === "1";
  } catch {
    return false;
  }
}

export function markAnnounced(initiativeId: string, note: string): void {
  const key = keyOf(initiativeId, note);
  announcedInMemory.add(key);
  try {
    window.localStorage.setItem(key, "1");
  } catch {
    // The browser keeps nothing here; the in-memory record still holds for this page load.
  }
}

/** Forget what was announced in this page load (the browser's record is the caller's to clear).
 * For tests, so one test's toast does not decide the next. */
export function forgetAnnouncedInMemory(): void {
  announcedInMemory.clear();
}

/** The notes of the list that have not been announced yet. */
export function unannounced(initiativeId: string, notes: readonly string[]): string[] {
  return notes.filter((note) => !wasAnnounced(initiativeId, note));
}
