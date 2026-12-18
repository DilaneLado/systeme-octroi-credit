from rest_framework.test import APITestCase
from rest_framework import status

from .models import Client


class ClientApiTests(APITestCase):
    def test_create_and_list_client(self):
        response = self.client.post("/api/clients/", {
            "nom_complet": "Client Test",
            "profil": Client.Profil.FONCTIONNAIRE,
            "employeur": "Administration test",
            "revenu_mensuel": "350000.00",
            "charges_mensuelles": "50000.00",
            "ville": "Yaoundé",
            "anciennete_emploi_mois": 24,
            "anciennete_domiciliation_mois": 12,
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Client.objects.count(), 1)
        listed = self.client.get("/api/clients/")
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(listed.data[0]["nom_complet"], "Client Test")
