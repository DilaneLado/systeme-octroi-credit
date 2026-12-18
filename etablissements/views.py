from rest_framework.viewsets import ReadOnlyModelViewSet

from .models import EtablissementFinancier
from .serializers import EtablissementSerializer


class EtablissementViewSet(ReadOnlyModelViewSet):
    queryset = EtablissementFinancier.objects.all()
    serializer_class = EtablissementSerializer
