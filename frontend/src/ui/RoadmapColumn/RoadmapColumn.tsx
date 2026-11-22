import type { ReactNode } from "react";
import { Chip } from "../Chip/Chip";
import { Heading } from "../Heading/Heading";
import styles from "./RoadmapColumn.module.css";

export interface RoadmapCardItem {
  id: string;
  title: string;
  /** Only what is recorded: the disposition and, where one is recorded, the question. */
  text: string;
}

interface RoadmapColumnProps {
  title: string;
  /** What the column means, under its title. */
  sub: string;
  cards: readonly RoadmapCardItem[];
  /** Said when the column holds no card. */
  empty: ReactNode;
  /** The chip on every card. The roadmap is a preview, so the cards say so. */
  cardChip: string;
}

/**
 * One column of the Deliver page's Now, Next and Later board (the prototype's `bcol` and `fcard`): a
 * grey column with its title, what it means, and dashed white cards, each with a title, one line and
 * a chip that says the card is illustrative. A column with no card says so.
 */
export function RoadmapColumn({ title, sub, cards, empty, cardChip }: RoadmapColumnProps) {
  return (
    <section className={styles.column} aria-label={title}>
      <Heading level={2}>{title}</Heading>
      <span className={styles.sub}>{sub}</span>
      {cards.length === 0 ? (
        <div className={styles.empty}>{empty}</div>
      ) : (
        <ul className={styles.cards}>
          {cards.map((card) => (
            <li key={card.id} className={styles.card}>
              <strong>{card.title}</strong>
              <span className={styles.text}>{card.text}</span>
              <Chip variant="neutral">{cardChip}</Chip>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
