import csv
import io


def read_csv_rows(uploaded_file):
    """Return the non-empty rows of an uploaded CSV as lists of stripped strings.

    Works with UTF-8 files and with the Turkish encoding Excel uses on Windows,
    and with both comma and semicolon separators.
    """
    raw = uploaded_file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1254", errors="replace")

    first_line = text.splitlines()[0] if text else ""
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","

    rows = []
    for row in csv.reader(io.StringIO(text), delimiter=delimiter):
        cells = [cell.strip() for cell in row]
        if any(cells):
            rows.append(cells)
    return rows