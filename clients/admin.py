from django.contrib import admin

from .models import Client


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("nom_complet", "etablissement", "profil", "ville")
    list_filter = ("etablissement", "profil", "ville")
    search_fields = ("nom_complet", "employeur")
