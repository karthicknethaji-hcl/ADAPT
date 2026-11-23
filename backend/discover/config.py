"""Named constants of Discover ingest and the P-03 calls (M5 plan sections 2 R4, 3b).

Each value says whether it is a rule, a guard or an operational choice. None is measured, and
none is adjusted to fit a result: a change is a recorded decision (M5 plan section 0).
"""

from typing import Final

# R4, the no-text rule. A page whose extracted text, with all whitespace removed, has fewer than
# this many characters has no usable text layer and is queued for vision. The value is fixed
# BEFORE any comparison with the recorded coverage of the 1A deck and is never tuned to the result.
NO_TEXT_LAYER_MIN_CHARS: Final = 20

# The sparse-text picture rule (22 Nov 2026, Nethaji's instruction; it extends R4). A page whose
# text layer is short AND that carries a picture beyond the slide background is a diagram or a
# form drawn as an image: its text layer is only a banner and a title, and the process is in the
# picture. It is read from its image. Both values come from the 1A training deck (103 slides): the
# process-flow slide has 103 characters of text and a picture over 0.69 of the page; the other
# picture slides have 77 to 308 characters and 0.53 to 0.9; a text slide with a screenshot has 400
# or more characters. Operational [P], fixed from that one deck, not measured on others [U].
SPARSE_TEXT_MAX_CHARS: Final = 350
PICTURE_MIN_SHARE: Final = 0.4

# Splitting the pages of one source into P-03 calls (M5 plan section 3b). A call carries consecutive
# pages of one source, never splits a page and never mixes sources; whichever limit binds first ends
# the call, and a page over the character limit is a call alone and is never cut.
# These are OPERATIONAL values, not measured [U]. The earlier statement "about 10 units per page"
# came from no recorded file and is [U]. For a comparison only: the recorded reference holds 336
# units over eight sources, 239 of them from the 103-page 1A deck, about 2.3 a page for that deck.
# The comparison does not show that a run would fit.
# 3, not 5, since 23 Nov 2026: a dense document (about 14 units a page) filled the 16,000-token
# reply of a 5-page call in 6 of 35 calls, and every one of those was thrown away and asked again.
P03_MAX_PAGES_PER_CALL: Final = 3
P03_MAX_INPUT_CHARS: Final = 24000

# Resolution, in dots per inch, of the page images sent to vision and shown in the Details panel
# (AIS-17). [U]: the rendering resolution is unknown (spec 02 section 4.9). 144 is twice the PDF's
# native 72 points per inch; it has not been tested for readability of small print.
RENDER_DPI: Final = 144

# Bounded-input guards [P]: not in the specs. A file over either bound is refused whole, with its
# reason, and nothing is kept. Generous, so a normal training deck passes.
MAX_UPLOAD_BYTES: Final = 200 * 1024 * 1024
# 999, not 1000: a unit id holds the page in three digits (EU-S1-999-01), so page 1000 would make an
# id (EU-S1-1000-01) that the id check refuses (M5 review, finding 5).
MAX_PAGES_PER_SOURCE: Final = 999
# A page whose width or height is over this many points (1/72 inch) is not drawn: it is listed as a
# page that cannot be read, and never skipped. 4000 points is about 55 inches, over an A0 poster.
# Operational [P], not measured.
MAX_PAGE_SIDE_POINTS: Final = 4000
# The most pixels one rendered page image may have. A larger page is drawn at a lower resolution
# so the image stays at or under this (about 90 MB as RGB). Operational [P], not measured.
MAX_RENDER_PIXELS: Final = 30_000_000
# The most characters ONE page may send in a P-03 extraction call. A page over it is never cut: its
# call fails without asking the model, and the page is listed Not Read with the reason (finding 6).
# Operational [P], not measured [U]; about 25 000 tokens at four characters a token.
P03_MAX_PAGE_CHARS: Final = 100_000
