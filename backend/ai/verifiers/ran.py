"""Records which verifiers ran, so a stage cannot say it ran one it did not (M3 build record, open
item for M4; spec 02 AIS-08).

`VerifierRun.run(verifier, ...)` calls the verifier and records its function name, which is the name
the prompts' meta.json files use. `account()` then needs every verifier a prompt names to be in
`names`, and the names come from calls that were made, never from a list a stage typed.
"""

from collections.abc import Callable

from ai.verifiers.findings import Finding


class VerifierRun:
    def __init__(self) -> None:
        self.findings: list[Finding] = []
        self._names: list[str] = []

    @property
    def names(self) -> list[str]:
        """The verifiers that were called, in the order they ran, each once."""
        return list(self._names)

    def run[**P](
        self, verifier: Callable[P, list[Finding]], *args: P.args, **kwargs: P.kwargs
    ) -> list[Finding]:
        """Call the verifier, keep its findings, and record that it ran."""
        found = verifier(*args, **kwargs)
        name = verifier.__name__
        if name not in self._names:
            self._names.append(name)
        self.findings.extend(found)
        return found

    def run_over_nothing(self, *verifiers: Callable[..., list[Finding]]) -> None:
        """Record that these verifiers ran over an empty set (a call that proposed no unit), so an
        empty reply is a valid empty result and not a missing check. It calls nothing and finds
        nothing; use it only when there is genuinely nothing for the verifier to look at."""
        for verifier in verifiers:
            if verifier.__name__ not in self._names:
                self._names.append(verifier.__name__)
