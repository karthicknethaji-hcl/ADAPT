// The tab a screen opens on: the one named by ?tab= in the address, else the first. Deliverables'
// Open goes to the tab that shows a deliverable (spec 07 DLV-08), and a screen that has tabs reads
// this once, as its first state. An unknown name is ignored; it never opens a tab that is not there.
import { useSearchParams } from "react-router";

export function useInitialTab(tabs: readonly { id: string }[]): string {
  const [params] = useSearchParams();
  const wanted = params.get("tab");
  return (tabs.find((tab) => tab.id === wanted) ?? tabs[0])?.id ?? "";
}
