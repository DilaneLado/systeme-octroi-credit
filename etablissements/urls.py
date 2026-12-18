from rest_framework.routers import DefaultRouter

from .views import EtablissementViewSet

router = DefaultRouter()
router.register("", EtablissementViewSet, basename="etablissement")
urlpatterns = router.urls
