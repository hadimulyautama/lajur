"""Real URL set is present but unreachable behind the fixed unready boundary."""
from django.urls import include,path
urlpatterns=[path('',include('django_runtime.urls'))]
