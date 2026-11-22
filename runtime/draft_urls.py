"""Only the draft pilot and its identity/static routes are registered."""
from django.urls import path
from django_runtime import views
from draft_views import collection, detail

urlpatterns=[path('manual-drafts',collection),path('manual-drafts/<uuid:draft_id>',detail),
             path('login',views.login_view),path('logout',views.logout_view),
             path('companies',views.companies_view),path('companies/switch',views.switch_company),
             path('account/profile',views.profile_view),
             path('static/django_runtime/<str:name>',views.native_static_view),
             path('static/<str:name>',views.static_view)]
