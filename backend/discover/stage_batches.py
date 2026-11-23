"""Stage 2 of the extraction run, "Extracting rules and RACI" (M6b; AIS-11 to AIS-13; the plan
Nethaji approved on 22 Nov 2026).

The rules and the RACI letters do not depend on each other (both rest on the roles of stage 1), so
their calls are one pool of work for the batch engine (`batching.py`): a few calls at once, a reply
that is cut off split in two, an API that pushes back answered by slowing toward one call at a time.
Each part is checked and stored the moment it returns, and the units and steps already processed
are recorded (`extract_progress.py`).

When the engine had to give up on something, the stage keeps everything verified, lists what was
not processed, and ends the run as failed with Retry offered. That Retry is careful: one call at a
time, in smaller parts, and only for the units and steps that are left.
"""

from ai.runs import RunContext, RunFailed
from discover.batching import BatchEngine, Task
from discover.extract_progress import Progress
from discover.extract_work import (
    CAREFUL_RACI_STEPS,
    CAREFUL_RULES_UNITS,
    RACI_BATCH_STEPS,
    RULES_BATCH_UNITS,
    ExtractWork,
)
from discover.stage_raci import RaciJob
from discover.stage_rules import RulesJob
from discover.work import Environment


def extract_rules_and_raci(ctx: RunContext, env: Environment, work: ExtractWork) -> None:
    progress = Progress.read(env)
    careful = progress.careful
    completed = env.store.read_state(env.initiative_id).completed
    rules = (
        None
        if "rules" in completed
        else RulesJob(
            ctx, env, work, progress, size=CAREFUL_RULES_UNITS if careful else RULES_BATCH_UNITS
        )
    )
    raci = (
        None
        if "raci" in completed
        else RaciJob(
            ctx, env, work, progress, size=CAREFUL_RACI_STEPS if careful else RACI_BATCH_STEPS
        )
    )
    # The RACI calls come first in the pool (23 Nov 2026): each takes the longest to answer and
    # there are few of them, so they run beside the rules and not in a tail after all of them.
    # Nothing depends on the order: rule ids come from where a batch starts, cells from the step.
    tasks: list[Task] = []
    for job in (raci, rules):
        if job is not None:
            job.start_clean()
            tasks.extend(job.tasks())
    engine = BatchEngine(ctx, concurrency=1 if careful else env.concurrency)
    report = engine.run(tasks)
    work.sections["batching"] = {
        "concurrency": 1 if careful else env.concurrency,
        "lowest_concurrency": report.lowest_concurrency,
        "careful": careful,
        "calls": report.calls,
        "committed": report.committed,
        "splits": report.splits,
        "retries": report.retries,
        "gave_up": report.gave_up,
        "reasons": list(report.reasons),
    }
    work.keep(ctx)
    if rules is not None and rules.complete:
        with env.writing():
            env.store.mark_complete(env.initiative_id, "rules")
    if raci is not None and raci.complete:
        raci.finish()
    left_units = len(rules.remaining) if rules is not None else 0
    left_steps = len(raci.remaining) if raci is not None else 0
    if left_units or left_steps:
        raise RunFailed(
            "batches_not_processed",
            f"{left_units} source line(s) for the rules and {left_steps} step(s) for the RACI "
            "letters could not be processed, even after the work was split into smaller parts. "
            "Everything that was verified is kept. Retry runs only what is left, one call at a "
            "time.",
            retryable=True,
        )


__all__ = ["extract_rules_and_raci"]
