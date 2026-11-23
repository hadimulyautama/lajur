from django.urls import path
from . import views, draft_views

urlpatterns = [path("login", views.login), path("logout", views.logout), path("companies", views.companies), path("companies/switch", views.switch), path("", views.landing)]
urlpatterns += [path('manual-drafts', draft_views.collection), path('manual-drafts/<uuid:draft_id>', draft_views.detail)]
