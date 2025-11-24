import re
from dateutil import parser as dateparser
from decimal import Decimal, InvalidOperation
from rapidfuzz import fuzz

# ---------- Regular expressions ----------
RE_EMAIL = re.compile(r"[\w\.-]+@[\w\.-]+\.\w+", re.IGNORECASE)
RE_MOBILE = re.compile(r"(?:\+91[\-\s]?)?([6-9]\d{9})")
RE_PAN = re.compile(r"\b([A-Z]{5}\d{4}[A-Z])\b", re.IGNORECASE)
RE_AADHAAR = re.compile(r"\b(\d{4}\s?\d{4}\s?\d{4})\b")
RE_AMOUNT = re.compile(r"([₹Rs\.\s]*\d{1,3}(?:[,\s]\d{3})*(?:\.\d{1,2})?)")
RE_REG = re.compile(r"\b([A-Z]{2}\s?\d{1,2}\s?[A-Z]{1,3}\s?\d{1,4})\b", re.IGNORECASE)
RE_ENGINE = re.compile(
    r"(?:Engine\s*No\.?|Eng\.? No\.?|Engine Number)[:\s]*([A-Z0-9\-\/]+)", re.IGNORECASE
)
RE_CHASSIS = re.compile(
    r"(?:Chassis\s*No\.?|Chassis Number|VIN)[:\s]*([A-Z0-9\-\/]+)", re.IGNORECASE
)

# Common label keywords mapped to canonical keys (lowercase)
LABEL_KEYWORDS = {
    "insured_name": ["name of insured", "insured name", "name"],
    "insurance_company_name": ["insurance company", "insurer", "company"],
    "policy_sub_type": ["policy sub-type", "sub type", "policy type", "product type"],
    "policy_plan": ["plan", "policy plan"],
    "start_date": ["start date", "period from", "policy start", "from"],
    "end_date": ["end date", "period to", "policy end", "to"],
    "issue_date": ["issue date", "date of issue"],
    "net_premium": ["net premium", "net"],
    "gst": ["gst", "tax"],
    "gross_premium": ["gross premium"],
    "od_amount": ["od amount", "own damage"],
    "tp_amount": ["tp amount", "third party"],
    "addon_premium": ["add-on premium", "addon"],
    "pa_count": ["pa count", "pa persons"],
    "pa_amount": ["pa amount"],
    "driver_count": ["driver count"],
    "driver_amount": ["driver amount"],
    "ncb_percent": ["ncb %", "ncb percent", "nc b%"],
    "ncb_amount": ["ncb amount"],
    "registration_number": [
        "registration number",
        "regn no",
        "reg no",
        "registration no",
    ],
    "engine_number": ["engine no", "engine number"],
    "chassis_number": ["chassis no", "chassis number"],
    "manufacture_date": ["manufacture date", "mfg date", "made on"],
    "fuel_type": ["fuel type"],
    "be_fuel_amount": ["be-fuel amount", "bi fuel amount"],
    "body_type": ["body type"],
    "variant": ["variant"],
    "seating_capacity": ["seating capacity"],
    "cubic_capacity": ["cc", "cubic capacity"],
}

# Companies list for fuzzy detection (expand as needed)
KNOWN_COMPANIES = [
    "ICICI Lombard",
    "HDFC ERGO",
    "Bajaj Allianz",
    "Tata AIG",
    "Reliance General",
    "New India Assurance",
    "National Insurance",
    "Oriental Insurance",
]


# ---------- Helper utilities ----------
def _clean_text(t: str) -> str:
    if not t:
        return ""
    s = t.replace("\xa0", " ").replace("\r", "\n")
    s = re.sub(r"\n{2,}", "\n", s)
    return s


def _safe_decimal(s: str):
    if not s:
        return None
    s = re.sub(r"[^\d\.\-]", "", s.replace(",", ""))
    try:
        return Decimal(s)
    except (InvalidOperation, ValueError):
        return None


def _parse_date_any(s: str):
    if not s:
        return None
    try:
        d = dateparser.parse(s, dayfirst=True, fuzzy=True)
        if d:
            return d.date().isoformat()
    except Exception:
        return None
    return None


def _first_match(regex, text):
    m = regex.search(text)
    return m.group(1).strip() if m else None


def _find_label_value_pairs(text):
    """
    Returns list of (label, value, line_index).
    Heuristic: split lines and find lines with ':' or '-' or contain label keywords.
    """
    pairs = []
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for i, ln in enumerate(lines):
        # colon separator
        if ":" in ln:
            parts = ln.split(":", 1)
            label, val = parts[0].strip(), parts[1].strip()
            pairs.append((label.lower(), val, i, ln))
            continue
        # hyphen separator
        if " - " in ln:
            parts = ln.split(" - ", 1)
            pairs.append((parts[0].lower().strip(), parts[1].strip(), i, ln))
            continue
        # lines like "Net Premium 12,345"
        parts = ln.split()
        if len(parts) >= 2 and any(c.isdigit() for c in parts[-1]):
            # heuristic: last token numeric -> label = beginning tokens
            label = " ".join(parts[:-1]).lower()
            val = parts[-1]
            pairs.append((label, val, i, ln))
    return pairs


# ---------- Main parser ----------
def parse_text_to_fields(raw_text: str) -> dict:
    """
    Input: raw_text (string) from OCR.
    Output: dict with keys roughly matching model fields (human-readable keys).
    """
    text = _clean_text(raw_text)
    data = {}

    # Quick obvious extractions
    email = RE_EMAIL.search(text)
    if email:
        data["insured_email"] = email.group(0)

    mobile = RE_MOBILE.search(text)
    if mobile:
        data["insured_mobile"] = mobile.group(1)

    pan = RE_PAN.search(text)
    if pan:
        data["insured_pan"] = pan.group(1).upper()

    aad = RE_AADHAAR.search(text)
    if aad:
        data["insured_aadhaar"] = re.sub(r"\s+", "", aad.group(1))

    reg_no = RE_REG.search(text)
    if reg_no:
        data["registration_number"] = re.sub(r"\s+", "", reg_no.group(1)).upper()

    eng = _first_match(RE_ENGINE, text)
    if eng:
        data["engine_number"] = eng

    ch = _first_match(RE_CHASSIS, text)
    if ch:
        data["chassis_number"] = ch

    # Company detection via fuzzy
    for comp in KNOWN_COMPANIES:
        if fuzz.partial_ratio(comp.lower(), text.lower()) > 75:
            data["insurance_company_name"] = comp
            break

    # Label-value heuristics
    pairs = _find_label_value_pairs(text)
    for label, val, idx, rawline in pairs:
        # match against known keywords
        for field_key, keywords in LABEL_KEYWORDS.items():
            for kw in keywords:
                if kw in label:
                    # normalization & cleaning per field type
                    low = field_key
                    if "date" in low:
                        d = _parse_date_any(val)
                        if d:
                            data[low] = d
                    elif low in ("insured_email",):
                        data[low] = val
                    elif "amount" in low or low in (
                        "net_premium",
                        "gst",
                        "gross_premium",
                        "pa_amount",
                        "driver_amount",
                        "be_fuel_amount",
                        "premium_without_ncb",
                        "discounted_premium",
                        "premium_with_rate",
                        "ncb_amount",
                    ):
                        a = _first_match(RE_AMOUNT, val)
                        if a:
                            data[low] = _safe_decimal(a)
                    elif low in (
                        "ncb_percent",
                        "premium_discount_percent",
                        "rate_applied",
                    ):
                        # could be percentage or decimal
                        pct = re.search(r"(\d{1,3}(?:\.\d+)?)\s*%", val)
                        if pct:
                            data[low] = _safe_decimal(pct.group(1))
                        else:
                            data[low] = _safe_decimal(val)
                    else:
                        # generic assignment (strings)
                        data[low] = val.strip()
                    break  # stop keyword loop
            else:
                continue
            break  # stop field_key loop when matched

    # Additional scans for amounts & NCB if not found
    # Try to find labeled amount lines anywhere
    # Look for common labels directly
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for i, ln in enumerate(lines):
        lower = ln.lower()
        # Dates
        if not data.get("start_date") and any(
            k in lower for k in ["start date", "period from", "policy start", "from"]
        ):
            d = _parse_date_any(ln)
            if d:
                data["start_date"] = d
        if not data.get("end_date") and any(
            k in lower for k in ["end date", "period to", "policy end", "to"]
        ):
            d = _parse_date_any(ln)
            if d:
                data["end_date"] = d
        # Net/Gross/GST
        if not data.get("net_premium") and "net premium" in lower:
            m = RE_AMOUNT.search(ln)
            if m:
                data["net_premium"] = _safe_decimal(m.group(1))
        if not data.get("gross_premium") and "gross premium" in lower:
            m = RE_AMOUNT.search(ln)
            if m:
                data["gross_premium"] = _safe_decimal(m.group(1))
        if not data.get("gst") and "gst" in lower:
            m = RE_AMOUNT.search(ln)
            if m:
                data["gst"] = _safe_decimal(m.group(1))
        # NCB
        if not data.get("ncb_percent") and "ncb" in lower and "%" in ln:
            pct = re.search(r"(\d{1,3}(?:\.\d+)?)\s*%", ln)
            if pct:
                data["ncb_percent"] = _safe_decimal(pct.group(1))
        # PA / Driver counts & amounts
        if "pa" in lower and "count" in lower and not data.get("pa_count"):
            n = re.search(r"(\d+)", ln)
            if n:
                data["pa_count"] = int(n.group(1))
        if "pa amount" in lower and not data.get("pa_amount"):
            m = RE_AMOUNT.search(ln)
            if m:
                data["pa_amount"] = _safe_decimal(m.group(1))

    # Heuristic: Insured name — look for lines near "Name of Insured" or top of document
    if not data.get("insured_name"):
        m = re.search(
            r"name of insured[:\s\-]*([A-Za-z &,\.\-0-9]+)", text, re.IGNORECASE
        )
        if m:
            data["insured_name"] = m.group(1).strip()
        else:
            # fallback: first non-empty line that doesn't look like heading 'policy' etc.
            for ln in lines[:10]:
                if len(ln) > 2 and not re.search(
                    r"policy|premium|insurance|vehicle|motor", ln, re.IGNORECASE
                ):
                    data["insured_name"] = ln.strip()
                    break

    # Fuel type detection
    if not data.get("fuel_type"):
        for candidate in ["petrol", "diesel", "cng", "lpg", "electric", "hybrid"]:
            if candidate in text.lower():
                data["fuel_type"] = candidate.capitalize()
                break

    # Return parsed dictionary
    return data
