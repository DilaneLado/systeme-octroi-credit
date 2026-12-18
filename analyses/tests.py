from rest_framework.test import APITestCase
from rest_framework import status

from clients.models import Client
from credits.models import DemandeCredit, ProduitCredit
from etablissements.models import EtablissementFinancier
from .models import AnalyseCredit


class AnalyseApiTests(APITestCase):
    def test_save_analysis_persists_explanation_and_updates_request_status(self):
        client = Client.objects.create(nom_complet="Test Analyse", profil=Client.Profil.PRIVE)
        bank = EtablissementFinancier.objects.create(nom="Banque Analyse")
        product = ProduitCredit.objects.create(etablissement=bank, nom="Produit Test")
        demand = DemandeCredit.objects.create(
            reference="DEM-TEST-ANALYSE", client=client, produit=product,
            montant_demande="300000", duree_mois=12,
        )
        response = self.client.post("/api/analyses/enregistrer/", {
            "demande": demand.pk,
            "recommandation": AnalyseCredit.Recommandation.A_EXAMINER,
            "mensualite_estimee": "28000.50",
            "explication": "R4 reste à vérifier.",
            "resultats_regles": [{"Règle": "R4", "Résultat": "Non évaluée"}],
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(AnalyseCredit.objects.count(), 1)
        demand.refresh_from_db()
        self.assertEqual(demand.statut, DemandeCredit.Statut.A_EXAMINER)
