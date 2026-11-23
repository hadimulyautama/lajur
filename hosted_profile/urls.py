from django.urls import path
from . import views

urlpatterns = [path("login", views.login), path("logout", views.logout), path("companies", views.companies), path("companies/switch", views.switch), path("", views.landing)]
