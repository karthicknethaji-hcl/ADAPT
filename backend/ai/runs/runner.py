"""Runs a pipeline's stages in order and ends the run honestly (spec 02 AIS-11 to AIS-13).

Each stage is marked in progress, run, and marked done. A Cancel is heard before each stage. The
run ends in one of four ways, and nothing partial is shown as complete (AIS-12):
- completed   every stage ran to its end;
- failed      a stage raised RunFailed or something broke; what was verified before is kept, and
              the error says what failed, what was kept, and whether Retry makes sense (AIS-13);
- partial     the user cancelled after some units were verified and kept;
- cancelled   the user cancelled and nothing was kept.
"""

import logging

from ai.runs.context import RunContext
from ai.runs.models import RunCancelled, RunFailed, RunRecord
from ai.runs.pipeline import PipelineDef
from repository.errors import RepositoryError

logger = logging.getLogger(__name__)


def execute(context: RunContext, pipeline: PipelineDef) -> RunRecord:
    """Run every stage and write the final record. Raises RepositoryError only if the final record
    cannot be written; the context still holds it."""
    failure: RunFailed | None = None
    cancelled = False
    try:
        for index, stage in enumerate(pipeline.stages):
            context.checkpoint()
            context.stage_name = stage.name
            context.set_stage(index, "in_progress")
            stage.run(context)
            context.set_stage(index, "done")
    except RunCancelled:
        cancelled = True
    except RunFailed as error:
        failure = error
    except RepositoryError as error:
        failure = RunFailed(
            "storage",
            f"A file of this run could not be written: {error}. What was written before is kept.",
            retryable=True,
        )
    except Exception as error:  # a stage with a bug must end the run visibly, not vanish
        # The type only. A traceback can carry exception text, and a stage handles document
        # text, which is never logged (data-and-security rules). The full trace is at DEBUG.
        logger.error(
            "A stage of run %s failed unexpectedly (%s).", context.run_id, type(error).__name__
        )
        logger.debug("Trace of the failure in run %s.", context.run_id, exc_info=True)
        failure = RunFailed(
            "unexpected",
            f"A step failed unexpectedly ({type(error).__name__}). "
            "Nothing outside this run was changed.",
        )
    return context.finalize(cancelled=cancelled, failure=failure)
