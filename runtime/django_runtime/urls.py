from django.urls import path, re_path

from . import api_views, asset_job_views, company_profile_views, job_views, views, manual_draft_views

urlpatterns = [
    path("manual-drafts", manual_draft_views.collection),
    path("manual-drafts/<uuid:draft_id>", manual_draft_views.detail),
    path("login", views.login_view),
    path("logout", views.logout_view),
    path("companies", views.companies_view),
    path("companies/create", views.create_company_view),
    path("companies/switch", views.switch_company),
    path("company/users", views.members_view),
    path("company/roles", views.members_view),
    path("settings/company", company_profile_views.company_profile_view),
    path("settings/api", api_views.api_settings),
    re_path(r"^api/v1/(?P<resource>.*)$", api_views.api_dispatch),
    path("settings/company/history/<int:revision>", company_profile_views.company_profile_history),
    path("settings/company/logo/<uuid:identity>", company_profile_views.company_logo_view),
    path("assets/automation", asset_job_views.asset_automation),
    path("company/jobs", job_views.jobs_view),
    path("company/jobs/<uuid:identity>/retry", job_views.retry_job_view),
    path("notifications", job_views.inbox_view),
    path("notifications/<uuid:identity>/read", job_views.inbox_read_view),
    path("account/profile", views.profile_view),
    path("account/password", views.password_view),
    path("health", views.health_view),
    path("static/django_runtime/<str:name>", views.native_static_view),
    path("static/<str:name>", views.static_view),
    re_path(r"^(?P<path>.*)$", views.domain_bridge),
]
