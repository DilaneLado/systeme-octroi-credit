from rest_framework import serializers

from .models import EtablissementFinancier


class EtablissementSerializer(serializers.ModelSerializer):
    class Meta:
        model = EtablissementFinancier
        fields = ["id", "nom", "sigle", "type_etablissement", "ville"]
