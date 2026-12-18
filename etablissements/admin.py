from django.contrib import admin

from .models import EtablissementFinancier


@admin.register(EtablissementFinancier)
class EtablissementFinancierAdmin(admin.ModelAdmin):
    list_display = ("nom", "sigle", "type_etablissement", "ville")
    search_fields = ("nom", "sigle")
