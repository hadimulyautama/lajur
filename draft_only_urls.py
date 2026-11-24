"""The explicitly supported nonposting staff routes only."""
from django.urls import path
from hosted_profile import views, draft_views, readiness

urlpatterns = [
    path('login',views.login), path('logout',views.logout),
    path('companies',views.companies), path('companies/switch',views.switch),
    path('',views.landing), path('manual-drafts',draft_views.collection),
    path('manual-drafts/<uuid:draft_id>',draft_views.detail),
    path('ready',readiness.ready),
]
