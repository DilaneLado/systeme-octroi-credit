from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ReadOnlyModelViewSet
from django.db import transaction
from django.utils import timezone

from credits.models import DemandeCredit
from .models import AnalyseCredit
from .serializers import AnalyseCreditSerializer


class AnalyseCreditViewSet(ReadOnlyModelViewSet):
    queryset = AnalyseCredit.objects.select_related(
        "demande", "demande__client", "demande__produit", "demande__produit__etablissement"
    ).all()
    serializer_class = AnalyseCreditSerializer


class LancerAnalyseView(APIView):
    """Enregistre la proposition de l'analyse, en attente de validation humaine."""

    def post(self, request):
        demande_id = request.data.get("demande")
        recommendation = request.data.get("recommandation")
        allowed = {choice for choice, _ in AnalyseCredit.Recommandation.choices}
        if not demande_id or recommendation not in allowed:
            return Response(
                {"detail": "Une demande et une recommandation valide sont requises."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            demande = DemandeCredit.objects.get(pk=demande_id)
        except (DemandeCredit.DoesNotExist, ValueError, TypeError):
            return Response({"detail": "Demande introuvable."}, status=status.HTTP_404_NOT_FOUND)
        if demande.statut != DemandeCredit.Statut.EN_ATTENTE:
            return Response(
                {"detail": "Cette demande n’est plus en attente d’analyse."},
                status=status.HTTP_409_CONFLICT,
            )

        analyse = AnalyseCredit.objects.create(
            demande=demande,
            recommandation=recommendation,
            mensualite_estimee=request.data.get("mensualite_estimee") or None,
            explication=request.data.get("explication", "Proposition de démonstration."),
            resultats_regles=request.data.get("resultats_regles", []),
        )
        demande.statut = DemandeCredit.Statut.A_EXAMINER
        demande.save(update_fields=["statut"])
        return Response(AnalyseCreditSerializer(analyse).data, status=status.HTTP_201_CREATED)


class ValiderAnalyseView(APIView):
    """Enregistre la décision finale prise par l'agent et met à jour le dossier."""

    @transaction.atomic
    def post(self, request, analyse_id):
        try:
            analyse = AnalyseCredit.objects.select_for_update().select_related("demande").get(pk=analyse_id)
        except AnalyseCredit.DoesNotExist:
            return Response({"detail": "Analyse introuvable."}, status=status.HTTP_404_NOT_FOUND)

        if analyse.decision_agent:
            return Response({"detail": "Cette analyse a déjà été validée."}, status=status.HTTP_409_CONFLICT)

        decision = request.data.get("decision_agent")
        allowed = {choice for choice, _ in AnalyseCredit.DecisionAgent.choices}
        if decision not in allowed:
            return Response({"detail": "Choisis une décision valide de l’agent."}, status=status.HTTP_400_BAD_REQUEST)
        agent_name = str(request.data.get("agent_validateur", "")).strip()
        if not agent_name:
            return Response({"detail": "Le nom de l’agent validateur est requis."}, status=status.HTTP_400_BAD_REQUEST)

        status_map = {
            AnalyseCredit.DecisionAgent.FAVORABLE: DemandeCredit.Statut.FAVORABLE,
            AnalyseCredit.DecisionAgent.DEFAVORABLE: DemandeCredit.Statut.DEFAVORABLE,
            AnalyseCredit.DecisionAgent.ATTENTE_DOCUMENTS: DemandeCredit.Statut.ATTENTE_DOCUMENTS,
        }
        analyse.decision_agent = decision
        analyse.agent_validateur = agent_name
        analyse.commentaire_agent = str(request.data.get("commentaire_agent", "")).strip()
        pieces_demandees = request.data.get("pieces_demandees", [])
        if not isinstance(pieces_demandees, list) or any(not isinstance(piece, str) for piece in pieces_demandees):
            return Response({"detail": "La liste des pièces demandées est invalide."}, status=status.HTTP_400_BAD_REQUEST)
        if decision == AnalyseCredit.DecisionAgent.ATTENTE_DOCUMENTS and not pieces_demandees:
            return Response({"detail": "Sélectionne au moins une pièce à demander au client."}, status=status.HTTP_400_BAD_REQUEST)
        analyse.pieces_demandees = pieces_demandees if decision == AnalyseCredit.DecisionAgent.ATTENTE_DOCUMENTS else []
        analyse.validee_le = timezone.now()
        analyse.save(update_fields=["decision_agent", "agent_validateur", "commentaire_agent", "pieces_demandees", "validee_le"])
        analyse.demande.statut = status_map[decision]
        analyse.demande.etat_pieces = DemandeCredit.EtatPieces.NON_RECUES if decision == AnalyseCredit.DecisionAgent.ATTENTE_DOCUMENTS else None
        analyse.demande.pieces_recues = []
        analyse.demande.save(update_fields=["statut", "etat_pieces", "pieces_recues"])
        return Response(AnalyseCreditSerializer(analyse).data, status=status.HTTP_200_OK)
