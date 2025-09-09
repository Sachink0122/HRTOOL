# acs_app/utils/dates.py
from __future__ import annotations
from datetime import date, datetime, timedelta
import re

# -------- Public helpers (use these across the app) --------

def ddmmyyyy_to_iso(s: str) -> str:
    """
    Convert 'DD-MM-YYYY' (also supports DD/MM/YYYY, DD.MM.YYYY, spaces) to 'YYYY-MM-DD'.
    Accepts 1- or 2-digit day/month; 2-digit years => 20YY.
    Also accepts Excel serial numbers as strings, e.g. '45361' => 2024-03-15.
    Raises ValueError if invalid.
    """
    if s is None:
        raise ValueError("Empty date")
    s = str(s).strip()
    if not s:
        raise ValueError("Empty date")

    # Excel serial date (1900 system) if all digits
    if s.isdigit():
        try:
            return _excel_serial_to_date(int(s)).strftime("%Y-%m-%d")
        except Exception:
            pass

    # normalize separators
    ss = re.sub(r"[\/\.\s]+", "-", s)
    m = re.fullmatch(r"(\d{1,2})-(\d{1,2})-(\d{2}|\d{4})", ss)
    if not m:
        raise ValueError(f"Invalid date format: {s}")
    d, mth, y = int(m.group(1)), int(m.group(2)), m.group(3)
    y = int(("20" + y) if len(y) == 2 else y)
    dt = _safe_date(y, mth, d)
    return dt.strftime("%Y-%m-%d")


def iso_to_ddmmyyyy(s: str | None) -> str:
    """
    Convert 'YYYY-MM-DD' to 'DD-MM-YYYY'.
    Returns empty string for None/''.
    """
    if not s:
        return ""
    s = s.strip()
    # Some sources may already pass DD-MM-YYYY; detect & return.
    if re.fullmatch(r"\d{1,2}-\d{1,2}-\d{4}", s):
        # normalize to zero-padded DD-MM-YYYY
        dd, mm, yy = s.split("-")
        return f"{int(dd):02d}-{int(mm):02d}-{int(yy):04d}"
    # ISO
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    if not m:
        # Last resort: try parsing flexibly
        try:
            dt = datetime.fromisoformat(s).date()
            return dt.strftime("%d-%m-%Y")
        except Exception:
            return s  # leave as-is rather than crash UI
    y, mth, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return f"{d:02d}-{mth:02d}-{y:04d}"


def today_iso() -> str:
    return date.today().strftime("%Y-%m-%d")


def now_iso_dt() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# -------- Internal helpers --------

def _safe_date(y: int, m: int, d: int) -> date:
    """Validate and return a date, raising ValueError on bad values."""
    return date(y, m, d)

def _excel_serial_to_date(n: int) -> date:
    """
    Convert Excel 1900-date-system serial to Python date.
    Excel wrongly treats 1900 as a leap year: serial 60 == 1900-02-29 (nonexistent).
    We emulate Excel's behavior: serial 1 = 1899-12-31, serial 2 = 1900-01-01 ...
    Then skip 1900-02-29 so that serial >= 60 maps one day ahead.
    """
    if n <= 0:
        raise ValueError("Excel serial must be positive")
    origin = date(1899, 12, 31)
    if n < 60:
        # before the fake leap day
        return origin + timedelta(days=n)
    else:
        # skip the non-existent 1900-02-29
        return origin + timedelta(days=n + 1)
