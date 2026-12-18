from rest_framework import serializers

from .models import AnalyseCredit


class AnalyseCreditSerializer(serializers.ModelSerializer):
    reference_demande = serializers.CharField(source="demande.reference", read_only=True)
    client_nom = serializers.CharField(source="demande.client.nom_complet", read_only=True)
    produit_nom = serializers.CharField(source="demande.produit.nom", read_only=True)
    etablissement_nom = serializers.CharField(source="demande.produit.etablissement.nom", read_only=True)

    class Meta:
        model = AnalyseCredit
        fields = [
            "id", "demande", "reference_demande", "recommandation",
            "mensualite_estimee", "explication", "resultats_regles", "cree_le",
            "client_nom", "produit_nom", "etablissement_nom", "decision_agent",
            "agent_validateur", "commentaire_agent", "pieces_demandees", "validee_le",
        ]
        read_only_fields = ["id", "reference_demande", "recommandation", "mensualite_estimee", "explication", "resultats_regles", "cree_le", "client_nom", "produit_nom", "etablissement_nom", "decision_agent", "agent_validateur", "commentaire_agent", "pieces_demandees", "validee_le"]
