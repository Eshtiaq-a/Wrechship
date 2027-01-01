import pdfplumber

import os

_PDF = os.environ.get(
    'WRECKSHIP_PDF',
    '/Users/eshtiaqahmad/Downloads/shipwrecks_1901_to_1975_collected.pdf',
)
with pdfplumber.open(_PDF) as pdf:
    for page_num in range(2, 6):
        page = pdf.pages[page_num]
        table = page.extract_table()
        if table:
            print(f"--- Page {page_num} ---")
            for row in table[:10]:
                print(row)
