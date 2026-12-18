# systeme-octroi-credit
Développement d’un système intelligent d’octroi et d’analyse de crédit pour centraliser les demandes, gérer les clients et établissements financiers, collecter les justificatifs, analyser les dossiers selon les règles métier de chaque institution et automatiser l’évaluation, le suivi et la décision des demandes de crédit en toute transparence IA.  

## Prototype Streamlit (données fictives)

L'interface de démonstration se trouve dans `frontend/`. Elle présente un tableau de bord, les clients, les demandes et une simulation d'analyse. Lorsque Django est démarré, les clients et demandes sont lus et enregistrés dans MySQL par l'API ; sinon, Streamlit utilise des données locales temporaires.

Le fichier `ontologie/ontology/octroi_credit_complet_faits.owl` est chargé directement par `frontend/knowledge_base.py`. Chaque client est rattaché à une banque ; les produits proposés lors de la création d’une demande sont filtrés selon cette banque. L’API refuse également une demande qui associerait le client au produit d’un autre établissement. Le moteur Python interprète une partie des règles déclarées dans l’ontologie (R1, R2, R3, R5 et R6) ; R4 (barème de remboursement) et R7 (garanties) ne sont pas évaluées. Ces recommandations restent indicatives et ne constituent pas des décisions bancaires.

La configuration locale MySQL se trouve dans `.env` (non versionné). Pour une nouvelle installation, copie `.env.example` vers `.env` et renseigne l'utilisateur et le mot de passe MySQL. La base `octroi_credit_db` doit exister.

Depuis la racine du projet, installe les dépendances, crée le schéma, charge les données de démonstration et démarre Django :

```bash
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000
```

Dans un second terminal, démarre Streamlit :

```bash
source venv/bin/activate
streamlit run frontend/app.py
```

L'interface s'ouvre généralement à `http://localhost:8501`. Quand Django est en marche, les écrans clients et demandes lisent et écrivent dans MySQL par l'API REST. La liste des demandes affiche un statut coloré et un bouton pour ouvrir directement l'analyse, la validation ou le suivi des pièces. Les pages « Analyser une demande » et « Valider une recommandation » séparent la préanalyse de la décision finale de l’agent. Si l’agent demande des pièces, il les choisit ; la page « Suivi des pièces » simule leur absence, leur réception incomplète ou leur réception complète. Dans ce dernier cas, le dossier revient en attente d’analyse. Aucun fichier n’est réellement téléversé. Le statut final apparaît dans « Clients » pour le dossier correspondant. Après `migrate`, les anciens clients de la base sont conservés sans rattachement automatique : attribue-leur leur banque dans l’interface Django Admin avant de créer de nouvelles demandes. Le jeu de démonstration attribue ses clients fictifs à Afriland. Le moteur de règles reste interprété côté Streamlit et la validation d'agent n'est pas encore protégée par une authentification. `seed_demo` insère uniquement des données fictives : ne le lance pas sur une base qui contient des dossiers réels.

Endpoints principaux : `/api/clients/`, `/api/etablissements/`, `/api/demandes/`, `/api/demandes/produits/`, `/api/demandes/<id>/simuler-reception-pieces/`, `/api/analyses/`, `/api/analyses/enregistrer/`, `/api/analyses/<id>/valider/` et `/api/tableau-de-bord/`.
