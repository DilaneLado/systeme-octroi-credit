from rest_framework import serializers

from .models import DemandeCredit, ProduitCredit


class ProduitCreditSerializer(serializers.ModelSerializer):
    etablissement_nom = serializers.CharField(source="etablissement.nom", read_only=True)

    class Meta:
        model = ProduitCredit
        fields = [
            "id", "etablissement", "etablissement_nom", "nom", "type_produit",
            "duree_min_mois", "duree_max_mois", "taux_annuel", "assurance_obligatoire",
        ]


class DemandeCreditSerializer(serializers.ModelSerializer):
    client_nom = serializers.CharField(source="client.nom_complet", read_only=True)
    produit_nom = serializers.CharField(source="produit.nom", read_only=True)
    etablissement_nom = serializers.CharField(source="produit.etablissement.nom", read_only=True)

    def validate(self, attrs):
        client = attrs.get("client", getattr(self.instance, "client", None))
        product = attrs.get("produit", getattr(self.instance, "produit", None))
        if client and product and client.etablissement_id != product.etablissement_id:
            raise serializers.ValidationError({
                "client": "Le produit choisi doit appartenir à la banque rattachée au client."
            })
        received = attrs.get("pieces_recues", getattr(self.instance, "pieces_recues", []))
        if not isinstance(received, list) or any(not isinstance(item, str) for item in received):
            raise serializers.ValidationError({"pieces_recues": "La liste des pièces reçues doit contenir des noms de pièces."})
        specific = attrs.get("donnees_specifiques", getattr(self.instance, "donnees_specifiques", {}))
        if not isinstance(specific, dict):
            raise serializers.ValidationError({"donnees_specifiques": "Les informations spécifiques doivent être un objet."})
        return attrs

    class Meta:
        model = DemandeCredit
        fields = [
            "id", "reference", "client", "client_nom", "produit", "produit_nom",
            "etablissement_nom", "montant_demande", "duree_mois", "statut", "cree_le",
            "etat_pieces", "pieces_recues", "donnees_specifiques",
        ]
        read_only_fields = ["id", "reference", "statut", "etat_pieces", "cree_le"]

    def create(self, validated_data):
        last_id = DemandeCredit.objects.order_by("-id").values_list("id", flat=True).first() or 0
        validated_data["reference"] = f"DEM-{last_id + 1:06d}"
        return super().create(validated_data)
