"""Frame: the capability map of an initiative (spec 04): inputs, generation, import, review,
refine, baseline and versions, and the downloads of the confirmed map."""

import os

# openpyxl writes with lxml when it is installed and with the standard library otherwise, and the
# two serialise the same workbook to different bytes. python-docx brings lxml (M8c), so the choice
# is made here, before openpyxl is imported: the standard library, as when the map workbook was
# first recorded. The bytes of every workbook then depend on the content alone (DLV-09), on any
# machine.
os.environ.setdefault("OPENPYXL_LXML", "False")
