from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AnalyseCreditViewSet, LancerAnalyseView, ValiderAnalyseView

router = DefaultRouter()
router.register("", AnalyseCreditViewSet, basename="analyse-credit")
urlpatterns = [
    path("enregistrer/", LancerAnalyseView.as_view(), name="enregistrer-analyse"),
    path("<int:analyse_id>/valider/", ValiderAnalyseView.as_view(), name="valider-analyse"),
    *router.urls,
]
