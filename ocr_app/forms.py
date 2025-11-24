from django import forms
from .models import Policy

INSURANCE_CHOICES = [
    ("hdfc", "HDFC Ergo"),
    ("icici", "ICICI Lombard"),
    ("tata", "TATA AIG"),
    ("bajaj", "Bajaj Allianz"),
]


class PolicyUploadForm(forms.Form):
    insurance_company = forms.ChoiceField(choices=INSURANCE_CHOICES)
    zip_file = forms.FileField()

    def clean_zip_file(self):
        file = self.cleaned_data.get("zip_file")

        if not file:
            raise forms.ValidationError("Please upload a ZIP file.")

        # Extension check
        if not file.name.lower().endswith(".zip"):
            raise forms.ValidationError("Only .zip files are allowed.")

        # Optional: MIME type check (more strict)
        if file.content_type not in ["application/zip", "application/x-zip-compressed"]:
            raise forms.ValidationError(
                "Invalid file type. Please upload a valid ZIP file."
            )

        return file


class PolicyForm(forms.ModelForm):
    class Meta:
        model = Policy
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()

        customer_name = cleaned_data.get("customer_name")
        policy_number = cleaned_data.get("policy_number")
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")

        errors = {}

        # Required critical fields
        if not customer_name:
            errors["customer_name"] = "Customer name cannot be empty."
        if not policy_number:
            errors["policy_number"] = "Policy number cannot be empty."

        # Date validation
        if start_date and end_date:
            if end_date < start_date:
                errors["end_date"] = "End date cannot be earlier than Start date."

        # Policy number format validation
        import re

        if policy_number and not re.match(r"^[A-Za-z0-9\-]+$", policy_number):
            errors["policy_number"] = "Invalid format. Use only alphanumeric + dash."

        if errors:
            raise forms.ValidationError(errors)

        return cleaned_data
