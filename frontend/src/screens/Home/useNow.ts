import { useEffect, useState } from "react";

/** The current time, taken again every `everyMs`, so "Updated 2 minutes ago" does not go stale. */
export function useNow(everyMs = 60_000): Date {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), everyMs);
    return () => clearInterval(timer);
  }, [everyMs]);
  return now;
}
