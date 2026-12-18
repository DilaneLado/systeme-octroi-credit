from rest_framework.test import APITestCase
from rest_framework import status

from clients.models import Client
from etablissements.models import EtablissementFinancier
from .models import DemandeCredit, ProduitCredit


class DemandeCreditApiTests(APITestCase):
    def test_create_demand_generates_reference_and_persists(self):
        client = Client.objects.create(nom_complet="Awa Test", profil=Client.Profil.PRIVE)
        bank = EtablissementFinancier.objects.create(nom="Banque Test")
        product = ProduitCredit.objects.create(
            etablissement=bank, nom="Crédit Test", type_produit=ProduitCredit.TypeProduit.CONSOMMATION,
            duree_max_mois=24,
        )
        response = self.client.post("/api/demandes/", {
            "client": client.pk, "produit": product.pk,
            "montant_demande": "500000.00", "duree_mois": 12,
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(DemandeCredit.objects.count(), 1)
        self.assertTrue(response.data["reference"].startswith("DEM-"))
