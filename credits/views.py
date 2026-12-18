from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet

from analyses.models import AnalyseCredit
from .models import DemandeCredit, ProduitCredit
from .serializers import DemandeCreditSerializer, ProduitCreditSerializer


class ProduitCreditViewSet(ReadOnlyModelViewSet):
    queryset = ProduitCredit.objects.select_related("etablissement").all()
    serializer_class = ProduitCreditSerializer


class DemandeCreditViewSet(ModelViewSet):
    queryset = DemandeCredit.objects.select_related("client", "produit", "produit__etablissement").all()
    serializer_class = DemandeCreditSerializer


class SimulerReceptionPiecesView(APIView):
    """Enregistre un état fictif de réception, sans téléverser de fichiers."""

    def post(self, request, demande_id):
        try:
            demande = DemandeCredit.objects.get(pk=demande_id)
        except DemandeCredit.DoesNotExist:
            return Response({"detail": "Demande introuvable."}, status=status.HTTP_404_NOT_FOUND)
        if demande.statut != DemandeCredit.Statut.ATTENTE_DOCUMENTS:
            return Response({"detail": "Cette demande n’attend pas de pièces complémentaires."}, status=status.HTTP_409_CONFLICT)

        analyse = demande.analyses.filter(
            decision_agent=AnalyseCredit.DecisionAgent.ATTENTE_DOCUMENTS
        ).first()
        demanded = analyse.pieces_demandees if analyse else []
        if not demanded:
            demanded = request.data.get("pieces_demandees", [])
            if not isinstance(demanded, list) or not demanded or any(not isinstance(x, str) for x in demanded):
                return Response({"detail": "Sélectionne les pièces à simuler pour cette ancienne demande."}, status=status.HTTP_400_BAD_REQUEST)
        state = request.data.get("etat_pieces")
        received = request.data.get("pieces_recues", [])
        allowed_states = {choice for choice, _ in DemandeCredit.EtatPieces.choices}
        if state not in allowed_states or not isinstance(received, list) or any(not isinstance(x, str) for x in received):
            return Response({"detail": "L’état ou la liste des pièces reçues est invalide."}, status=status.HTTP_400_BAD_REQUEST)
        if not set(received).issubset(set(demanded)):
            return Response({"detail": "Une pièce reçue ne figure pas dans la liste demandée."}, status=status.HTTP_400_BAD_REQUEST)
        if state == DemandeCredit.EtatPieces.NON_RECUES and received:
            return Response({"detail": "Aucune pièce reçue doit correspondre à une liste vide."}, status=status.HTTP_400_BAD_REQUEST)
        if state == DemandeCredit.EtatPieces.INCOMPLETES and (not received or set(received) == set(demanded)):
            return Response({"detail": "Pour ce scénario, indique au moins une pièce reçue et laisse-en une manquante."}, status=status.HTTP_400_BAD_REQUEST)
        if state == DemandeCredit.EtatPieces.COMPLETES and set(received) != set(demanded):
            return Response({"detail": "Le scénario complet exige toutes les pièces demandées."}, status=status.HTTP_400_BAD_REQUEST)

        demande.etat_pieces = state
        demande.pieces_recues = list(dict.fromkeys(demande.pieces_recues + received))
        if analyse and not analyse.pieces_demandees:
            analyse.pieces_demandees = demanded
            analyse.save(update_fields=["pieces_demandees"])
        if state == DemandeCredit.EtatPieces.COMPLETES:
            demande.statut = DemandeCredit.Statut.EN_ATTENTE
        demande.save(update_fields=["etat_pieces", "pieces_recues", "statut"])
        return Response(DemandeCreditSerializer(demande).data, status=status.HTTP_200_OK)
