import os
import csv
from django.db.models import Q
from django.conf import settings
from django.utils import timezone
from .models import OCRLog, Policy
from django.contrib import messages
from django.core.paginator import Paginator
from django.utils.encoding import smart_str
from .forms import PolicyForm, PolicyUploadForm
from .utils.ocr_engine import extract_text_from_pdf
from django.http import HttpResponse, FileResponse, Http404
from .utils.zip_handler import save_zip_file, extract_zip_file
from django.shortcuts import render, get_object_or_404, redirect


def upload_policy(request):
    if request.method == "POST":
        form = PolicyUploadForm(request.POST, request.FILES)
        if form.is_valid():
            return _extracted_from_upload_policy_5(form, request)
    else:
        form = PolicyUploadForm()

    return render(request, "ocr_app/upload.html", {"form": form})


def _extracted_from_upload_policy_5(form, request):
    insurance_company = form.cleaned_data["insurance_company"]
    zip_file = form.cleaned_data["zip_file"]
    print(insurance_company)

    # Step 1 — Save ZIP
    zip_path = save_zip_file(zip_file)

    # Step 2 — Extract PDFs
    pdf_files, zip_errors, extract_dir = extract_zip_file(zip_path)

    print("##############Errors - ", zip_errors)

    ocr_results = []

    # Step 3 — OCR Loop
    for pdf in pdf_files:
        raw_text, ocr_errors, log_path = extract_text_from_pdf(pdf)

        # only preview
        preview = f"{raw_text[:500]} ..." if raw_text else "NO TEXT EXTRACTED"

        print(raw_text)
        # temporary placeholder (actual mapping step later)
        policy_obj = Policy()
        policy_obj.raw_text = raw_text  # add new field later if needed
        policy_obj.status = "Extracted"
        policy_obj.save()

        ocr_results.append(
            {
                "pdf": pdf,
                "text": preview,
                "log_file": log_path,
                "errors": ocr_errors,
            }
        )

    context = {
        "pdf_files": pdf_files,
        "zip_errors": zip_errors,
        "ocr_results": ocr_results,
    }

    return render(request, "ocr_app/ocr_result.html", context)


def policy_list(request):
    query = request.GET.get("q")
    status_filter = request.GET.get("status")
    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")
    sort_by = request.GET.get("sort", "-created_at")  # default latest first

    policies = Policy.objects.all()

    # SEARCH
    if query:
        policies = policies.filter(
            Q(customer_name__icontains=query)
            | Q(policy_number__icontains=query)
            | Q(registration_number__icontains=query)
        )

    # STATUS FILTER
    if status_filter:
        policies = policies.filter(status=status_filter)

    # DATE RANGE FILTER
    if start_date:
        policies = policies.filter(start_date__gte=start_date)
    if end_date:
        policies = policies.filter(end_date__lte=end_date)

    # SORTING
    if sort_by:
        policies = policies.order_by(sort_by)

    # PAGINATION
    paginator = Paginator(policies, 10)  # 10 per page
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "policies": page_obj,
        "query": query,
        "status_filter": status_filter,
        "start_date": start_date,
        "end_date": end_date,
        "sort": sort_by,
    }
    return render(request, "ocr_app/policy_list.html", context)


def policy_detail(request, policy_id):
    policy = get_object_or_404(Policy, id=policy_id)
    critical_fields = ["customer_name", "policy_number", "start_date", "end_date"]

    if request.method == "POST":
        form = PolicyForm(request.POST, instance=policy)
        if form.is_valid():
            form.save()
            return redirect("policy_detail", policy_id=policy_id)
    else:
        form = PolicyForm(instance=policy)

    # Missing fields highlighter
    missing = []
    missing.extend(field for field in critical_fields if not getattr(policy, field))
    return render(
        request,
        "policy_detail.html",
        {"form": form, "policy": policy, "missing": missing},
    )


def review_console(request):

    policies = Policy.objects.filter(
        status__in=["Needs Review", "OCR Failed", "Partial Extraction"]
    ).order_by("-created_at")

    return render(request, "ocr_app/review_console.html", {"policies": policies})


def mark_reviewed(request, pk):
    policy = Policy.objects.get(id=pk)
    policy.status = "Extracted"
    policy.reviewed_by = (
        request.user.username if request.user.is_authenticated else "Admin"
    )
    policy.reviewed_at = timezone.now()
    policy.save()

    messages.success(request, "Policy marked as reviewed.")
    return redirect("review_console")


def ocr_logs_list(request):
    """
    List OCR logs with search, filter by level / success, date range, policy.
    """
    q = request.GET.get("q", "")
    level = request.GET.get("level", "")
    success = request.GET.get("success", "")
    policy_id = request.GET.get("policy", "")
    date_from = request.GET.get("from", "")
    date_to = request.GET.get("to", "")

    qs = OCRLog.objects.select_related("policy").all().order_by("-created_at")

    if q:
        qs = qs.filter(
            Q(filename__icontains=q)
            | Q(raw_text_snippet__icontains=q)
            | Q(errors__icontains=q)
        )

    if level:
        qs = qs.filter(level=level)

    if success in ["1", "0"]:
        qs = qs.filter(ocr_success=(success == "1"))

    if policy_id:
        qs = qs.filter(policy__id=policy_id)

    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    paginator = Paginator(qs, 25)
    page = request.GET.get("page")
    logs = paginator.get_page(page)

    # small list of policies for quick filter dropdown
    policies = Policy.objects.order_by("-created_at")[:50]

    return render(
        request,
        "ocr_app/ocr_logs.html",
        {
            "logs": logs,
            "q": q,
            "level": level,
            "success": success,
            "policies": policies,
            "policy_id": policy_id,
            "date_from": date_from,
            "date_to": date_to,
        },
    )


def ocr_log_detail(request, pk):
    log = get_object_or_404(OCRLog, pk=pk)
    # try to open full log file if exists
    full_text = None
    if log.full_log_path:
        full_path = os.path.join(settings.MEDIA_ROOT, log.full_log_path)
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                full_text = f.read()
        except Exception:
            full_text = None

    return render(
        request, "ocr_app/ocr_log_detail.html", {"log": log, "full_text": full_text}
    )


def download_log_file(request, pk):
    log = get_object_or_404(OCRLog, pk=pk)
    if not log.full_log_path:
        raise Http404("No log file available")
    full_path = os.path.join(settings.MEDIA_ROOT, log.full_log_path)
    if not os.path.exists(full_path):
        raise Http404("Log file missing on disk")
    return FileResponse(
        open(full_path, "rb"), as_attachment=True, filename=os.path.basename(full_path)
    )


def download_log(request, filename):
    safe_filename = os.path.basename(filename)

    log_dir = os.path.join(settings.MEDIA_ROOT, "ocr_logs")
    file_path = os.path.join(log_dir, safe_filename)

    if not os.path.exists(file_path):
        raise Http404("Log file not found")

    return FileResponse(
        open(file_path, "rb"), as_attachment=True, filename=safe_filename
    )


def ocr_logs_export_csv(request):
    """
    Export current filtered logs to CSV.
    Use same GET params as ocr_logs_list.
    """
    # reuse list view filters
    q = request.GET.get("q", "")
    level = request.GET.get("level", "")
    success = request.GET.get("success", "")
    policy_id = request.GET.get("policy", "")
    date_from = request.GET.get("from", "")
    date_to = request.GET.get("to", "")

    qs = OCRLog.objects.select_related("policy").all().order_by("-created_at")
    if q:
        qs = qs.filter(
            Q(filename__icontains=q)
            | Q(raw_text_snippet__icontains=q)
            | Q(errors__icontains=q)
        )
    if level:
        qs = qs.filter(level=level)
    if success in ["1", "0"]:
        qs = qs.filter(ocr_success=(success == "1"))
    if policy_id:
        qs = qs.filter(policy__id=policy_id)
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    # Build CSV response
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="ocr_logs_export.csv"'

    writer = csv.writer(response)
    writer.writerow(
        [
            "id",
            "policy_id",
            "policy_insured_name",
            "filename",
            "ocr_success",
            "level",
            "errors",
            "raw_text_snippet",
            "full_log_path",
            "created_at",
        ]
    )

    for log in qs:
        writer.writerow(
            [
                log.id,
                log.policy.id if log.policy else "",
                smart_str(log.policy.insured_name) if log.policy else "",
                log.filename or "",
                "1" if log.ocr_success else "0",
                log.level,
                (log.errors or "").replace("\n", "; "),
                (log.raw_text_snippet or "").replace("\n", " "),
                log.full_log_path or "",
                log.created_at.isoformat(),
            ]
        )

    return response
