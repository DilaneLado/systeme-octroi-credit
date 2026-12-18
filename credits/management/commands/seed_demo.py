from django.core.management.base import BaseCommand

from clients.models import Client
from credits.models import DemandeCredit, ProduitCredit
from etablissements.models import EtablissementFinancier
from frontend.data import CLIENTS, DEMANDES
from frontend.knowledge_base import (
    establishments,
    load_knowledge_base,
    products_for_establishment,
)


PRODUCT_TYPES = {
    "CreditScolaire": ProduitCredit.TypeProduit.SCOLAIRE,
    "CreditConsommation": ProduitCredit.TypeProduit.CONSOMMATION,
    "CreditAutomobile": ProduitCredit.TypeProduit.AUTOMOBILE,
    "CreditImmobilier": ProduitCredit.TypeProduit.IMMOBILIER,
}


class Command(BaseCommand):
    help = "Charge les établissements et produits OWL ainsi que des clients/demandes fictifs."

    def handle(self, *args, **options):
        kb = load_knowledge_base()
        institution_objects = {}
        for ontology_id, label in establishments(kb):
            acronym = "".join(word[0] for word in label.split() if word[:1].isalpha())[:12].upper()
            institution_objects[ontology_id], _ = EtablissementFinancier.objects.update_or_create(
                nom=label,
                defaults={"sigle": acronym, "type_etablissement": "banque" if "Bank" in label or "Cameroun" in label else "microfinance"},
            )

        products_by_ontology_id = {}
        for ontology_bank, bank in institution_objects.items():
            for product in products_for_establishment(kb, ontology_bank):
                category = PRODUCT_TYPES.get(product["type"], ProduitCredit.TypeProduit.AUTRE)
                product_obj, _ = ProduitCredit.objects.update_or_create(
                    etablissement=bank,
                    nom=product["name"],
                    defaults={
                        "type_produit": category,
                        "duree_min_mois": product["months_min"],
                        "duree_max_mois": product["months_max"],
                        "taux_annuel": product["annual_rate"] or None,
                        "assurance_obligatoire": product["insurance_required"],
                    },
                )
                products_by_ontology_id[product["id"]] = product_obj

        clients_by_demo_id = {}
        for source in CLIENTS:
            profile = Client.Profil.FONCTIONNAIRE if source["profil"] == "Fonctionnaire" else Client.Profil.PRIVE
            client, _ = Client.objects.update_or_create(
                nom_complet=source["nom"],
                defaults={
                    "profil": profile,
                    "employeur": source["employeur"],
                    "revenu_mensuel": source["revenu"],
                    "charges_mensuelles": source["charges"],
                    "ville": source["ville"],
                    "etablissement": institution_objects.get("Afriland_First_Bank"),
                    "anciennete_emploi_mois": 12,
                    "anciennete_domiciliation_mois": 6,
                },
            )
            clients_by_demo_id[source["id"]] = client

        afr = institution_objects.get("Afriland_First_Bank")
        afr_products = list(afr.produits.all()) if afr else []
        for source in DEMANDES:
            product_name = source["produit"].replace("Crédit ", "").lower()
            match = next((p for p in afr_products if product_name.split()[0] in p.nom.lower()), None)
            if match is None and afr_products:
                match = afr_products[0]
            if not match:
                continue
            DemandeCredit.objects.update_or_create(
                reference=source["id"],
                defaults={
                    "client": clients_by_demo_id[source["client_id"]],
                    "produit": match,
                    "montant_demande": source["montant"],
                    "duree_mois": source["duree"],
                    "statut": DemandeCredit.Statut.EN_ATTENTE,
                },
            )

        self.stdout.write(self.style.SUCCESS(
            f"Données prêtes : {EtablissementFinancier.objects.count()} établissements, "
            f"{ProduitCredit.objects.count()} produits, {Client.objects.count()} clients, "
            f"{DemandeCredit.objects.count()} demandes."
        ))
