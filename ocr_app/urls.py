from django.urls import path
from . import views

urlpatterns = [
    path("", views.policy_list, name="policy_list"),
    path("upload/", views.upload_policy, name="upload_policy"),
    path("policy/<int:pk>/", views.policy_detail, name="policy_detail"),
    path("policy/<uuid:policy_id>/", views.policy_detail, name="policy_detail"),
    path("review-console/", views.review_console, name="review_console"),
    path(
        "review-console/<int:pk>/mark-reviewed/",
        views.mark_reviewed,
        name="mark_reviewed",
    ),
    # OCR logs
    path("ocr-logs/", views.ocr_logs_list, name="ocr_logs_list"),
    path("ocr-logs/<int:pk>/", views.ocr_log_detail, name="ocr_log_detail"),
    path("ocr-logs/export/", views.ocr_logs_export_csv, name="ocr_logs_export_csv"),
    path("ocr-logs/download/<path:filename>/", views.download_log, name="download_log"),
    path(
        "ocr-logs/<int:pk>/download/", views.download_log_file, name="download_log_file"
    ),
]
