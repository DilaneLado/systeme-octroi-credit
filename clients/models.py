from django.db import models
from etablissements.models import EtablissementFinancier


class Client(models.Model):
    class Profil(models.TextChoices):
        FONCTIONNAIRE = "fonctionnaire", "Fonctionnaire"
        PRIVE = "salarie_prive", "Salarié du privé"
        INDEPENDANT = "independant", "Indépendant"

    nom_complet = models.CharField(max_length=160)
    # Nullable only to keep legacy records readable; the API requires a bank
    # for every newly created client.
    etablissement = models.ForeignKey(
        EtablissementFinancier,
        on_delete=models.PROTECT,
        related_name="clients",
        null=True,
        blank=True,
    )
    profil = models.CharField(max_length=24, choices=Profil.choices)
    employeur = models.CharField(max_length=180, blank=True)
    revenu_mensuel = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    charges_mensuelles = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    ville = models.CharField(max_length=100, blank=True)
    anciennete_emploi_mois = models.PositiveSmallIntegerField(default=0)
    anciennete_domiciliation_mois = models.PositiveSmallIntegerField(default=0)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nom_complet"]

    def __str__(self):
        return self.nom_complet
