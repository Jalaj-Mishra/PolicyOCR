from decimal import Decimal
from django.utils import timezone
from .parser import parse_text_to_fields
from ocr_app.models import Policy, OCRLog

CRITICAL_FIELDS = [
    "insured_name",
    "insurance_company_name",
    "start_date",
    "registration_number",
]


def map_parsed_to_policy(policy: Policy, raw_text: str):
    """
    Parse raw_text and save values into the given Policy instance.
    Also updates policy.status based on missing critical fields.
    """
    parsed = parse_text_to_fields(raw_text or "")

    # Map simple string/date fields
    mapping = {
        "insured_name": "insured_name",
        "insured_email": "insured_email",
        "insured_mobile": "insured_mobile",
        "insured_pan": "insured_pan",
        "insured_aadhaar": "insured_aadhaar",
        "insurance_company_name": "insurance_company_name",
        "policy_sub_type": "policy_sub_type",
        "policy_plan": "policy_plan",
        "start_date": "start_date",
        "end_date": "end_date",
        "issue_date": "issue_date",
        "registration_number": "registration_number",
        "engine_number": "engine_number",
        "chassis_number": "chassis_number",
        "manufacture_date": "manufacture_date",
        "fuel_type": "fuel_type",
        "body_type": "body_type",
        "variant": "variant",
        "seating_capacity": "seating_capacity",
        "cubic_capacity": "cubic_capacity",
    }

    for src, dest in mapping.items():
        if parsed.get(src):
            setattr(policy, dest, parsed.get(src))

    # Numeric/Decimal map
    dec_map = {
        "net_premium": "net_premium",
        "gst": "gst",
        "gross_premium": "gross_premium",
        "od_amount": "od_amount",
        "tp_amount": "tp_amount",
        "addon_premium": "addon_premium",
        "pa_amount": "pa_amount",
        "driver_amount": "driver_amount",
        "ncb_amount": "ncb_amount",
        "premium_without_ncb": "premium_without_ncb",
        "premium_with_rate": "premium_with_rate",
        "discounted_premium": "discounted_premium",
        "rate_applied": "rate_applied",
        "ncb_percent": "ncb_percent",
        "premium_discount_percent": "premium_discount_percent",
    }

    for src, dest in dec_map.items():
        if parsed.get(src) is not None:
            try:
                val = parsed.get(src)
                # already Decimal in parser for amounts; ensure Decimal
                if isinstance(val, Decimal):
                    setattr(policy, dest, val)
                else:
                    setattr(policy, dest, Decimal(str(val)))
            except Exception:
                # skip invalid numeric
                pass

    # Integer fields
    if parsed.get("pa_count") is not None:
        try:
            policy.pa_count = int(parsed.get("pa_count"))
        except:
            pass
    if parsed.get("driver_count") is not None:
        try:
            policy.driver_count = int(parsed.get("driver_count"))
        except:
            pass

    # raw text store and save
    policy.raw_text = raw_text
    # Decide status
    missing = [f for f in CRITICAL_FIELDS if not getattr(policy, f, None)]
    if missing:
        policy.status = "Needs Review"
    else:
        policy.status = "Extracted"

    policy.save()

    # Create OCRLog entry (optional)
    OCRLog.objects.create(
        policy=policy,
        filename=getattr(policy.raw_pdf, "name", "unknown"),
        raw_text_snippet=(raw_text or "")[:500],
        ocr_success=True if not missing else False,
        errors=";".join(missing) if missing else "",
    )
    return policy, parsed
