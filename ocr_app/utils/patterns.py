import re

PATTERNS = {
    # -----------------------------------------
    # INSURED DETAILS
    # -----------------------------------------
    "insured_name": r"Insured Name[:\s]*([A-Za-z ]+)",
    "insured_email": r"Email[:\s]*([\w\.-]+@[\w\.-]+)",
    "insured_mobile": r"Mobile[:\s]*(\+?\d{10,13})",
    "insured_address": r"Address[:\s]*(.*)",
    "insured_pan": r"PAN[:\s]*([A-Z]{5}\d{4}[A-Z])",
    "insured_aadhaar": r"Aadhaar[:\s]*(\d{4}\s?\d{4}\s?\d{4})",
    # -----------------------------------------
    # POLICY DETAILS
    # -----------------------------------------
    "company_name": r"Company[:\s]*([A-Za-z ]+)",
    "policy_sub_type": r"Policy Sub[- ]?Type[:\s]*(.*)",
    "policy_plan": r"Plan[:\s]*(.*)",
    # -----------------------------------------
    # POLICY DATES
    # -----------------------------------------
    "start_date": r"Start Date[:\s]*(\d{1,2}/\d{1,2}/\d{4})",
    "end_date": r"End Date[:\s]*(\d{1,2}/\d{1,2}/\d{4})",
    "issue_date": r"Issue Date[:\s]*(\d{1,2}/\d{1,2}/\d{4})",
    # -----------------------------------------
    # PREMIUM DETAILS
    # -----------------------------------------
    "net_premium": r"Net Premium[:\s]*₹?\s?([\d,]+\.?\d*)",
    "gst": r"GST[:\s]*₹?\s?([\d,]+\.?\d*)",
    "gross_premium": r"Gross Premium[:\s]*₹?\s?([\d,]+\.?\d*)",
    "od_amount": r"OD Amount[:\s]*₹?\s?([\d,]+\.?\d*)",
    "tp_amount": r"TP Amount[:\s]*₹?\s?([\d,]+\.?\d*)",
    "addon_premium": r"Add[- ]?On Premium[:\s]*₹?\s?([\d,]+\.?\d*)",
    "pa_count": r"PA Count[:\s]*(\d+)",
    "pa_amount": r"PA Amount[:\s]*₹?\s?([\d,]+\.?\d*)",
    # -----------------------------------------
    # VEHICLE DETAILS
    # -----------------------------------------
    "fuel_type": r"Fuel[:\s]*(\w+)",
    "body_type": r"Body Type[:\s]*(.*)",
    "variant": r"Variant[:\s]*(.*)",
    "cc": r"CC[:\s]*(\d+)",
    "seating_capacity": r"Seating Capacity[:\s]*(\d+)",
    "registration_number": r"Registration Number[:\s]*(\w+-?\w+-?\w+)",
    "engine_number": r"Engine Number[:\s]*(\w+)",
    "chassis_number": r"Chassis Number[:\s]*(\w+)",
    "manufacture_date": r"Manufacture Date[:\s]*(\d{1,2}/\d{1,2}/\d{4})",
}
