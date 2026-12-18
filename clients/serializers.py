from rest_framework import serializers

from .models import Client


class ClientSerializer(serializers.ModelSerializer):
    etablissement_nom = serializers.CharField(source="etablissement.nom", read_only=True, allow_null=True)

    class Meta:
        model = Client
        fields = [
            "id", "nom_complet", "etablissement", "etablissement_nom", "profil", "employeur", "revenu_mensuel",
            "charges_mensuelles", "ville", "anciennete_emploi_mois",
            "anciennete_domiciliation_mois", "cree_le",
        ]
        read_only_fields = ["id", "cree_le"]
        extra_kwargs = {"etablissement": {"required": True, "allow_null": False}}

    def validate_etablissement(self, value):
        if value is None:
            raise serializers.ValidationError("Chaque client doit être rattaché à un établissement financier.")
        if self.instance and self.instance.demandes.exists() and self.instance.etablissement_id != value.id:
            raise serializers.ValidationError("La banque d’un client ayant des demandes enregistrées ne peut pas être modifiée.")
        return value
