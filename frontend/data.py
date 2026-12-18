"""Jeu de données entièrement fictif pour le prototype Streamlit."""

CLIENTS = [
    {
        "id": 1,
        "nom": "Amina Nguemo",
        "profil": "Fonctionnaire",
        "employeur": "Direction régionale de la Santé",
        "revenu": 485_000,
        "charges": 95_000,
        "ville": "Yaoundé",
    },
    {
        "id": 2,
        "nom": "Samuel Tchoumi",
        "profil": "Salarié du privé",
        "employeur": "Entreprise Horizon (fictive)",
        "revenu": 360_000,
        "charges": 120_000,
        "ville": "Douala",
    },
    {
        "id": 3,
        "nom": "Grâce Mbarga",
        "profil": "Fonctionnaire",
        "employeur": "Établissement scolaire (fictif)",
        "revenu": 290_000,
        "charges": 105_000,
        "ville": "Bafoussam",
    },
    {
        "id": 4,
        "nom": "David Fonkou",
        "profil": "Salarié du privé",
        "employeur": "Atelier Central (fictif)",
        "revenu": 620_000,
        "charges": 110_000,
        "ville": "Douala",
    },
    {
        "id": 5,
        "nom": "Léonie Essomba",
        "profil": "Fonctionnaire",
        "employeur": "Mairie de démonstration",
        "revenu": 410_000,
        "charges": 80_000,
        "ville": "Yaoundé",
    },
]

ETABLISSEMENTS = [
    "Établissement Démo Centre",
    "Coopérative Démo Littoral",
    "Institution Démo Ouest",
]

DEMANDES = [
    {
        "id": "DEM-2026-001",
        "client_id": 1,
        "produit": "Crédit scolaire",
        "etablissement": ETABLISSEMENTS[0],
        "montant": 1_200_000,
        "duree": 24,
        "statut": "À examiner",
    },
    {
        "id": "DEM-2026-002",
        "client_id": 2,
        "produit": "Crédit consommation",
        "etablissement": ETABLISSEMENTS[1],
        "montant": 900_000,
        "duree": 18,
        "statut": "Favorable",
    },
    {
        "id": "DEM-2026-003",
        "client_id": 3,
        "produit": "Crédit automobile",
        "etablissement": ETABLISSEMENTS[2],
        "montant": 2_500_000,
        "duree": 36,
        "statut": "Défavorable",
    },
    {
        "id": "DEM-2026-004",
        "client_id": 4,
        "produit": "Crédit immobilier",
        "etablissement": ETABLISSEMENTS[0],
        "montant": 8_000_000,
        "duree": 60,
        "statut": "En attente",
    },
]
