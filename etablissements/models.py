from django.db import models


class EtablissementFinancier(models.Model):
    nom = models.CharField(max_length=160, unique=True)
    sigle = models.CharField(max_length=30, blank=True)
    type_etablissement = models.CharField(max_length=40, blank=True)
    ville = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["nom"]
        verbose_name = "établissement financier"
        verbose_name_plural = "établissements financiers"

    def __str__(self):
        return self.nom
