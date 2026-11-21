import type { ReactNode } from "react";

interface WeightedProps {
  /** How much of the row it takes compared with its siblings: a count, not a size. */
  weight: number;
  className?: string;
  children?: ReactNode;
}

/** A child of a flex row that takes a share of it. The share is a number, never a length, so the
 * only inline style in the product stays here with the other layout components (FND-24). */
export function Weighted({ weight, className, children }: WeightedProps) {
  return (
    <div className={className} style={{ flexGrow: weight }}>
      {children}
    </div>
  );
}
