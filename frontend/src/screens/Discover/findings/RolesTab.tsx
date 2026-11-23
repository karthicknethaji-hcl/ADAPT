// The Roles and RACI tab of the findings screen (spec 05 DIS-20 to DIS-30, DIS-43, DIS-44; the
// prototype's `pcard`): a card with three views (Matrix, Roles, Rules and Conflicts), a search box,
// and in the Matrix Stated Only, Needs Review and Review Next. Everything shown is read from the
// backend; a change is sent through it and the tab reads again. A selected cell, step, role, rule or
// conflict opens its Details in the right-hand panel. Until roles exist the tab shows the extraction
// panel (M6b). Refine on this tab is M6c.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  getRoles,
  sendRulesToRequirements,
  setItemQuestion,
  type CellOut,
  type RoleOut,
  type RolesState,
} from "../../../api/discoverFindings";
import type { DiscoverState } from "../../../api/discover";
import { DetailsContent, useSidePanel } from "../../../shell";
import {
  AccountableBar,
  Banner,
  Button,
  Chip,
  ConfirmDialog,
  DataTable,
  Field,
  FilterBar,
  Heading,
  LinkButton,
  NOT_RECORDED,
  OpenItemRow,
  RaciLetter,
  RaciMatrix,
  RowButton,
  SegmentedControl,
  SelectionBar,
  StepBadge,
  Text,
  TextInput,
  useToast,
  type Column,
  type MatrixRowSpec,
  type StepBadgeSpec,
} from "../../../ui";
import { frozenReason } from "../processMapModel";
import { AcceptShown } from "./AcceptShown";
import { ExtractPanel } from "./ExtractPanel";
import { MarkReviewed } from "./MarkReviewed";
import type { RefineScopeChoice } from "./FindingsRefineDock";
import styles from "./Findings.module.css";
import { RaciKey } from "./RaciKey";
import {
  ConflictPanel,
  CellPanel,
  RolePanel,
  RowPanel,
  RulePanel,
  type RolesSelection,
} from "./RolesDetails";
import {
  ALL_MUST_HAVE,
  ALL_TYPES,
  cellWords,
  hasMoreThanOnePermitType,
  nextRow,
  noMatch,
  reviewOrder,
  ROLES_VIEWS,
  rolesShown,
  rowsShown,
  rulesShown,
  type RolesView,
} from "./rolesModel";
import { reasonOf, useLoaded } from "./useLoaded";

interface RolesTabProps {
  state: DiscoverState;
  /** Whether this tab is the one on screen. Its Details panel is closed while it is away. */
  active: boolean;
  onShowStep: (stepId: string) => void;
  onOpenItem: (itemId: string) => void;
  /** What is selected, as Refine's scope (a row, a role or a rule), or null for nothing. */
  onScopeChange?: (scope: RefineScopeChoice | null) => void;
  /** Changes when something outside the tab changed what it shows (a Refine proposal applied). */
  refreshKey?: number;
  /** Whether there are roles, rules and RACI to refine: the Refine bar is offered only then. */
  onExtractedChange?: (extracted: boolean) => void;
}

export function RolesTab({
  state,
  active,
  onShowStep,
  onOpenItem,
  onScopeChange,
  refreshKey = 0,
  onExtractedChange,
}: RolesTabProps) {
  const { load, reload, retry } = useLoaded(
    (signal) => getRoles(state.initiative_id, signal),
    state.initiative_id,
    "The roles could not be loaded.",
  );
  const onExtracted = useCallback(() => void reload(), [reload]);
  const extracted = load.status === "ready" && load.value.extracted;
  useEffect(() => {
    onExtractedChange?.(extracted);
    return () => onExtractedChange?.(false);
  }, [extracted, onExtractedChange]);
  const seen = useRef(refreshKey);
  useEffect(() => {
    if (seen.current === refreshKey) return;
    seen.current = refreshKey;
    void reload();
  }, [refreshKey, reload]);
  if (load.status === "loading") return <Text>Loading roles and RACI.</Text>;
  if (load.status === "error") {
    return (
      <Banner
        variant="error"
        title="Roles and RACI could not be loaded"
        action={<Button onClick={retry}>Retry</Button>}
      >
        {load.message}
      </Banner>
    );
  }
  if (!load.value.extracted) {
    return <ExtractPanel initiativeId={state.initiative_id} onExtracted={onExtracted} />;
  }
  return (
    <RolesBody
      state={state}
      roles={load.value}
      active={active}
      reload={reload}
      onShowStep={onShowStep}
      onOpenItem={onOpenItem}
      onScopeChange={onScopeChange}
    />
  );
}

interface BodyProps extends Omit<RolesTabProps, "state"> {
  state: DiscoverState;
  roles: RolesState;
  reload: () => Promise<void>;
}

/** Reviewed is green; waiting, edited or rejected is amber; not reviewed is plain. */
const reviewVariant = (label: string): "green" | "amber" | "neutral" =>
  label === "Reviewed" ? "green" : label === "Not Reviewed" ? "neutral" : "amber";

const mustHaveOptions = (roles: RolesState) => [
  { value: ALL_MUST_HAVE, label: "All Must-Have values" },
  ...[...new Set(roles.rules.map((rule) => rule.must_have ?? NOT_RECORDED))].sort().map((word) => ({
    value: word,
    label: `Must-Have: ${word}`,
  })),
];

function RolesBody({
  state,
  roles,
  active,
  reload,
  onShowStep,
  onOpenItem,
  onScopeChange,
}: BodyProps) {
  const initiativeId = state.initiative_id;
  const toast = useToast();
  const side = useSidePanel();
  const locked = state.phase.approved ? frozenReason(state.approval.version) : undefined;

  const [view, setView] = useState<RolesView>("matrix");
  const [query, setQuery] = useState("");
  const [statedOnly, setStatedOnly] = useState(false);
  const [onlyReview, setOnlyReview] = useState(false);
  const [selection, setSelection] = useState<RolesSelection | null>(null);
  const [reveal, setReveal] = useState<{ rowId: string } | null>(null);
  const [ruleType, setRuleType] = useState(ALL_TYPES);
  const [mustHave, setMustHave] = useState(ALL_MUST_HAVE);
  const [problem, setProblem] = useState<string | null>(null);
  // Rules ticked to send to Requirements together. Ticks survive a change of filter; a rule that has
  // been sent is never ticked.
  const [picked, setPicked] = useState<ReadonlySet<string>>(new Set());
  const [confirming, setConfirming] = useState(false);
  const [sending, setSending] = useState(false);
  // Roles ticked for Mark as Reviewed (BRV-11). Ticks survive a change of filter.
  const [pickedRoles, setPickedRoles] = useState<ReadonlySet<string>>(new Set());

  // Looked up by id from maps built once per read. The matrix asks for each of its ~2,700 cells by
  // row and role; a search through the rows and the roles for each one made a select take a second
  // at the size of the reference data (M9 scale record). The words and the cells are unchanged.
  const roleNames = useMemo(
    () => new Map(roles.roles.map((role) => [role.id, role.name] as const)),
    [roles.roles],
  );
  const roleName = (id: string): string => roleNames.get(id) ?? id;
  const cellAt = useMemo(() => {
    const byKey = new Map<string, CellOut>();
    for (const row of roles.rows) {
      for (const cell of row.cells) byKey.set(`${row.id}|${cell.role_id}`, cell);
    }
    return (rowId: string, roleId: string): CellOut | null =>
      byKey.get(`${rowId}|${roleId}`) ?? null;
  }, [roles.rows]);
  const matrixRoles = useMemo(
    () => roles.roles.map((role) => ({ id: role.id, name: role.name, tier: role.tier })),
    [roles.roles],
  );
  const order = useMemo(() => reviewOrder(roles.rows), [roles.rows]);
  // Refine's scope follows the selection: a row (or a cell of it), a role, a rule; else everything.
  const scopeChoice = useMemo((): RefineScopeChoice | null => {
    if (!active || selection === null) return null;
    if (selection.kind === "row" || selection.kind === "cell") {
      return { id: selection.rowId, label: selection.rowId };
    }
    if (selection.kind === "role") {
      const role = roles.roles.find((r) => r.id === selection.id);
      return { id: selection.id, label: role?.name ?? selection.id };
    }
    if (selection.kind === "rule") return { id: selection.id, label: selection.id };
    return null;
  }, [active, selection, roles.roles]);
  const scopeId = scopeChoice?.id ?? null;
  const scopeLabel = scopeChoice?.label ?? null;
  useEffect(() => {
    onScopeChange?.(scopeId === null ? null : { id: scopeId, label: scopeLabel ?? scopeId });
    return () => onScopeChange?.(null);
  }, [scopeId, scopeLabel, onScopeChange]);
  const chosenRow =
    selection?.kind === "row" || selection?.kind === "cell" ? selection.rowId : null;

  // --- the right-hand panel -------------------------------------------------------------------

  const openDetails = side?.openDetails;
  const closeDetails = side?.closeDetails;
  const panel = side?.panel;
  const heading = useMemo((): { chip?: string; heading: string } | null => {
    if (selection === null) return null;
    if (selection.kind === "cell") {
      const row = roles.rows.find((r) => r.id === selection.rowId);
      return row ? { chip: row.id, heading: `${roleName(selection.roleId)}, ${row.label}` } : null;
    }
    if (selection.kind === "row") {
      const row = roles.rows.find((r) => r.id === selection.rowId);
      return row ? { chip: row.id, heading: row.label } : null;
    }
    if (selection.kind === "role") {
      const role = roles.roles.find((r) => r.id === selection.id);
      return role ? { chip: role.id, heading: role.name } : null;
    }
    if (selection.kind === "rule") {
      const rule = roles.rules.find((r) => r.id === selection.id);
      return rule ? { chip: rule.id, heading: rule.rule_type } : null;
    }
    const conflict = roles.conflicts.find((c) => c.id === selection.id);
    return conflict ? { chip: conflict.id, heading: conflict.topic } : null;
    // roleName reads roles.roles, which is already a dependency through `roles`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selection, roles]);
  useEffect(() => {
    if (active && heading !== null) openDetails?.(heading);
  }, [active, heading, openDetails]);
  useEffect(() => {
    if (!active) closeDetails?.();
  }, [active, closeDetails]);
  // Closing the panel puts the selection away, so nothing stays marked with nothing beside it.
  const wasOpen = useRef(false);
  useEffect(() => {
    if (!active) {
      wasOpen.current = false;
      return;
    }
    if (panel === "details") wasOpen.current = true;
    else if (panel === "closed" && wasOpen.current) {
      wasOpen.current = false;
      setSelection(null);
    }
  }, [active, panel]);

  const choose = (next: RolesSelection) => {
    setSelection(next);
    if (next.kind === "role" || next.kind === "rule")
      setView(next.kind === "role" ? view : "rules");
  };
  const changeView = (next: RolesView) => {
    setView(next);
    setSelection(null);
    closeDetails?.();
  };
  const reviewNext = () => {
    const target = nextRow(order, chosenRow);
    if (target === null) return;
    setView("matrix");
    setSelection({ kind: "row", rowId: target });
    setReveal({ rowId: target });
  };

  const changed = async () => {
    await reload();
  };
  const toggleQuestion = async (itemId: string, included: boolean) => {
    setProblem(null);
    try {
      await setItemQuestion(initiativeId, itemId, included);
      await reload();
      toast.show({
        message: included
          ? `${itemId} added to the workshop questions.`
          : `${itemId} taken out of the workshop questions.`,
      });
    } catch (failure: unknown) {
      setProblem(reasonOf(failure, "Nothing was changed."));
    }
  };

  // --- the matrix -----------------------------------------------------------------------------

  const shownRows = useMemo(() => rowsShown(roles.rows, query), [roles.rows, query]);
  // Accept All Shown acts on the rows the person sees: the search is applied, and with Needs Review
  // on only the rows that need review (the others are dimmed).
  const acceptRowIds = useMemo(
    () => shownRows.filter((row) => !onlyReview || row.needs_review).map((row) => row.id),
    [shownRows, onlyReview],
  );
  const matrixRows: MatrixRowSpec[] = shownRows.map((row) => {
    const badges: StepBadgeSpec[] = row.flags.map((flag) =>
      flag === "No A"
        ? { kind: "no-a" }
        : flag === "Joint A"
          ? { kind: "joint-a" }
          : { kind: "no-role" },
    );
    if (row.needs_review && row.flags.length === 0) badges.push({ kind: "review" });
    return {
      id: row.id,
      label: row.label,
      foot: row.foot,
      permit: row.variant,
      badges: badges.map((badge) => <StepBadge key={badge.kind} badge={badge} />),
      dimmed: onlyReview && !row.needs_review,
    };
  });

  const panelProps = {
    initiativeId,
    state: roles,
    locked,
    onSelect: choose,
    onChanged: changed,
    onShowStep,
  };

  const roleColumns: Column<RoleOut>[] = [
    {
      key: "role",
      header: "Role",
      rowHeader: true,
      render: (role) => (
        <span className={styles.inline}>
          <strong>{role.name}</strong>
          <Text as="span" small>
            {role.id}
          </Text>
        </span>
      ),
    },
    { key: "tier", header: "Tier", fit: true, render: (role) => role.tier ?? NOT_RECORDED },
    {
      key: "letters",
      header: "RACI Letters",
      fit: true,
      render: (role) =>
        `R ${role.counts.r}, A ${role.counts.a}, C ${role.counts.c}, I ${role.counts.i}`,
    },
    {
      key: "resp",
      header: "Responsibilities",
      fit: true,
      render: (role) => role.responsibilities,
    },
    { key: "rules", header: "Rules", fit: true, render: (role) => role.rules },
    {
      key: "status",
      header: "Status",
      fit: true,
      render: (role) => (
        <Chip
          variant={
            role.status_kind === "framed_found"
              ? "green"
              : role.status_kind === "documents"
                ? "blue"
                : "neutral"
          }
        >
          {role.status}
        </Chip>
      ),
    },
    {
      key: "review",
      header: "Review",
      fit: true,
      render: (role) => <Chip variant={reviewVariant(role.review_label)}>{role.review_label}</Chip>,
    },
  ];

  const filteredRoles = rolesShown(roles.roles, query);
  /** A role can be ticked when marking it, or taking the mark back, would do something. */
  const tickable = (role: RoleOut) => role.can_review || role.can_reset_review;
  const tickableRoles = filteredRoles.filter(tickable);
  const shownRoleIds = new Set(filteredRoles.map((role) => role.id));
  const tickedRoles = roles.roles.filter((role) => pickedRoles.has(role.id));
  const hiddenTickedRoles = tickedRoles.filter((role) => !shownRoleIds.has(role.id)).length;
  const tickRole = (roleId: string, checked: boolean) =>
    setPickedRoles((current) => {
      const next = new Set(current);
      if (checked) next.add(roleId);
      else next.delete(roleId);
      return next;
    });
  const tickAllRoles = (checked: boolean) =>
    setPickedRoles((current) => {
      const next = new Set(current);
      for (const role of tickableRoles) {
        if (checked) next.add(role.id);
        else next.delete(role.id);
      }
      return next;
    });

  const filteredRules = rulesShown(roles.rules, query, { type: ruleType, mustHave });
  const ruleFiltersOn = ruleType !== ALL_TYPES || mustHave !== ALL_MUST_HAVE;
  // Every ticked rule, in table order, whether or not the filters show it now: Mark as Reviewed acts
  // on these (BRV-15). What would be SENT is those that have not been sent. A rule sent meanwhile
  // (from its Details) drops out of that, so the count, the confirm and the request always agree.
  const ticked = roles.rules.filter((rule) => picked.has(rule.id));
  const chosen = ticked.filter((rule) => rule.requirement_id === null);
  const shownIds = new Set(filteredRules.map((rule) => rule.id));
  const hiddenChosen = chosen.filter((rule) => !shownIds.has(rule.id)).length;
  const hiddenTicked = ticked.filter((rule) => !shownIds.has(rule.id)).length;

  const tickRule = (ruleId: string, checked: boolean) =>
    setPicked((current) => {
      const next = new Set(current);
      if (checked) next.add(ruleId);
      else next.delete(ruleId);
      return next;
    });
  // The header box ticks every shown rule, or unticks them; ticks on rules the filters hide are left
  // as they are.
  const tickAllShown = (checked: boolean) =>
    setPicked((current) => {
      const next = new Set(current);
      for (const rule of filteredRules) {
        if (checked) next.add(rule.id);
        else next.delete(rule.id);
      }
      return next;
    });
  const sendPicked = async () => {
    setConfirming(false);
    setSending(true);
    setProblem(null);
    try {
      const result = await sendRulesToRequirements(
        initiativeId,
        chosen.map((rule) => rule.id),
      );
      await reload();
      setPicked(new Set());
      const made = result.sent.length;
      const skipped = result.already.length;
      toast.show({
        message:
          `${made} ${made === 1 ? "rule" : "rules"} sent to Requirements.` +
          (skipped > 0
            ? ` ${skipped} had been sent before and ${skipped === 1 ? "was" : "were"} left as it was.`
            : ""),
      });
    } catch (failure: unknown) {
      setProblem(reasonOf(failure, "The rules were not sent. Nothing was changed."));
    } finally {
      setSending(false);
    }
  };

  return (
    <div className={styles.area}>
      {problem ? (
        <Banner variant="error" title="Nothing was changed" onDismiss={() => setProblem(null)}>
          {problem}
        </Banner>
      ) : null}
      <ConfirmDialog
        open={confirming}
        title={`Send ${chosen.length} ${chosen.length === 1 ? "rule" : "rules"} to Requirements?`}
        effect="Each rule makes one requirement for Design and the Fit-Gap. A rule that was sent before is left as it is."
        confirmVariant="primary"
        canUndo={false}
        confirmLabel="Send to Requirements"
        onConfirm={() => void sendPicked()}
        onCancel={() => setConfirming(false)}
      >
        {hiddenChosen > 0 ? (
          <Text>
            {hiddenChosen} of them {hiddenChosen === 1 ? "is" : "are"} not shown now because of the
            filters.
          </Text>
        ) : null}
      </ConfirmDialog>
      <section className={styles.frame} aria-label="Roles and RACI">
        <div className={styles.head}>
          <SegmentedControl
            variant="joined"
            label="Roles view"
            options={[...ROLES_VIEWS]}
            value={view}
            onChange={changeView}
          />
          <div className={view === "roles" ? styles.search : styles.searchFlex}>
            <Field label="Search" labelHidden>
              {(control) => (
                <TextInput
                  {...control}
                  placeholder="Search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                />
              )}
            </Field>
          </div>
          {view === "rules" ? (
            <FilterBar
              embedded
              selects={[
                {
                  label: "Rule type",
                  value: ruleType,
                  options: [
                    { value: ALL_TYPES, label: "All Types" },
                    ...roles.rule_types.map((type) => ({ value: type, label: type })),
                  ],
                  onChange: setRuleType,
                },
                {
                  label: "Must-Have",
                  value: mustHave,
                  options: mustHaveOptions(roles),
                  onChange: setMustHave,
                },
              ]}
              canClear={ruleFiltersOn}
              onClear={() => {
                setRuleType(ALL_TYPES);
                setMustHave(ALL_MUST_HAVE);
              }}
            />
          ) : null}
          <span className={styles.spacer} />
          {view === "matrix" ? (
            <>
              <Button
                variant="pill"
                pressed={statedOnly}
                onClick={() => setStatedOnly((on) => !on)}
              >
                Stated Only
              </Button>
              <Button
                variant="pill"
                pressed={onlyReview}
                onClick={() => setOnlyReview((on) => !on)}
              >
                Needs Review ({roles.needs_review ?? NOT_RECORDED})
              </Button>
              <Button variant="secondary" disabled={order.length === 0} onClick={reviewNext}>
                Review Next
              </Button>
              <AcceptShown
                initiativeId={initiativeId}
                rowIds={acceptRowIds}
                statedOnly={statedOnly}
                locked={locked}
                onChanged={changed}
                onProblem={setProblem}
              />
              {/* UIR-14: the Key ends the toolbar row, where there is room; in the coverage strip it
                  made the strip 23 px taller and took table room back. */}
              <RaciKey />
            </>
          ) : null}
        </div>

        {view === "matrix" ? (
          <>
            {roles.coverage ? (
              <div className={styles.summary}>
                <strong>Accountable Role Coverage</strong>
                <AccountableBar
                  numbers={{
                    one: roles.coverage.one,
                    joint: roles.coverage.joint,
                    no_a: roles.coverage.no_a,
                    no_role: roles.coverage.no_role,
                  }}
                  sentence={roles.coverage.sentence}
                />
                <Text as="span" small>
                  {roles.coverage.sentence}
                </Text>
              </div>
            ) : null}
            {matrixRows.length === 0 ? (
              <div className={styles.note}>
                <Text>{noMatch("step")}</Text>
              </div>
            ) : (
              <RaciMatrix
                caption="RACI matrix: steps by roles"
                roles={matrixRoles}
                rows={matrixRows}
                showPermit={hasMoreThanOnePermitType(roles.rows)}
                selectedRowId={chosenRow}
                selectedCell={selection?.kind === "cell" ? selection : null}
                onSelectRow={(rowId) => choose({ kind: "row", rowId })}
                onSelectRole={(id) => choose({ kind: "role", id })}
                onSelectCell={(rowId, roleId) => choose({ kind: "cell", rowId, roleId })}
                cellContent={(rowId, roleId) => {
                  const letters = (cellAt(rowId, roleId)?.letters ?? []).filter(
                    (item) => !(statedOnly && item.kind === "inferred"),
                  );
                  return letters.length === 0
                    ? null
                    : letters.map((item) => (
                        <RaciLetter
                          key={item.unit_id}
                          letter={item.letter}
                          kind={item.kind}
                          rejected={item.rejected}
                        />
                      ));
                }}
                cellLabel={(rowId, roleId) =>
                  cellWords(roleName(roleId), rowId, cellAt(rowId, roleId), statedOnly)
                }
                reveal={reveal}
                onRevealed={() => setReveal(null)}
              />
            )}
          </>
        ) : null}

        {view === "roles" ? (
          <div className={styles.body}>
            <div className={styles.rolesBar}>
              <SelectionBar
                label="Roles selection"
                selectable={tickableRoles.length}
                selected={tickedRoles.length}
                hidden={hiddenTickedRoles}
                onSelectAll={() => tickAllRoles(true)}
                onClear={() => setPickedRoles(new Set())}
                locked={locked}
              >
                <MarkReviewed
                  initiativeId={initiativeId}
                  kind="roles"
                  ids={tickedRoles.map((role) => role.id)}
                  action="accept"
                  primary
                  locked={locked}
                  onChanged={changed}
                  onProblem={setProblem}
                  onDone={() => setPickedRoles(new Set())}
                />
                {tickedRoles.some((role) => role.can_reset_review) ? (
                  <MarkReviewed
                    initiativeId={initiativeId}
                    kind="roles"
                    ids={tickedRoles.map((role) => role.id)}
                    action="reset"
                    locked={locked}
                    onChanged={changed}
                    onProblem={setProblem}
                    onDone={() => setPickedRoles(new Set())}
                  />
                ) : null}
              </SelectionBar>
            </div>
            <DataTable
              bare
              caption="Roles"
              columns={roleColumns}
              rows={filteredRoles}
              rowKey={(role) => role.id}
              selection={{
                isChecked: (role) => pickedRoles.has(role.id),
                isDisabled: (role) => locked !== undefined || !tickable(role),
                onToggle: (role, checked) => tickRole(role.id, checked),
                state:
                  tickableRoles.length > 0 &&
                  tickableRoles.every((role) => pickedRoles.has(role.id))
                    ? "all"
                    : tickableRoles.some((role) => pickedRoles.has(role.id))
                      ? "some"
                      : "none",
                onToggleAll: tickAllRoles,
                rowLabel: (role) =>
                  tickable(role)
                    ? `Select ${role.name} to mark as reviewed`
                    : `${role.name}: ${role.review_label}`,
                allLabel: `Select all ${tickableRoles.length} shown roles`,
              }}
              empty={<Text>{noMatch("role")}</Text>}
              onSelectRow={(role) => choose({ kind: "role", id: role.id })}
              selectedKey={selection?.kind === "role" ? selection.id : null}
              selectLabel={(role) => `Select ${role.name}`}
            />
          </div>
        ) : null}

        {view === "rules" ? (
          <div className={styles.body}>
            <div className={styles.padded}>
              <div className={styles.ruleHead}>
                <div className={styles.inline}>
                  <Heading level={2}>Rules</Heading>
                  <span className={styles.count} role="status">
                    {filteredRules.length} of {roles.rules.length} rules
                  </span>
                </div>
                <SelectionBar
                  label="Rules selection"
                  selectable={filteredRules.length}
                  selected={ticked.length}
                  hidden={hiddenTicked}
                  onSelectAll={() => tickAllShown(true)}
                  onClear={() => setPicked(new Set())}
                  locked={locked}
                >
                  <Button
                    disabled={chosen.length === 0 || locked !== undefined || sending}
                    title={locked}
                    onClick={() => setConfirming(true)}
                  >
                    Send Selected to Requirements
                  </Button>
                  <MarkReviewed
                    initiativeId={initiativeId}
                    kind="rules"
                    ids={ticked.map((rule) => rule.id)}
                    action="accept"
                    locked={locked}
                    onChanged={changed}
                    onProblem={setProblem}
                    onDone={() => setPicked(new Set())}
                  />
                  {ticked.some((rule) => rule.can_reset_review) ? (
                    <MarkReviewed
                      initiativeId={initiativeId}
                      kind="rules"
                      ids={ticked.map((rule) => rule.id)}
                      action="reset"
                      locked={locked}
                      onChanged={changed}
                      onProblem={setProblem}
                      onDone={() => setPicked(new Set())}
                    />
                  ) : null}
                </SelectionBar>
              </div>
              <DataTable
                caption="Rules"
                selection={{
                  isChecked: (rule) => picked.has(rule.id),
                  isDisabled: () => locked !== undefined,
                  onToggle: (rule, checked) => tickRule(rule.id, checked),
                  state:
                    filteredRules.length > 0 && filteredRules.every((rule) => picked.has(rule.id))
                      ? "all"
                      : filteredRules.some((rule) => picked.has(rule.id))
                        ? "some"
                        : "none",
                  onToggleAll: tickAllShown,
                  rowLabel: (rule) =>
                    rule.requirement_id
                      ? `Select ${rule.id}, sent as ${rule.requirement_id}`
                      : `Select ${rule.id}`,
                  allLabel: `Select all ${filteredRules.length} shown rules`,
                }}
                columns={[
                  {
                    key: "id",
                    header: "Rule",
                    rowHeader: true,
                    render: (rule) => <strong className={styles.nowrap}>{rule.id}</strong>,
                  },
                  {
                    key: "requirement",
                    header: "Requirement",
                    fit: true,
                    render: (rule) =>
                      rule.requirement_id ? (
                        <Chip variant="blue">Sent: {rule.requirement_id}</Chip>
                      ) : (
                        <Chip variant="neutral">Not sent</Chip>
                      ),
                  },
                  {
                    key: "type",
                    header: "Type",
                    fit: true,
                    render: (rule) => (
                      <span className={styles.inline}>
                        <Chip variant="plain">{rule.rule_type}</Chip>
                        <Chip variant="neutral">Must-Have: {rule.must_have ?? NOT_RECORDED}</Chip>
                      </span>
                    ),
                  },
                  {
                    key: "statement",
                    header: "Statement",
                    render: (rule) => (
                      <>
                        {rule.statement}{" "}
                        {rule.verify_externally ? (
                          <Chip variant="neutral">Verify Externally</Chip>
                        ) : null}{" "}
                        {/* BRV-10: a column of its own took 169 px from the statement at 1440 px (the
                            statement fell from 430 to 263), so the review sits beside the statement,
                            as the Verify Externally mark does. */}
                        <Chip variant={reviewVariant(rule.review_label)}>{rule.review_label}</Chip>
                      </>
                    ),
                  },
                  {
                    key: "roles",
                    header: "Applies To",
                    render: (rule) =>
                      rule.roles.length === 0 ? NOT_RECORDED : rule.roles.map(roleName).join(", "),
                  },
                  {
                    key: "source",
                    header: "Source",
                    fit: true,
                    render: (rule) => (
                      <span className={styles.nowrap}>{rule.foot ?? NOT_RECORDED}</span>
                    ),
                  },
                ]}
                rows={filteredRules}
                rowKey={(rule) => rule.id}
                empty={<Text>{noMatch("rule")}</Text>}
                onSelectRow={(rule) => choose({ kind: "rule", id: rule.id })}
                selectedKey={selection?.kind === "rule" ? selection.id : null}
                selectLabel={(rule) => `Select ${rule.id}`}
              />

              <div className={styles.section}>
                <Heading level={2}>Role Conflicts</Heading>
              </div>
              {roles.conflicts_note ? <Text tone="muted">{roles.conflicts_note}</Text> : null}
              {roles.conflicts.length === 0 && !roles.conflicts_note ? (
                <Text tone="muted">No role conflicts are recorded.</Text>
              ) : null}
              <ul className={styles.list}>
                {roles.conflicts.map((conflict) => (
                  <li key={conflict.id}>
                    <RowButton
                      title={conflict.topic}
                      description={conflict.roles.map(roleName).join(", ") || NOT_RECORDED}
                      label={`${conflict.id}, conflict: ${conflict.topic}`}
                      lead={
                        <>
                          <strong>{conflict.id}</strong>
                          <Chip variant="amber">Conflict</Chip>
                        </>
                      }
                      selected={selection?.kind === "conflict" && selection.id === conflict.id}
                      onClick={() => choose({ kind: "conflict", id: conflict.id })}
                    />
                  </li>
                ))}
              </ul>

              <div className={styles.section}>
                <Heading level={2}>Role Questions</Heading>
              </div>
              {roles.role_questions.length === 0 ? (
                <Text tone="muted">No role questions are open.</Text>
              ) : (
                <ul className={styles.list}>
                  {roles.role_questions.map((item) => (
                    <li key={item.item_id}>
                      <OpenItemRow
                        id={item.item_id}
                        type={item.type}
                        chip={item.priority}
                        title={item.title}
                        included={item.in_questions}
                        locked={locked}
                        onInclude={(included) => void toggleQuestion(item.item_id, included)}
                        action={
                          <LinkButton onClick={() => onOpenItem(item.item_id)}>
                            Open in Gaps and Questions
                          </LinkButton>
                        }
                      />
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        ) : null}
      </section>

      {active ? (
        <DetailsContent>
          {selection === null ? (
            <Text tone="muted">
              Select a cell, a step, a role or a rule to see its evidence and review it.
            </Text>
          ) : selection.kind === "cell" ? (
            <CellPanel
              key={`${selection.rowId}/${selection.roleId}`}
              {...panelProps}
              rowId={selection.rowId}
              roleId={selection.roleId}
            />
          ) : selection.kind === "row" ? (
            <RowPanel key={selection.rowId} {...panelProps} rowId={selection.rowId} />
          ) : selection.kind === "role" ? (
            <RolePanel key={selection.id} {...panelProps} id={selection.id} />
          ) : selection.kind === "rule" ? (
            (() => {
              const rule = roles.rules.find((candidate) => candidate.id === selection.id);
              return rule ? <RulePanel key={rule.id} {...panelProps} rule={rule} /> : null;
            })()
          ) : (
            (() => {
              const conflict = roles.conflicts.find((candidate) => candidate.id === selection.id);
              return conflict ? (
                <ConflictPanel key={conflict.id} {...panelProps} conflict={conflict} />
              ) : null;
            })()
          )}
        </DetailsContent>
      ) : null}
    </div>
  );
}
