"""Recording how the fit-gap lines were made (spec 06 DSV-20, DSV-23; M7 amendment B).

After a run's last stage, and after the deterministic path, the design state records when and how
the lines were made (a run id, or "no model run"), the discover version they rest on, the target
they were made for, the search coverage, which verifiers ran, and the sample of lines a person is
asked to read. The sample is chosen by code from the lines (Deterministic) and its reviewer
agreement stays "Not recorded".
"""

from collections.abc import Sequence

from design import read
from design.models import DesignState, Generated, Sample
from design.store import DesignStore


def record_generation(
    store: DesignStore,
    initiative_id: str,
    generated: Generated,
    *,
    checks: Sequence[str],
    completed: Sequence[str],
) -> None:
    """Write the generation record and pick the sample."""
    chosen = read.sample_lines(store.requirements(initiative_id))

    def change(state: DesignState) -> DesignState:
        return state.model_copy(
            update={
                "generated": generated,
                "target_signature": generated.target_label,
                "checks_run": list(checks),
                "completed": list(completed),
                "sample": Sample(line_ids=chosen, selected_at=generated.at, rule=read.SAMPLE_RULE),
            }
        )

    store.update_state(initiative_id, change)


__all__ = ["record_generation"]
