from django.db import models

from credits.models import DemandeCredit


class AnalyseCredit(models.Model):
    class Recommandation(models.TextChoices):
        FAVORABLE = "favorable", "Favorable (proposition)"
        ATTENTE = "attente_documents", "En attente de pièces"
        A_EXAMINER = "a_examiner", "À examiner par un agent"
        DEFAVORABLE = "defavorable", "Défavorable (proposition)"

    class DecisionAgent(models.TextChoices):
        FAVORABLE = "favorable", "Accorder"
        DEFAVORABLE = "defavorable", "Refuser"
        ATTENTE_DOCUMENTS = "attente_documents", "Demander des pièces complémentaires"

    demande = models.ForeignKey(DemandeCredit, on_delete=models.CASCADE, related_name="analyses")
    recommandation = models.CharField(max_length=24, choices=Recommandation.choices)
    mensualite_estimee = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    explication = models.TextField()
    resultats_regles = models.JSONField(default=list)
    cree_le = models.DateTimeField(auto_now_add=True)
    decision_agent = models.CharField(max_length=24, choices=DecisionAgent.choices, null=True, blank=True)
    agent_validateur = models.CharField(max_length=120, blank=True)
    commentaire_agent = models.TextField(blank=True)
    pieces_demandees = models.JSONField(default=list, blank=True)
    validee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Analyse {self.demande.reference} ({self.get_recommandation_display()})"
