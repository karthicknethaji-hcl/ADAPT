"""Named constants of Discover ingest and the P-03 calls (M5 plan sections 2 R4, 3b).

Each value says whether it is a rule, a guard or an operational choice. None is measured, and
none is adjusted to fit a result: a change is a recorded decision (M5 plan section 0).
"""

from typing import Final

# R4, the no-text rule. A page whose extracted text, with all whitespace removed, has fewer than
# this many characters has no usable text layer and is queued for vision. The value is fixed
# BEFORE any comparison with the recorded coverage of the 1A deck and is never tuned to the result.
NO_TEXT_LAYER_MIN_CHARS: Final = 20

# Splitting the pages of one source into P-03 calls (M5 plan section 3b). A call carries consecutive
# pages of one source, never splits a page and never mixes sources; whichever limit binds first ends
# the call, and a page over the character limit is a call alone and is never cut.
# These are OPERATIONAL values, not measured [U]. The earlier statement "about 10 units per page"
# came from no recorded file and is [U]. For a comparison only: the recorded reference holds 336
# units over eight sources, 239 of them from the 103-page 1A deck, about 2.3 a page for that deck.
# The comparison does not show that a run would fit.
P03_MAX_PAGES_PER_CALL: Final = 5
P03_MAX_INPUT_CHARS: Final = 24000

# Resolution, in dots per inch, of the page images sent to vision and shown in the Details panel
# (AIS-17). [U]: the rendering resolution is unknown (spec 02 section 4.9). 144 is twice the PDF's
# native 72 points per inch; it has not been tested for readability of small print.
RENDER_DPI: Final = 144

# Bounded-input guards [P]: not in the specs. A file over either bound is refused whole, with its
# reason, and nothing is kept. Generous, so a normal training deck passes.
MAX_UPLOAD_BYTES: Final = 200 * 1024 * 1024
MAX_PAGES_PER_SOURCE: Final = 1000
