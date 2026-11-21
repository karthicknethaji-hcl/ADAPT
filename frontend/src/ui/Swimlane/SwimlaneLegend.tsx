import type { ReactNode } from "react";
import { Text } from "../Text/Text";

interface SwimlaneLegendProps {
  /** How many flows that go back to an earlier stage the map draws, and how many it lists. */
  backwardDrawn: number;
  backwardListed: number;
  drawBackward: boolean;
  /** Sentences before the three kinds of arrow, for example which variant is shown. */
  lead?: ReactNode;
  /** More sentences for the screen, for example how to connect steps. */
  children?: ReactNode;
}

/** The sentence that counts the flows that go back, for the legend and for tests. */
export function backwardSentence(drawn: number, listed: number, drawBackward: boolean): string {
  if (listed === 0) return "No flow goes back to an earlier stage.";
  if (drawBackward) return `${drawn} of ${listed} are drawn.`;
  return listed === 1
    ? "1 flow goes back to an earlier stage. It is not drawn and is listed in Details."
    : `${listed} flows go back to an earlier stage. They are not drawn and are listed in Details.`;
}

/**
 * The legend under the swimlane. It names the three kinds of arrow in words, so no kind rests on
 * colour: a solid line with a filled head is a flow the sources give, a dashed line with a filled
 * head is a flow a person added, a dotted line with a hollow head goes back to an earlier stage.
 */
export function SwimlaneLegend({
  backwardDrawn,
  backwardListed,
  drawBackward,
  lead,
  children,
}: SwimlaneLegendProps) {
  return (
    <Text small>
      {lead ? <>{lead} </> : null}
      Solid blue arrows with a filled head follow the order the sources give. Dashed purple arrows
      with a filled head are flows you added. Dotted arrows with a hollow head go back to an earlier
      stage. {backwardSentence(backwardDrawn, backwardListed, drawBackward)}
      {children ? <> {children}</> : null}
    </Text>
  );
}
