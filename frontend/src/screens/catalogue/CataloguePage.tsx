// The component catalogue (spec 01 FND-21, FND-23, story S-F8 scenario 2): every component in every
// state, on one page, so a reviewer can check them against the prototype and each other. A
// pattern that is not here needs an entry and Designer approval before a module uses it.
//
// Everything on this page is synthetic. The shell previews put a top bar, a rail and a panel on a
// page that already has them, so a landmark appears more than once here by construction; each is
// checked alone, as a whole page, in its own test.
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { Badge, Banner, Heading, Page, PageHeader, Panel, Stack, Text, cx } from "../../ui";
import { CATALOGUE_ENTRIES } from "./entries";
import styles from "./CataloguePage.module.css";

export function CataloguePage() {
  useDocumentTitle("Component catalogue");
  return (
    <Page>
      <PageHeader
        title="Component catalogue"
        description="Every component in every state. Review each against the approved prototype."
        badges={<Badge kind="illustrative" />}
      />
      <Banner variant="info" title="Synthetic content">
        Everything on this page is made up for the catalogue. It holds no BASF content and no
        recorded value.
      </Banner>
      <nav aria-label="Components" className={styles.contents}>
        <Heading level={2}>Components</Heading>
        <ul className={styles.links}>
          {CATALOGUE_ENTRIES.map((entry) => (
            <li key={entry.id}>
              <a href={`#catalogue-${entry.id}`}>{entry.title}</a>
            </li>
          ))}
        </ul>
      </nav>
      {CATALOGUE_ENTRIES.map((entry) => (
        <div key={entry.id} id={`catalogue-${entry.id}`}>
          <Panel title={entry.title}>
            <Text tone="muted">{entry.description}</Text>
            <Stack gap="5">
              {entry.states.map((state) => (
                <Stack key={state.name} gap="2">
                  <Heading level={3}>{state.name}</Heading>
                  <div className={cx(styles.sample, state.tall && styles.tall)}>
                    {state.render()}
                  </div>
                </Stack>
              ))}
            </Stack>
          </Panel>
        </div>
      ))}
    </Page>
  );
}
