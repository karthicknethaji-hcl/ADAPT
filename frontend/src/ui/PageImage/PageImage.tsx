import { useState } from "react";
import { Text } from "../Text/Text";
import styles from "./PageImage.module.css";

interface PageImageProps {
  /** The address of the page as an image (drawn from the stored file by the backend). */
  src: string;
  /** What the page is, for example "Page 24 of S1". The picture itself is read by the person. */
  alt: string;
}

/**
 * The real image of a source page (AIS-17), where the prototype draws a dashed placeholder. It says
 * so when the image is still loading and when it could not be shown, so a missing image is never an
 * empty box. A page is only ever drawn from the stored file.
 */
export function PageImage({ src, alt }: PageImageProps) {
  const [state, setState] = useState<"loading" | "shown" | "failed">("loading");
  if (state === "failed") {
    return (
      <div className={styles.failed}>
        <Text tone="muted">The page image could not be shown. {alt}.</Text>
      </div>
    );
  }
  return (
    <div className={styles.frame}>
      {state === "loading" ? (
        <Text tone="muted" small>
          Loading the page image…
        </Text>
      ) : null}
      <img
        className={state === "shown" ? styles.image : styles.pending}
        src={src}
        alt={alt}
        onLoad={() => setState("shown")}
        onError={() => setState("failed")}
      />
    </div>
  );
}
