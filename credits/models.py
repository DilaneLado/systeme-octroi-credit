from django.db import models

from clients.models import Client
from etablissements.models import EtablissementFinancier


class ProduitCredit(models.Model):
    class TypeProduit(models.TextChoices):
        SCOLAIRE = "scolaire", "Crédit scolaire"
        CONSOMMATION = "consommation", "Crédit consommation"
        AUTOMOBILE = "automobile", "Crédit automobile"
        IMMOBILIER = "immobilier", "Crédit immobilier"
        AUTRE = "autre", "Autre"

    etablissement = models.ForeignKey(EtablissementFinancier, on_delete=models.CASCADE, related_name="produits")
    nom = models.CharField(max_length=180)
    type_produit = models.CharField(max_length=20, choices=TypeProduit.choices, default=TypeProduit.AUTRE)
    duree_min_mois = models.PositiveSmallIntegerField(default=0)
    duree_max_mois = models.PositiveSmallIntegerField(default=0)
    taux_annuel = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    assurance_obligatoire = models.BooleanField(default=False)

    class Meta:
        ordering = ["etablissement__nom", "nom"]
        constraints = [models.UniqueConstraint(fields=["etablissement", "nom"], name="unique_product_per_institution")]

    def __str__(self):
        return f"{self.etablissement}: {self.nom}"


class DemandeCredit(models.Model):
    class EtatPieces(models.TextChoices):
        NON_RECUES = "non_recues", "Aucune pièce reçue"
        INCOMPLETES = "incompletes", "Dossier reçu incomplet"
        COMPLETES = "completes", "Dossier complet reçu"

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente"
        FAVORABLE = "favorable", "Accord validé par l’agent"
        A_EXAMINER = "a_examiner", "En attente de validation par l’agent"
        DEFAVORABLE = "defavorable", "Refus validé par l’agent"
        ATTENTE_DOCUMENTS = "attente_documents", "Pièces complémentaires demandées"

    reference = models.CharField(max_length=30, unique=True)
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="demandes")
    produit = models.ForeignKey(ProduitCredit, on_delete=models.PROTECT, related_name="demandes")
    montant_demande = models.DecimalField(max_digits=14, decimal_places=2)
    duree_mois = models.PositiveSmallIntegerField()
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)
    etat_pieces = models.CharField(max_length=16, choices=EtatPieces.choices, null=True, blank=True)
    pieces_recues = models.JSONField(default=list, blank=True)
    donnees_specifiques = models.JSONField(default=dict, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le"]

    def __str__(self):
        return self.reference
