"""Design and validate (M7; spec 06). The target solution, the target documents, the requirements
and
the fit-gap, and the gate that freezes them as a version.

Nothing in this package changes what Discover (M5) or the findings tabs (M6) store or do. It reads
their records, and writes only its own: `design_*` records, the `target_*` collection of target
documents, the `target_unit` units and the fit-gap lines, which live inside the `requirement` units
that M6's "Send to requirements" made.
"""
