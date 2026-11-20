import { useEffect } from "react";

const PRODUCT = "Blueprint Studio";

/** Name the page in the browser tab and for a screen reader, for example "Initiatives". */
export function useDocumentTitle(title: string): void {
  useEffect(() => {
    document.title = `${title} - ${PRODUCT}`;
  }, [title]);
}
