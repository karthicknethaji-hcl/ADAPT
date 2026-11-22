"""Parts shared by the files the product writes (M8): the workbook and zip helpers."""

import os

# openpyxl writes with lxml when it is installed and with the standard library otherwise, and the
# two serialise the same workbook to different bytes. python-docx brings lxml (M8c), so the choice
# is made here, before openpyxl is imported: the standard library, as when the map workbook was
# first recorded. The bytes of every workbook then depend on the content alone (DLV-09), on any
# machine.
os.environ.setdefault("OPENPYXL_LXML", "False")
