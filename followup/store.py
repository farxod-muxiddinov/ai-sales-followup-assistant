"""Where leads live: a Google Sheet, or a CSV file for local demos."""

from __future__ import annotations

import csv
import os
import tempfile
from pathlib import Path
from typing import Protocol

from followup.models import COLUMNS, WRITABLE, Lead


class LeadStore(Protocol):
    def load(self) -> list[Lead]: ...

    def save(self, lead: Lead) -> None:
        """Write the assistant's columns of one lead back."""
        ...


class CsvStore:
    """Leads in a CSV file. Rows without an id are ignored."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _read(self) -> tuple[list[str], list[dict[str, str]]]:
        with self.path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            header = [h.strip() for h in (reader.fieldnames or [])]
            rows = [{(k or "").strip(): v or "" for k, v in r.items()} for r in reader]
        return header, rows

    def load(self) -> list[Lead]:
        _, rows = self._read()
        leads = [Lead.from_row(r) for r in rows]
        return [lead for lead in leads if lead.id]

    def save(self, lead: Lead) -> None:
        header, rows = self._read()
        header += [c for c in COLUMNS if c not in header]
        updated = False
        for r in rows:
            if r.get("id", "").strip() == lead.id:
                new = lead.to_row()
                for col in WRITABLE:
                    r[col] = new[col]
                updated = True
                break
        if not updated:
            raise KeyError(f"lead {lead.id} not found in {self.path}")
        # Write to a temporary file first so a crash never leaves a half-written sheet.
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=header, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(rows)
            os.replace(tmp, self.path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise


class SheetsStore:
    """Leads in a Google Sheet worksheet (first row = column names).

    Only the assistant's own columns are written, and always as RAW values,
    so text a lead typed into a form can never run as a formula.
    """

    def __init__(self, worksheet) -> None:
        self.ws = worksheet
        self._header: list[str] = []

    def _ensure_header(self) -> list[list[str]]:
        values = self.ws.get_all_values()
        header = [h.strip() for h in values[0]] if values else []
        missing = [c for c in COLUMNS if c not in header]
        if missing:
            from gspread.utils import rowcol_to_a1

            start = rowcol_to_a1(1, len(header) + 1)
            end = rowcol_to_a1(1, len(header) + len(missing))
            self.ws.batch_update([{"range": f"{start}:{end}", "values": [missing]}], value_input_option="RAW")
            header += missing
        self._header = header
        return values[1:] if values else []

    def load(self) -> list[Lead]:
        rows = self._ensure_header()
        leads = []
        for i, values in enumerate(rows, start=2):
            data = dict(zip(self._header, values))
            lead = Lead.from_row(data, row=i)
            if lead.id:
                leads.append(lead)
        return leads

    def save(self, lead: Lead) -> None:
        from gspread.utils import rowcol_to_a1

        if lead.row is None:
            raise ValueError("lead has no sheet row; load it from this store first")
        if not self._header:
            self._ensure_header()
        new = lead.to_row()
        data = [
            {"range": rowcol_to_a1(lead.row, self._header.index(col) + 1), "values": [[new[col]]]}
            for col in WRITABLE
        ]
        self.ws.batch_update(data, value_input_option="RAW")


def open_worksheet(sheet_id: str, credentials_file: str, worksheet: str = ""):
    """Open a worksheet with a Google service account (share the sheet with its email)."""
    import gspread

    gc = gspread.service_account(filename=credentials_file)
    spreadsheet = gc.open_by_key(sheet_id)
    return spreadsheet.worksheet(worksheet) if worksheet else spreadsheet.sheet1


__all__ = ["CsvStore", "LeadStore", "SheetsStore", "open_worksheet"]
