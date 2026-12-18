from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import DemandeCreditViewSet, ProduitCreditViewSet, SimulerReceptionPiecesView

router = DefaultRouter()
router.register("produits", ProduitCreditViewSet, basename="produit-credit")
router.register("", DemandeCreditViewSet, basename="demande-credit")
urlpatterns = [
    path("<int:demande_id>/simuler-reception-pieces/", SimulerReceptionPiecesView.as_view(), name="simuler-reception-pieces"),
    *router.urls,
]
