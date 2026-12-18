from django.db.models import Count
from rest_framework.response import Response
from rest_framework.views import APIView

from clients.models import Client
from credits.models import DemandeCredit


class TableauDeBordView(APIView):
    def get(self, request):
        statuses = dict(
            DemandeCredit.objects.values_list("statut").annotate(total=Count("id"))
        )
        return Response({
            "clients": Client.objects.count(),
            "demandes": DemandeCredit.objects.count(),
            "favorables": statuses.get(DemandeCredit.Statut.FAVORABLE, 0),
            "a_examiner": statuses.get(DemandeCredit.Statut.A_EXAMINER, 0),
            "defavorables": statuses.get(DemandeCredit.Statut.DEFAVORABLE, 0),
            "en_attente": statuses.get(DemandeCredit.Statut.EN_ATTENTE, 0),
        })
