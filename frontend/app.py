from copy import deepcopy
from html import escape
from math import pow

import pandas as pd
import plotly.express as px
import streamlit as st

from data import CLIENTS, DEMANDES, ETABLISSEMENTS
from api_client import (
    ApiUnavailable,
    create_client as api_create_client,
    create_demande as api_create_demande,
    get_clients as api_get_clients,
    get_demandes as api_get_demandes,
    get_analyses as api_get_analyses,
    get_etablissements as api_get_etablissements,
    get_produits as api_get_produits,
    save_analysis as api_save_analysis,
    validate_analysis as api_validate_analysis,
    simulate_document_receipt as api_simulate_document_receipt,
)
from knowledge_base import (
    establishments,
    load_knowledge_base,
    products_for_establishment,
    required_documents,
    rules_for_establishment,
    summarize,
)


KNOWLEDGE_BASE = load_knowledge_base()
ESTABLISHMENT_OPTIONS = establishments(KNOWLEDGE_BASE)
ESTABLISHMENT_LABELS = {label: key for key, label in ESTABLISHMENT_OPTIONS}
PIECES_DEMO = [
    "Pièce d’identité",
    "Bulletin de paie",
    "Attestation de travail",
    "Justificatif de domicile",
    "Relevé bancaire",
    "Justificatif d’activité",
]
API_CONNECTED = False
API_PRODUCTS = []
API_ANALYSES = []
API_ETABLISSEMENTS = []
try:
    API_CLIENTS = api_get_clients()
    API_DEMANDES = api_get_demandes()
    API_PRODUCTS = api_get_produits()
    API_ANALYSES = api_get_analyses()
    API_ETABLISSEMENTS = api_get_etablissements()
    API_CONNECTED = True
except ApiUnavailable:
    API_CLIENTS, API_DEMANDES, API_ETABLISSEMENTS = [], [], []


st.set_page_config(
    page_title="Octroi Crédit | Démonstrateur",
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
      html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
      .stApp { background: #f5f7fb; }
      [data-testid="stSidebar"] { background: #101b35; }
      [data-testid="stSidebar"] * { color: #edf2ff; }
      [data-testid="stSidebar"] [data-testid="stRadio"] label { padding: 7px 4px; }
      h1, h2, h3 { font-family: 'Manrope', sans-serif; color: #15213b; }
      .eyebrow { color: #63708a; text-transform: uppercase; font-size: .75rem; letter-spacing: .12em; font-weight: 700; }
      .hero { background: linear-gradient(120deg,#172746,#263f69); padding: 1.5rem 1.8rem; border-radius: 16px; color: white; margin-bottom: 1.1rem; }
      .hero h1 { color: white; margin: .25rem 0; }
      .hero p { color: #d2def4; margin-bottom: 0; }
      .note { background: #fff8e8; border-left: 4px solid #e7a93e; padding: .8rem 1rem; border-radius: 8px; color: #644a18; }
      div[data-testid="stMetric"] { background: white; border: 1px solid #e8ebf2; padding: 1rem; border-radius: 12px; }
    </style>
    """,
    unsafe_allow_html=True,
)

if "clients" not in st.session_state:
    st.session_state.clients = deepcopy(CLIENTS)
if "demandes" not in st.session_state:
    st.session_state.demandes = deepcopy(DEMANDES)

if API_CONNECTED:
    profile_names = {"fonctionnaire": "Fonctionnaire", "salarie_prive": "Salarié du privé", "independant": "Indépendant"}
    status_names = {
        "en_attente": "En attente d’analyse",
        "a_examiner": "Analyse approfondie par l’agent requise",
        "favorable": "Accord validé par l’agent",
        "defavorable": "Refus validé par l’agent",
        "attente_documents": "Pièces complémentaires demandées",
        "Favorable": "Favorable (exemple fictif)",
        "À examiner": "À examiner (exemple fictif)",
        "Défavorable": "Défavorable (exemple fictif)",
        "En attente": "En attente d’analyse",
    }
    st.session_state.clients = [
        {"id": c["id"], "nom": c["nom_complet"], "etablissement": c.get("etablissement_nom") or "Banque non attribuée", "profil": profile_names.get(c["profil"], c["profil"]),
         "employeur": c["employeur"], "revenu": float(c["revenu_mensuel"]), "charges": float(c["charges_mensuelles"]),
         "ville": c["ville"], "anciennete_emploi_mois": c["anciennete_emploi_mois"],
         "anciennete_domiciliation_mois": c["anciennete_domiciliation_mois"]}
        for c in API_CLIENTS
    ]
    st.session_state.demandes = [
        {"id": d["reference"], "client_id": d["client"], "produit": d["produit_nom"],
         "etablissement": d["etablissement_nom"], "montant": float(d["montant_demande"]),
         "duree": d["duree_mois"], "statut": status_names.get(d["statut"], d["statut"])}
        for d in API_DEMANDES
    ]


def format_fcfa(value):
    return f"{value:,.0f}".replace(",", " ") + " FCFA"


def client_name(client_id):
    found = next((c["nom"] for c in st.session_state.clients if c["id"] == client_id), "Client inconnu")
    return found


def monthly_payment(amount, months, annual_rate):
    monthly_rate = annual_rate / 100 / 12
    if monthly_rate == 0:
        return amount / months
    factor = pow(1 + monthly_rate, months)
    return amount * monthly_rate * factor / (factor - 1)


def evaluate_knowledge_case(institution_id, product, client_rule_type, employment_months,
                            salary_domiciliation_months, employer_approved, amount,
                            months, annual_rate, docs, supplied_docs, salary_reference,
                            guarantee_description, guarantee_verified):
    decisions = []
    rule_results = []
    unresolved = []
    payment = monthly_payment(amount, months, annual_rate) if annual_rate > 0 else None
    for rule in rules_for_establishment(KNOWLEDGE_BASE, institution_id):
        code, criterion = rule["code"], rule["critere"]
        applies_to_client = rule["type_client_cible"] in ("tous", client_rule_type)
        if code == "R1" and criterion == "anciennete_employeur" and applies_to_client:
            threshold = float(rule["seuil"] or 0)
            passed = employment_months >= threshold
            rule_results.append({"Règle": code, "Critère": rule["libelle"], "Résultat": "Respectée" if passed else "Non respectée", "Détail": f"{employment_months} mois ; seuil {threshold:g} mois"})
            if not passed:
                decisions.append("refus")
        elif code == "R2" and criterion in ("anciennete_domiciliation", "salaire_verse_dans_etablissement") and applies_to_client:
            threshold = float(rule["seuil"] or 0)
            passed = salary_domiciliation_months >= threshold
            rule_results.append({"Règle": code, "Critère": rule["libelle"], "Résultat": "Respectée" if passed else "Non respectée", "Détail": f"{salary_domiciliation_months} mois ; seuil {threshold:g} mois"})
            if not passed:
                decisions.append("refus")
        elif code == "R3" and criterion == "employeur_agree":
            rule_results.append({"Règle": code, "Critère": rule["libelle"], "Résultat": "Respectée" if employer_approved else "Non respectée", "Détail": "Statut renseigné par l’agent"})
            if not employer_approved:
                decisions.append("refus")
        elif code == "R5" and criterion == "duree_demandee":
            passed = not product["months_max"] or months <= product["months_max"]
            rule_results.append({"Règle": code, "Critère": rule["libelle"], "Résultat": "Respectée" if passed else "Non respectée", "Détail": f"{months} mois demandés ; maximum produit {product['months_max']} mois"})
            if not passed:
                decisions.append("refus")
        elif code == "R6" and criterion == "documents_manquants":
            missing = [label for _, label in docs if label not in supplied_docs]
            if docs:
                rule_results.append({"Règle": code, "Critère": rule["libelle"], "Résultat": "Respectée" if not missing else "À compléter", "Détail": ", ".join(missing) if missing else "Toutes les pièces renseignées sont présentes"})
                if missing:
                    decisions.append("attente")
            else:
                rule_results.append({"Règle": code, "Critère": rule["libelle"], "Résultat": "Non évaluée", "Détail": "Aucune pièce n’est associée à ce produit dans l’ontologie."})
        elif code == "R4" and criterion == "quotite_cessible":
            if salary_reference > 0 and payment is not None:
                detail = (
                    f"Salaire de référence : {format_fcfa(salary_reference)} ; mensualité estimée : {format_fcfa(payment)}. "
                    "Le barème par tranches doit encore être formalisé pour calculer le plafond automatiquement."
                )
            elif salary_reference <= 0:
                detail = "Salaire net de référence absent ; impossible de calculer la quotité cessible."
            else:
                detail = "Mensualité non calculée (taux annuel absent) ; impossible de vérifier la quotité cessible."
            rule_results.append({"Règle": code, "Critère": rule["libelle"], "Résultat": "Non évaluée", "Détail": detail})
            unresolved.append("la capacité de remboursement selon le barème de quotité cessible")
        elif code == "R7" and criterion == "garanties_non_apportees":
            if guarantee_verified and guarantee_description.strip():
                result = "Respectée"
                detail = f"Garantie reçue et vérifiée par l’agent : {guarantee_description or 'garantie confirmée'}"
            elif guarantee_description.strip():
                result = "À vérifier"
                detail = f"Garantie déclarée : {guarantee_description.strip()}. La réception et l’acceptation restent à confirmer par l’agent."
                unresolved.append("la réception et l’acceptation de la garantie")
            else:
                result = "À renseigner"
                detail = "Aucune garantie n’est indiquée dans la demande."
                unresolved.append("la garantie exigée par l’établissement")
            rule_results.append({"Règle": code, "Critère": rule["libelle"], "Résultat": result, "Détail": detail})

    if product["amount_max"]:
        amount_passed = amount <= product["amount_max"]
        rule_results.append({"Règle": "Plafond produit", "Critère": "Montant demandé", "Résultat": "Respectée" if amount_passed else "À confirmer", "Détail": f"{format_fcfa(amount)} demandés ; maximum indiqué : {format_fcfa(product['amount_max'])}"})
        if not amount_passed:
            decisions.append("montant_a_confirmer")

    if "refus" in decisions:
        decision, reason = "Défavorable (proposition)", "Au moins une condition d’éligibilité n’est pas respectée."
    elif "attente" in decisions:
        decision, reason = "En attente de pièces", "Le dossier comporte des pièces exigées manquantes."
    elif "montant_a_confirmer" in decisions:
        decision, reason = "À approfondir par un agent", "Le montant dépasse le plafond indiqué ; cette condition doit être confirmée."
    elif unresolved:
        decision = "À approfondir par un agent"
        reason = "Les critères déjà évalués sont favorables, mais l’octroi reste à confirmer après vérification de : " + "; ".join(dict.fromkeys(unresolved)) + "."
    else:
        decision, reason = "Favorable (proposition)", "Toutes les règles évaluables sont respectées ; la décision finale appartient à l’agent."
    return decision, reason, payment, rule_results


def page_header(title, subtitle):
    st.markdown(f'<div class="eyebrow">Système intelligent d’octroi de crédit</div><h1>{title}</h1><p style="color:#68758d">{subtitle}</p>', unsafe_allow_html=True)


def checkbox_list(title, choices, key_prefix, selected_defaults=None):
    st.markdown(f"**{title}**")
    if not choices:
        st.caption("Aucune pièce n’est disponible dans cette liste.")
        return []
    defaults = set(selected_defaults or [])
    columns = st.columns(2)
    selected = []
    for index, choice in enumerate(choices):
        if columns[index % 2].checkbox(choice, value=choice in defaults, key=f"{key_prefix}_{index}"):
            selected.append(choice)
    return selected


with st.sidebar:
    st.markdown("## 💳 Octroi Crédit")
    st.caption("Prototype de démonstration")
    pages = ["Accueil", "Clients", "Demandes de crédit", "Analyser une demande", "Valider une recommandation", "Suivi des pièces", "Règles et connaissances"]
    if st.session_state.get("navigation_cible"):
        st.session_state["navigation"] = st.session_state.pop("navigation_cible")
    if st.session_state.get("navigation") not in pages:
        st.session_state["navigation"] = "Accueil"
    page = st.radio(
        "Navigation",
        pages,
        label_visibility="collapsed",
        key="navigation",
    )
    st.markdown("---")
    if API_CONNECTED:
        st.success("Django + MySQL connectés", icon="✅")
    else:
        st.warning("Django hors ligne : données locales de démonstration", icon="⚠️")


# Les confirmations survivent au rerun qui rafraîchit les données depuis Django.
flash_message = st.session_state.pop("message_confirmation", None)
if flash_message:
    st.success(flash_message, icon="✅")

if page == "Accueil":
    st.markdown('<div class="hero"><div class="eyebrow" style="color:#adc3e8">Espace de pilotage</div><h1>Bonjour 👋</h1><p>Suivez les demandes et explorez le parcours d’analyse de crédit.</p></div>', unsafe_allow_html=True)
    clients = st.session_state.clients
    demandes = st.session_state.demandes
    favorable = sum(d["statut"] in ("Accord validé par l’agent", "Favorable", "Favorable (exemple fictif)") for d in demandes)
    examine = sum(d["statut"] in ("Analyse approfondie par l’agent requise", "En attente de validation par l’agent", "À examiner", "À examiner (exemple fictif)") for d in demandes)
    defavorable = sum(d["statut"] in ("Refus validé par l’agent", "Défavorable", "Défavorable (exemple fictif)") for d in demandes)
    waiting = sum(d["statut"] in ("En attente d’analyse", "En attente", "Pièces complémentaires demandées") for d in demandes)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Clients", len(clients), help="Profils fictifs enregistrés dans cette session")
    c2.metric("Demandes", len(demandes))
    c3.metric("Favorables", favorable)
    c4.metric("À examiner", examine)

    left, right = st.columns([1.35, 1])
    with left:
        st.subheader("Demandes récentes")
        rows = [{"Référence": d["id"], "Client": client_name(d["client_id"]), "Produit": d["produit"], "Montant": format_fcfa(d["montant"]), "Statut": d["statut"]} for d in demandes]
        recent_status_colors = {
            "En attente d’analyse": ("#fff4d6", "#8a5b00"),
            "En attente": ("#fff4d6", "#8a5b00"),
            "Analyse approfondie par l’agent requise": ("#e8f1ff", "#2454a6"),
            "En attente de validation par l’agent": ("#e8f1ff", "#2454a6"),
            "À examiner": ("#e8f1ff", "#2454a6"),
            "À examiner (exemple fictif)": ("#e8f1ff", "#2454a6"),
            "Accord validé par l’agent": ("#e4f6eb", "#18733c"),
            "Favorable": ("#e4f6eb", "#18733c"),
            "Favorable (exemple fictif)": ("#e4f6eb", "#18733c"),
            "Refus validé par l’agent": ("#fde8e8", "#a52828"),
            "Défavorable": ("#fde8e8", "#a52828"),
            "Défavorable (exemple fictif)": ("#fde8e8", "#a52828"),
            "Pièces complémentaires demandées": ("#fff0e3", "#a04d0b"),
        }

        def style_recent_status(value):
            background, foreground = recent_status_colors.get(value, ("#edf0f5", "#495366"))
            return f"background-color: {background}; color: {foreground}; font-weight: 600"

        recent_table = pd.DataFrame(rows)
        st.dataframe(recent_table.style.map(style_recent_status, subset=["Statut"]), hide_index=True, use_container_width=True)
    with right:
        st.subheader("Répartition des statuts")
        chart_data = pd.DataFrame({"Statut": ["Validées favorables", "En attente de l’agent", "Validées défavorables", "En attente / pièces"], "Demandes": [favorable, examine, defavorable, waiting]})
        fig = px.pie(chart_data, names="Statut", values="Demandes", hole=.62, color="Statut", color_discrete_map={"Validées favorables":"#36a886", "En attente de l’agent":"#e8ab43", "Validées défavorables":"#da6671", "En attente / pièces":"#8694ad"})
        fig.update_layout(margin=dict(t=10,b=10,l=0,r=0), legend_title_text="")
        st.plotly_chart(fig, use_container_width=True)
    with st.expander("Comment utiliser l’application ?", expanded=True):
        st.markdown("**1. Créer un client** dans la page Clients.  \n**2. Enregistrer sa demande** dans Demandes de crédit.  \n**3. Traiter le dossier** : lancer la préanalyse, puis faire enregistrer la décision finale par un agent.")
        st.caption("Le système prépare une proposition. L’agent reste responsable de la décision finale.")
    start_cols = st.columns(3)
    for col, label, target in zip(start_cols, ["Créer un client", "Voir les demandes", "Traiter un dossier"], ["Clients", "Demandes de crédit", "Analyser une demande"]):
        if col.button(label, use_container_width=True):
            st.session_state["navigation_cible"] = target
            st.rerun()
elif page == "Clients":
    page_header("Clients", "Chaque client est rattaché à une seule banque ; ses demandes suivent les règles de cette banque.")
    with st.expander("＋ Ajouter un client fictif"):
        with st.form("add_client"):
            col1, col2 = st.columns(2)
            nom = col1.text_input("Nom complet")
            profil = col2.selectbox("Profil", ["Fonctionnaire", "Salarié du privé", "Indépendant"])
            if API_CONNECTED and API_ETABLISSEMENTS:
                bank_options = {f'{b["nom"]} ({b["sigle"]})' if b["sigle"] else b["nom"]: b for b in API_ETABLISSEMENTS}
                selected_bank = bank_options[col1.selectbox("Banque de rattachement", list(bank_options))]
            else:
                selected_bank = None
                if API_CONNECTED:
                    st.warning("Aucune banque n’est encore chargée. Importez d’abord les établissements et leurs produits.")
            employer = col1.text_input("Employeur", "Organisation fictive")
            ville = col2.text_input("Ville", "Douala")
            income = col1.number_input("Revenu mensuel (FCFA)", min_value=0, value=300_000, step=25_000)
            expenses = col2.number_input("Charges mensuelles (FCFA)", min_value=0, value=75_000, step=10_000)
            employment_tenure = col1.number_input("Ancienneté chez l’employeur (mois)", min_value=0, value=12, step=1)
            salary_tenure = col2.number_input("Ancienneté de domiciliation (mois)", min_value=0, value=6, step=1)
            submitted = st.form_submit_button("Ajouter au prototype", type="primary")
            if submitted:
                if not nom.strip():
                    st.error("Saisis un nom pour le client fictif.")
                else:
                    if API_CONNECTED:
                        if not selected_bank:
                            st.error("Aucune banque disponible. Charge les établissements avant d’enregistrer un client.")
                            st.stop()
                        try:
                            api_create_client({
                                "nom_complet": nom.strip(),
                                "etablissement": selected_bank["id"],
                                "profil": {"Fonctionnaire": "fonctionnaire", "Salarié du privé": "salarie_prive", "Indépendant": "independant"}[profil],
                                "employeur": employer,
                                "revenu_mensuel": income,
                                "charges_mensuelles": expenses,
                                "ville": ville,
                                "anciennete_emploi_mois": employment_tenure,
                                "anciennete_domiciliation_mois": salary_tenure,
                            })
                            st.session_state["message_confirmation"] = f"Le client {nom.strip()} a bien été enregistré dans la base de données."
                            st.rerun()
                        except ApiUnavailable as exc:
                            st.error(f"Enregistrement impossible : {exc}")
                            st.stop()
                    next_id = max((c["id"] for c in st.session_state.clients), default=0) + 1
                    st.session_state.clients.append({"id": next_id, "nom": nom.strip(), "profil": profil, "employeur": employer, "revenu": income, "charges": expenses, "ville": ville, "anciennete_emploi_mois": employment_tenure, "anciennete_domiciliation_mois": salary_tenure})
                    st.session_state["message_confirmation"] = f"Le client fictif {nom.strip()} a bien été ajouté à la session de démonstration."
                    st.rerun()
    query = st.text_input("Rechercher un client", placeholder="Nom, profil ou ville")
    filtered = [c for c in st.session_state.clients if query.lower() in f'{c["nom"]} {c["profil"]} {c["ville"]}'.lower()]
    rows = [{"Client": c["nom"], "Banque": c.get("etablissement", "Non attribuée"), "Profil": c["profil"], "Employeur": c["employeur"], "Revenu mensuel": format_fcfa(c["revenu"]), "Charges mensuelles": format_fcfa(c["charges"]), "Ville": c["ville"]} for c in filtered]
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    if API_CONNECTED:
        st.subheader("Suivi des demandes des clients")
        matching_ids = {c["id"] for c in filtered}
        client_requests = [d for d in API_DEMANDES if d["client"] in matching_ids]
        if not client_requests:
            st.info("Aucune demande n’est associée aux clients affichés.")
        for demand in client_requests:
            label = status_names.get(demand["statut"], demand["statut"])
            if demand["statut"] == "attente_documents" and demand.get("etat_pieces"):
                label += " — " + {"non_recues": "aucune pièce reçue", "incompletes": "dossier incomplet reçu", "completes": "dossier complet reçu"}.get(demand["etat_pieces"], "")
            details = ""
            if demand["statut"] == "attente_documents":
                docs_analysis = next((a for a in API_ANALYSES if a["demande"] == demand["id"] and a["decision_agent"] == "attente_documents"), None)
                requested_docs = docs_analysis.get("pieces_demandees", []) if docs_analysis else []
                if requested_docs:
                    received_docs = demand.get("pieces_recues", [])
                    missing_docs = [doc for doc in requested_docs if doc not in received_docs]
                    details = f"\n\nPièces reçues : {len(received_docs)}/{len(requested_docs)} · À fournir : {', '.join(missing_docs) if missing_docs else 'aucune'}"
            st.info(f"**{demand['client_nom']} — {demand['reference']}** · {demand['produit_nom']} · {format_fcfa(float(demand['montant_demande']))} · **{label}**{details}")

elif page == "Demandes de crédit":
    page_header("Demandes de crédit", "Créez une demande puis suivez son avancement grâce aux statuts colorés.")
    st.caption("Jaune : à analyser · Bleu : décision de l’agent attendue · Vert : accord · Rouge : refus · Orange : pièces à compléter.")
    with st.expander("＋ Nouvelle demande", expanded=False):
        if API_CONNECTED:
            clients_by_name = {
                f'{c["nom_complet"]} — {c["etablissement_nom"]}': c
                for c in API_CLIENTS if c.get("etablissement")
            }
            if not clients_by_name:
                st.warning("Aucun client n’est rattaché à une banque. Les anciens clients doivent être affectés avant de créer une demande.")
        else:
            clients_by_name = {c["nom"]: c for c in st.session_state.clients}
        selected_name = st.selectbox("Client", list(clients_by_name), disabled=not clients_by_name, key="new_demand_client")
        selected_client = clients_by_name.get(selected_name)
        if API_CONNECTED:
            allowed_products = [p for p in API_PRODUCTS if selected_client and p["etablissement"] == selected_client["etablissement"]]
            products_by_label = {p["nom"]: p for p in allowed_products}
            selected_product_label = st.selectbox("Produit de sa banque", list(products_by_label), disabled=not products_by_label, key="new_demand_product")
            product = products_by_label.get(selected_product_label)
            institution = product["etablissement_nom"] if product else ""
            institution_id = ESTABLISHMENT_LABELS.get(selected_client.get("etablissement_nom", "")) if selected_client else None
            if selected_client and not products_by_label:
                st.warning("Aucun produit n’est enregistré pour la banque de ce client.")
        else:
            product = st.selectbox("Produit", ["Crédit consommation", "Crédit scolaire", "Crédit automobile", "Crédit immobilier"], key="new_demand_product_offline")
            institution = st.selectbox("Établissement", [label for _, label in ESTABLISHMENT_OPTIONS], key="new_demand_establishment_offline")
            institution_id = ESTABLISHMENT_LABELS.get(institution)

        rules = rules_for_establishment(KNOWLEDGE_BASE, institution_id) if institution_id else []
        criteria = {rule["critere"] for rule in rules}
        client_profile = selected_client.get("profil", "") if selected_client else ""
        if API_CONNECTED:
            ontology_profile = {"fonctionnaire": "fonctionnaire", "salarie_prive": "salarié", "independant": "indépendant"}.get(client_profile, client_profile)
            kb_products = products_for_establishment(KNOWLEDGE_BASE, institution_id) if institution_id else []
            kb_product = next((p for p in kb_products if p["name"].casefold() == product["nom"].casefold()), None) if product else None
            ontology_product_id = kb_product["id"] if kb_product else None
        else:
            ontology_profile = client_profile
            kb_product = None
            ontology_product_id = None
        required_docs = required_documents(KNOWLEDGE_BASE, ontology_product_id, ontology_profile) if ontology_product_id else []
        document_labels = [label for _, label in required_docs]
        if not document_labels:
            document_labels = PIECES_DEMO

        bank_field_specs = []
        if "quotite_cessible" in criteria:
            bank_field_specs.append(("salaire_reference_fcfa", "Salaire net mensuel retenu pour le calcul de la quotité (FCFA)", "number"))
        if "garanties_non_apportees" in criteria:
            bank_field_specs.append(("garanties_proposees", "Garanties proposées (si applicable)", "text"))

        with st.form("add_demand"):
            amount = st.number_input("Montant demandé (FCFA)", min_value=50_000, value=750_000, step=50_000)
            product_min = int((product or {}).get("duree_min_mois", 0) or 1) if API_CONNECTED else 1
            product_max = int((product or {}).get("duree_max_mois", 0) or 120) if API_CONNECTED else 120
            product_min = max(1, min(product_min, product_max))
            default_months = product_max if product_max < 120 else min(max(24, product_min), product_max)
            months = st.number_input(
                "Durée (mois)", min_value=product_min, max_value=product_max,
                value=default_months, step=1, key=f"demand_duration_{product['id'] if API_CONNECTED and product else product}",
            )
            if API_CONNECTED and product and product_max < 120:
                st.caption(f"Durée autorisée pour ce produit : {product_min} à {product_max} mois. La durée maximale est préchargée ; vous pouvez la modifier dans cette plage.")
            bank_data = {}
            if bank_field_specs:
                st.markdown("**Informations demandées par cette banque**")
                st.caption(f"Champs affichés selon les règles de {institution}.")
                if "quotite_cessible" in criteria:
                    st.info("Le client ne choisit pas sa quotité cessible : elle est calculée selon le barème de la banque, son salaire de référence et la mensualité estimée.")
                for field_key, label, field_type in bank_field_specs:
                    if field_type == "number":
                        default_income = float(selected_client.get("revenu_mensuel", selected_client.get("revenu", 0))) if selected_client else 0.0
                        bank_data[field_key] = st.number_input(label, min_value=0.0, value=default_income, step=25_000.0, key=f"demand_{field_key}_{institution_id}")
                    else:
                        bank_data[field_key] = st.text_input(label, key=f"demand_{field_key}_{institution_id}")
            else:
                st.caption("Cette banque n’a pas de champ spécifique défini dans les règles actuellement chargées.")
            st.markdown("**Pièces jointes simulées**")
            if required_docs:
                st.caption("Cochez les pièces que le client fournit avec sa demande. Les cases non cochées seront considérées comme manquantes lors de l’analyse.")
            else:
                st.caption("L’ontologie ne définit pas de pièces pour ce produit : cette liste sert uniquement à la démonstration et ne sera pas évaluée par les règles documentaires.")
            received_docs = checkbox_list("Pièces fournies à la demande", document_labels, f"new_demand_docs_{institution_id}_{ontology_product_id or 'demo'}", [])
            submitted = st.form_submit_button("Enregistrer la demande", type="primary")
            if submitted:
                if not selected_name or not product:
                    st.error("Sélectionne un client rattaché à une banque et un produit de cette même banque.")
                    st.stop()
                if API_CONNECTED:
                    try:
                        created_demand = api_create_demande({
                            "client": clients_by_name[selected_name]["id"],
                            "produit": product["id"],
                            "montant_demande": amount,
                            "duree_mois": months,
                            "donnees_specifiques": bank_data,
                            "pieces_recues": received_docs,
                        })
                        demand_reference = created_demand.get("reference", "")
                        reference_text = f" ({demand_reference})" if demand_reference else ""
                        st.session_state["message_confirmation"] = f"La demande de crédit de {selected_name} a bien été enregistrée{reference_text}. Elle est en attente d’analyse."
                        st.rerun()
                    except ApiUnavailable as exc:
                        st.error(f"Enregistrement impossible : {exc}")
                        st.stop()
                next_ref = f"DEM-2026-{len(st.session_state.demandes) + 1:03d}"
                st.session_state.demandes.append({"id": next_ref, "client_id": clients_by_name[selected_name]["id"], "produit": product, "etablissement": institution, "montant": amount, "duree": months, "statut": "En attente"})
                st.session_state["message_confirmation"] = f"La demande {next_ref} a bien été ajoutée à la session de démonstration."
                st.rerun()
    st.subheader("Liste des demandes")
    status_colors = {
        "en_attente": ("#fff4d6", "#8a5b00", "En attente d’analyse"),
        "a_examiner": ("#e8f1ff", "#2454a6", "Analyse approfondie par l’agent requise"),
        "favorable": ("#e4f6eb", "#18733c", "Accord validé par l’agent"),
        "defavorable": ("#fde8e8", "#a52828", "Refus validé par l’agent"),
        "attente_documents": ("#fff0e3", "#a04d0b", "Pièces complémentaires demandées"),
    }
    if API_CONNECTED:
        for demand in API_DEMANDES:
            bg, fg, status_label = status_colors.get(demand["statut"], ("#edf0f5", "#495366", demand["statut"]))
            with st.container(border=True):
                info_col, status_col, action_col = st.columns([5, 2.8, 1.6])
                info_col.markdown(f"**{escape(demand['reference'])} · {escape(demand['client_nom'])}**<br>{escape(demand['etablissement_nom'])} — {escape(demand['produit_nom'])}<br>{format_fcfa(float(demand['montant_demande']))} · {demand['duree_mois']} mois", unsafe_allow_html=True)
                status_col.markdown(f'<span style="display:inline-block;background:{bg};color:{fg};padding:6px 10px;border-radius:14px;font-size:.85rem;font-weight:600">{escape(status_label)}</span>', unsafe_allow_html=True)
                if demand["statut"] == "en_attente":
                    if action_col.button("Analyser", key=f"open_demand_{demand['id']}", type="primary", use_container_width=True):
                        st.session_state["demande_a_analyser_id"] = demand["id"]
                        st.session_state.pop("analysis_demand_select", None)
                        st.session_state["navigation_cible"] = "Analyser une demande"
                        st.rerun()
                elif demand["statut"] == "a_examiner":
                    pending = next((a for a in API_ANALYSES if a["demande"] == demand["id"] and not a["decision_agent"]), None)
                    if pending and action_col.button("Valider", key=f"open_validation_{demand['id']}", use_container_width=True):
                        st.session_state["analyse_a_valider_id"] = pending["id"]
                        st.session_state.pop("analysis_validation_select", None)
                        st.session_state["navigation_cible"] = "Valider une recommandation"
                        st.rerun()
                elif demand["statut"] == "attente_documents":
                    detail = {"non_recues": "Aucune pièce reçue", "incompletes": "Dossier incomplet reçu", "completes": "Dossier complet reçu"}.get(demand.get("etat_pieces"), "En attente des pièces")
                    docs_analysis = next((a for a in API_ANALYSES if a["demande"] == demand["id"] and a["decision_agent"] == "attente_documents"), None)
                    requested_docs = docs_analysis.get("pieces_demandees", []) if docs_analysis else []
                    received_docs = demand.get("pieces_recues", [])
                    progress = f" · {len(set(received_docs) & set(requested_docs))}/{len(requested_docs)} reçues" if requested_docs else ""
                    info_col.caption(f"Suivi des pièces : {detail}{progress}")
                    if action_col.button("Simuler l’envoi", key=f"simulate_docs_{demand['id']}", use_container_width=True):
                        st.session_state["demande_pieces_id"] = demand["id"]
                        st.session_state.pop("document_demand_select", None)
                        st.session_state["navigation_cible"] = "Suivi des pièces"
                        st.rerun()
                else:
                    action_col.button("Traité", key=f"done_{demand['id']}", disabled=True, use_container_width=True)
    else:
        for demand in st.session_state.demandes:
            status_code = {"En attente": "en_attente", "À examiner": "a_examiner", "Favorable": "favorable", "Défavorable": "defavorable"}.get(demand["statut"], "en_attente")
            bg, fg, status_label = status_colors[status_code]
            with st.container(border=True):
                info_col, status_col, action_col = st.columns([5, 2.8, 1.6])
                info_col.markdown(f"**{escape(demand['id'])} · {escape(client_name(demand['client_id']))}**<br>{escape(demand['etablissement'])} — {escape(str(demand['produit']))}<br>{format_fcfa(demand['montant'])} · {demand['duree']} mois", unsafe_allow_html=True)
                status_col.markdown(f'<span style="display:inline-block;background:{bg};color:{fg};padding:6px 10px;border-radius:14px;font-size:.85rem;font-weight:600">{escape(status_label)}</span>', unsafe_allow_html=True)
                action_col.button("Lancer Django", key=f"offline_demand_{demand['id']}", disabled=True, help="Lancez Django pour analyser cette demande et enregistrer sa validation.", use_container_width=True)

elif page == "Analyser une demande":
    page_header("Analyser une demande", "Les règles reliées à l’ontologie examinent le dossier et produisent une recommandation à vérifier.")
    if not API_CONNECTED:
        st.error("Pour traiter les demandes, démarrez Django et MySQL, puis rechargez cette page.")
    else:
        waiting_demands = [d for d in API_DEMANDES if d["statut"] == "en_attente"]
        st.subheader("Étape 1 — Pré-analyser une demande")
        st.caption("Choisissez un dossier jaune dans la liste. La proposition affichée ne vaut pas décision finale.")
        if not waiting_demands:
            st.info("Aucune demande n’attend d’analyse. Créez d’abord une demande dans la page Demandes de crédit.")
        else:
            demand_labels = {
                f"{d['reference']} — {d['client_nom']} — {d['produit_nom']} — {format_fcfa(float(d['montant_demande']))}": d
                for d in waiting_demands
            }
            target_demand_id = st.session_state.pop("demande_a_analyser_id", None)
            default_index = next((i for i, d in enumerate(waiting_demands) if d["id"] == target_demand_id), 0)
            selected_label = st.selectbox("Demande à analyser", list(demand_labels), index=default_index, key="analysis_demand_select")
            demand = demand_labels[selected_label]
            client = next((c for c in API_CLIENTS if c["id"] == demand["client"]), None)
            institution_id = next((key for key, label in ESTABLISHMENT_OPTIONS if label == demand["etablissement_nom"]), None)
            kb_products = products_for_establishment(KNOWLEDGE_BASE, institution_id) if institution_id else []
            product = next((p for p in kb_products if p["name"].casefold() == demand["produit_nom"].casefold()), None)

            if not client:
                st.error("Le client associé à cette demande est introuvable dans l’API.")
            elif not product:
                st.warning("Le produit de cette demande n’a pas de correspondance exacte dans l’ontologie. Vérifiez son nom avant l’analyse.")
            else:
                st.markdown(f"**Client :** {client['nom_complet']} · **Produit :** {product['name']} · **Montant :** {format_fcfa(float(demand['montant_demande']))} · **Durée :** {demand['duree_mois']} mois")
                initial_docs = demand.get("pieces_recues", [])
                if initial_docs:
                    st.write("**Pièces simulées au dépôt :** " + ", ".join(initial_docs))
                    if not required_documents(KNOWLEDGE_BASE, product["id"], client["profil"]):
                        st.caption("Ces pièces sont conservées dans la demande, mais l’ontologie ne les relie pas encore à ce produit : elles ne peuvent pas déclencher la règle documentaire.")
                saved_bank_data = demand.get("donnees_specifiques") or {}
                if saved_bank_data:
                    with st.expander("Informations spécifiques enregistrées avec la demande", expanded=True):
                        labels = {
                            "salaire_reference_fcfa": "Salaire net mensuel retenu",
                            "garanties_proposees": "Garanties proposées",
                        }
                        for field_key, value in saved_bank_data.items():
                            shown_value = format_fcfa(float(value)) if field_key == "salaire_reference_fcfa" else str(value)
                            st.write(f"**{labels.get(field_key, field_key)} :** {shown_value}")
                profile_names = {"fonctionnaire": "Fonctionnaire", "salarie_prive": "Salarié du privé", "independant": "Indépendant"}
                client_rule_type = client["profil"]
                c1, c2 = st.columns(2)
                c1.metric("Revenu mensuel", format_fcfa(float(client["revenu_mensuel"])))
                c2.metric("Profil", profile_names.get(client_rule_type, client_rule_type))
                st.caption("Les champs ci-dessous servent à vérifier la demande. Ils ne modifient pas les données du client.")
                with st.form(f"analysis_form_{demand['id']}"):
                    employment_months = st.number_input("Ancienneté chez l’employeur (mois)", min_value=0, value=int(client["anciennete_emploi_mois"]), step=1)
                    domiciliation_months = st.number_input("Ancienneté de domiciliation du salaire (mois)", min_value=0, value=int(client["anciennete_domiciliation_mois"]), step=1)
                    employer_approved = st.checkbox("Employeur reconnu par l’établissement", value=True)
                    demand_bank_data = demand.get("donnees_specifiques") or {}
                    has_quotite_rule = any(r["code"] == "R4" and r["critere"] == "quotite_cessible" for r in rules_for_establishment(KNOWLEDGE_BASE, institution_id))
                    if has_quotite_rule:
                        default_salary = float(demand_bank_data.get("salaire_reference_fcfa") or client["revenu_mensuel"])
                        salary_reference = st.number_input(
                            "Salaire net de référence pour le calcul de la quotité (FCFA)",
                            min_value=0.0, value=default_salary, step=25_000.0,
                        )
                    else:
                        salary_reference = float(demand_bank_data.get("salaire_reference_fcfa") or client["revenu_mensuel"])
                    has_guarantee_rule = any(r["code"] == "R7" and r["critere"] == "garanties_non_apportees" for r in rules_for_establishment(KNOWLEDGE_BASE, institution_id))
                    guarantee_description = str(demand_bank_data.get("garanties_proposees", "") or "")
                    guarantee_verified = False
                    if has_guarantee_rule:
                        guarantee_description = st.text_input(
                            "Garantie déclarée par le client",
                            value=guarantee_description,
                            help="Indiquez la garantie mentionnée dans la demande. L’ontologie ne précise pas encore les types acceptés par banque : vérifiez sa conformité avant de cocher la confirmation.",
                        )
                        guarantee_verified = st.checkbox(
                            "Je confirme que la garantie a été reçue et vérifiée",
                            value=False,
                        )
                    annual_rate = float(product["annual_rate"])
                    if annual_rate <= 0:
                        annual_rate = st.number_input("Taux annuel hypothétique (%) — 0 = non renseigné", min_value=0.0, max_value=50.0, value=0.0, step=0.5)
                    if product["max_annual_rate"]:
                        st.caption(f"Taux maximal documenté : {product['max_annual_rate']:g} % ; il ne vaut pas taux contractuel.")
                    docs = required_documents(KNOWLEDGE_BASE, product["id"], client_rule_type)
                    document_labels = [label for _, label in docs]
                    received_labels = demand.get("pieces_recues", []) or []
                    if document_labels:
                        analysis_doc_choices = list(dict.fromkeys(document_labels + received_labels))
                    else:
                        # Les pièces du dépôt restent visibles même si elles ne figurent pas
                        # dans l’ontologie. La liste de démonstration permet aussi de traiter
                        # les anciennes demandes sans pièces enregistrées.
                        analysis_doc_choices = list(dict.fromkeys(received_labels + PIECES_DEMO))
                    supplied_defaults = [label for label in document_labels if label in received_labels]
                    if demand.get("etat_pieces") == "completes":
                        previous_r6 = next((
                            result
                            for old_analysis in API_ANALYSES
                            if old_analysis["demande"] == demand["id"]
                            for result in old_analysis["resultats_regles"]
                            if result.get("Règle") == "R6"
                        ), None)
                        if previous_r6 and previous_r6.get("Résultat") == "À compléter":
                            previously_missing = {item.strip() for item in previous_r6.get("Détail", "").split(",") if item.strip()}
                            supplied_defaults = [label for label in document_labels if label not in previously_missing]
                        supplied_defaults = list(dict.fromkeys(supplied_defaults + [label for label in document_labels if label in received_labels]))
                    supplied_defaults = [label for label in analysis_doc_choices if label in supplied_defaults or label in received_labels]
                    if docs:
                        st.caption("Les pièces simulées au dépôt sont précochées. Après un retour du client, les pièces précédemment validées et celles reçues seront également précochées.")
                    else:
                        st.caption("L’ontologie ne définit pas de pièces pour ce produit. Les pièces enregistrées au dépôt restent visibles ; les autres choix sont fictifs et ne seront pas évalués par la règle documentaire.")
                    analysis_docs_key = f"analysis_docs_{demand['id']}"
                    signature_key = f"{analysis_docs_key}_signature"
                    signature = (tuple(analysis_doc_choices), tuple(sorted(supplied_defaults)))
                    previous_signature = st.session_state.get(signature_key)
                    if previous_signature != signature:
                        previous_choices = previous_signature[0] if previous_signature else ()
                        for index in range(max(len(previous_choices), len(analysis_doc_choices))):
                            st.session_state.pop(f"{analysis_docs_key}_{index}", None)
                        st.session_state[signature_key] = signature
                    supplied_docs = checkbox_list("Pièces reçues et conformes", analysis_doc_choices, analysis_docs_key, supplied_defaults)
                    submitted_analysis = st.form_submit_button("Analyser cette demande", type="primary", use_container_width=True)

                if submitted_analysis:
                    decision, reason, payment, rule_results = evaluate_knowledge_case(
                        institution_id, product, client_rule_type, employment_months,
                        domiciliation_months, employer_approved,
                        float(demand["montant_demande"]), int(demand["duree_mois"]),
                        annual_rate, docs, supplied_docs, salary_reference,
                        guarantee_description, guarantee_verified,
                    )
                    recommendation = {
                        "Favorable (proposition)": "favorable",
                        "Défavorable (proposition)": "defavorable",
                        "En attente de pièces": "attente_documents",
                        "À approfondir par un agent": "a_examiner",
                    }[decision]
                    try:
                        saved_analysis = api_save_analysis({
                            "demande": demand["id"],
                            "recommandation": recommendation,
                            "mensualite_estimee": round(payment, 2) if payment is not None else None,
                            "explication": reason,
                            "resultats_regles": rule_results,
                        })
                        st.session_state["analyse_a_valider_id"] = saved_analysis["id"]
                        st.session_state["navigation_cible"] = "Valider une recommandation"
                        st.session_state["message_confirmation"] = f"L’analyse de la demande {demand['reference']} est terminée. La recommandation est enregistrée et prête à être examinée par l’agent."
                        st.rerun()
                    except ApiUnavailable as exc:
                        st.error(f"Impossible d’enregistrer l’analyse : {exc}")


elif page == "Valider une recommandation":
    page_header("Valider une recommandation", "Consultez les résultats des règles, puis prenez et enregistrez la décision finale.")
    if not API_CONNECTED:
        st.error("Pour valider une demande, démarrez Django et MySQL, puis rechargez cette page.")
    else:
        st.divider()
        st.subheader("Recommandation issue de la préanalyse")
        st.caption("L’agent consulte la recommandation et le détail de chaque règle avant de prendre sa décision finale.")
        pending_analyses = [a for a in API_ANALYSES if not a["decision_agent"]]
        if not pending_analyses:
            st.info("Aucune préanalyse n’attend la décision d’un agent.")
        else:
            analysis_labels = {
                f"{a['reference_demande']} — {a['client_nom']} — {a['recommandation']}": a
                for a in pending_analyses
            }
            target_analysis_id = st.session_state.pop("analyse_a_valider_id", None)
            validation_index = next((i for i, a in enumerate(pending_analyses) if a["id"] == target_analysis_id), 0)
            selected_analysis_label = st.selectbox("Proposition à valider", list(analysis_labels), index=validation_index, key="analysis_validation_select")
            analysis = analysis_labels[selected_analysis_label]
            recommendation_names = {
                "favorable": "Proposition favorable",
                "defavorable": "Proposition défavorable",
                "attente_documents": "Pièces à compléter",
                "a_examiner": "Analyse approfondie par l’agent requise",
            }
            st.info(f"**Recommandation : {recommendation_names.get(analysis['recommandation'], analysis['recommandation'])}**\n\n{analysis['explication']}\n\nCette proposition est calculée à partir des critères reliés à l’ontologie. L’agent peut la confirmer ou choisir une autre décision.")
            if analysis["resultats_regles"]:
                st.dataframe(pd.DataFrame(analysis["resultats_regles"]), hide_index=True, use_container_width=True)
            with st.form(f"validate_analysis_{analysis['id']}"):
                agent_name = st.text_input("Nom de l’agent validateur")
                decision_labels = {
                    "Accorder la demande": "favorable",
                    "Refuser la demande": "defavorable",
                    "Demander des pièces complémentaires": "attente_documents",
                }
                decision_label = st.selectbox("Décision finale", list(decision_labels))
                analysis_demand = next((d for d in API_DEMANDES if d["id"] == analysis["demande"]), None)
                analysis_client = next((c for c in API_CLIENTS if analysis_demand and c["id"] == analysis_demand["client"]), None)
                bank_id = next((key for key, label in ESTABLISHMENT_OPTIONS if analysis_demand and label == analysis_demand["etablissement_nom"]), None)
                kb_products = products_for_establishment(KNOWLEDGE_BASE, bank_id) if bank_id else []
                kb_product = next((p for p in kb_products if p["name"].casefold() == analysis["produit_nom"].casefold()), None)
                docs_to_request = required_documents(KNOWLEDGE_BASE, kb_product["id"], analysis_client["profil"]) if kb_product and analysis_client else []
                requested_doc_labels = [label for _, label in docs_to_request]
                missing_doc_labels = []
                for rule_result in analysis["resultats_regles"]:
                    if rule_result.get("Règle") == "R6" and rule_result.get("Résultat") == "À compléter":
                        missing_doc_labels = [x.strip() for x in rule_result.get("Détail", "").split(",") if x.strip()]
                        break
                if missing_doc_labels:
                    request_choices = missing_doc_labels
                    request_defaults = missing_doc_labels
                    st.caption("Les cases précochées correspondent aux pièces signalées manquantes par la préanalyse.")
                else:
                    request_choices = requested_doc_labels or PIECES_DEMO
                    request_defaults = []
                    if not requested_doc_labels:
                        st.caption("Aucune liste de pièces n’est définie dans l’ontologie pour ce produit. Voici une liste fictive pour la démonstration.")
                pieces_demandees = checkbox_list(
                    "Cochez les pièces à demander au client",
                    request_choices,
                    f"request_docs_{analysis['id']}",
                    request_defaults,
                )
                agent_comment = st.text_area("Commentaire de l’agent (facultatif)")
                validated = st.form_submit_button("Valider et mettre à jour le statut du dossier", type="primary")
            if validated:
                try:
                    if decision_labels[decision_label] == "attente_documents" and not pieces_demandees:
                        st.error("Sélectionne les pièces manquantes à demander au client.")
                        st.stop()
                    api_validate_analysis(analysis["id"], decision_labels[decision_label], agent_comment, agent_name, pieces_demandees)
                    st.session_state["message_confirmation"] = f"La demande {analysis['reference_demande']} a été traitée : décision « {decision_label.lower()} » enregistrée par {agent_name.strip()}. Le nouveau statut est visible dans le suivi du client."
                    st.rerun()
                except ApiUnavailable as exc:
                    st.error(f"Impossible d’enregistrer la validation : {exc}")


elif page == "Suivi des pièces":
    page_header("Suivi des pièces", "Simulez la réponse du client à une demande de documents complémentaires.")
    st.info("Mode démonstration : aucun fichier n’est téléversé. Vous simulez seulement les pièces reçues.")
    if not API_CONNECTED:
        st.error("Pour suivre les pièces, démarrez Django et MySQL, puis rechargez cette page.")
    else:
        requests_waiting_docs = [d for d in API_DEMANDES if d["statut"] == "attente_documents"]
        analyses_waiting_docs = {}
        for item in API_ANALYSES:  # API order is newest first; keep the latest request.
            if item["decision_agent"] == "attente_documents":
                analyses_waiting_docs.setdefault(item["demande"], item)
        cases = [d for d in requests_waiting_docs if d["id"] in analyses_waiting_docs]
        if not cases:
            st.info("Aucun dossier n’attend actuellement de pièces. Demandez des pièces depuis la page de validation d’une recommandation.")
        else:
            target_id = st.session_state.pop("demande_pieces_id", None)
            labels = {f'{d["reference"]} — {d["client_nom"]}': d for d in cases}
            label_list = list(labels)
            default_index = next((i for i, d in enumerate(cases) if d["id"] == target_id), 0)
            selected_label = st.selectbox("Dossier à suivre", label_list, index=default_index, key="document_demand_select")
            demand = labels[selected_label]
            analysis = analyses_waiting_docs[demand["id"]]
            requested = analysis["pieces_demandees"]
            if not requested:
                client = next((c for c in API_CLIENTS if c["id"] == demand["client"]), None)
                bank_id = next((key for key, bank_name in ESTABLISHMENT_OPTIONS if bank_name == demand["etablissement_nom"]), None)
                kb_products = products_for_establishment(KNOWLEDGE_BASE, bank_id) if bank_id else []
                kb_product = next((p for p in kb_products if p["name"].casefold() == demand["produit_nom"].casefold()), None)
                ontology_docs = [label for _, label in required_documents(KNOWLEDGE_BASE, kb_product["id"], client["profil"])] if kb_product and client else []
                if ontology_docs:
                    st.warning("Cette ancienne décision n’avait pas enregistré sa liste. Cochez les pièces que l’agent avait demandées.")
                    requested = checkbox_list("Pièces manquantes à suivre", ontology_docs, f"legacy_requested_docs_{demand['id']}", ontology_docs)
                else:
                    st.warning("Cette ancienne décision n’avait pas enregistré ses pièces et l’ontologie n’en définit pas pour ce produit. Cochez les pièces fictives à suivre.")
                    requested = checkbox_list("Pièces manquantes à suivre", PIECES_DEMO, f"legacy_requested_docs_{demand['id']}", PIECES_DEMO[:2])
                if not requested:
                    st.info("Cochez au moins une pièce manquante pour activer la simulation.")
            st.markdown(f"**Pièces demandées :** {', '.join(requested) if requested else 'aucune sélectionnée'}")
            received = checkbox_list(
                "Cochez les pièces que le client a envoyées",
                requested,
                f"received_docs_{demand['id']}",
                [doc for doc in demand.get("pieces_recues", []) if doc in requested],
            )
            total_requested = len(requested)
            total_received = len(received)
            if total_requested and total_received == 0:
                scenario_state = "non_recues"
                st.warning(f"Aucune pièce reçue · 0/{total_requested}")
            elif total_received < total_requested:
                scenario_state = "incompletes"
                st.info(f"Dossier incomplet · {total_received}/{total_requested} pièces reçues")
            else:
                scenario_state = "completes"
                st.success(f"Dossier complet · {total_received}/{total_requested} pièces reçues")
            if st.button("Enregistrer les pièces reçues", type="primary", disabled=(not requested)):
                try:
                    api_simulate_document_receipt(demand["id"], scenario_state, received, requested)
                    if scenario_state == "completes":
                        client = next((c for c in API_CLIENTS if c["id"] == demand["client"]), None)
                        bank_id = next((key for key, bank_name in ESTABLISHMENT_OPTIONS if bank_name == demand["etablissement_nom"]), None)
                        products = products_for_establishment(KNOWLEDGE_BASE, bank_id) if bank_id else []
                        product = next((p for p in products if p["name"].casefold() == demand["produit_nom"].casefold()), None)
                        docs = required_documents(KNOWLEDGE_BASE, product["id"], client["profil"]) if product and client else []
                        for index in range(len(docs)):
                            st.session_state.pop(f"analysis_docs_{demand['id']}_{index}", None)
                        st.session_state["demande_a_analyser_id"] = demand["id"]
                        st.session_state["navigation_cible"] = "Analyser une demande"
                        st.session_state["message_confirmation"] = f"Toutes les pièces de {demand['reference']} sont reçues. Le dossier est de nouveau disponible pour analyse."
                    else:
                        st.session_state["message_confirmation"] = f"Réception enregistrée pour {demand['reference']} : {total_received}/{total_requested} pièces reçues."
                    st.rerun()
                except ApiUnavailable as exc:
                    st.error(f"Impossible d’enregistrer la simulation : {exc}")


elif page == "Règles et connaissances":
    page_header("Règles et connaissances", "Consultez les produits et règles chargés depuis l’ontologie.")
    counts = summarize(KNOWLEDGE_BASE)
    cols = st.columns(4)
    cols[0].metric("Classes", counts["classes"])
    cols[1].metric("Relations", counts["object_properties"])
    cols[2].metric("Attributs", counts["data_properties"])
    cols[3].metric("Individus / faits", counts["individuals"])
    institution_label = st.selectbox("Établissement à explorer", [label for _, label in ESTABLISHMENT_OPTIONS], key="kb_institution")
    institution_id = ESTABLISHMENT_LABELS[institution_label]
    products = products_for_establishment(KNOWLEDGE_BASE, institution_id)
    st.subheader("Produits et paramètres enregistrés")
    st.dataframe(pd.DataFrame([{"Produit": p["name"], "Durée max. (mois)": p["months_max"] or "Non renseignée", "Taux annuel (%)": p["annual_rate"] or "Non renseigné", "Taux annuel maximal (%)": p["max_annual_rate"] or "Non renseigné", "Montant max. (FCFA)": format_fcfa(p["amount_max"]) if p["amount_max"] else "Non renseigné", "Assurance obligatoire": "Oui" if p["insurance_required"] else "Non / non renseigné"} for p in products]), hide_index=True, use_container_width=True)
    st.subheader("Règles déclarées")
    rules = rules_for_establishment(KNOWLEDGE_BASE, institution_id)
    st.dataframe(pd.DataFrame([{"Code": r["code"], "Règle": r["libelle"], "Critère": r["critere"], "Seuil": r["seuil"] or "Selon le produit / à confirmer", "Conséquence": r["consequence"]} for r in rules]), hide_index=True, use_container_width=True)
    st.warning("Les faits OWL sont chargés pour la démonstration. Leur présence dans le fichier ne certifie pas leur exactitude métier ; vérifie notamment les sources et les seuils avant toute utilisation réelle.")

