"""Lecture légère du RDF/XML du domaine crédit pour le prototype Streamlit.

Les individus de ce fichier OWL sont des exemples de connaissance, pas la base
opérationnelle des clients. Le moteur de démonstration interprète explicitement
les règles R1-R7 ; OWL ne les exécute pas automatiquement.
"""

from pathlib import Path
from xml.etree import ElementTree as ET


ONTOLOGY_PATH = (
    Path(__file__).resolve().parents[1]
    / "ontologie"
    / "ontology"
    / "octroi_credit_complet_faits.owl"
)
RDF_RESOURCE = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}resource"
RDF_ABOUT = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about"


def _local_name(iri):
    return iri.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _value(element):
    resource = element.attrib.get(RDF_RESOURCE)
    return _local_name(resource) if resource else (element.text or "").strip()


def load_knowledge_base(path=ONTOLOGY_PATH):
    """Parse les déclarations et individus utiles depuis le fichier RDF/XML."""
    root = ET.parse(path).getroot()
    declarations = {"Class": [], "ObjectProperty": [], "DatatypeProperty": []}
    individuals = {}

    for child in root:
        kind = child.tag.rsplit("}", 1)[-1]
        if kind in declarations:
            declarations[kind].append(_local_name(child.attrib.get(RDF_ABOUT, "")))
        elif kind == "NamedIndividual":
            name = _local_name(child.attrib.get(RDF_ABOUT, ""))
            properties = {}
            individual_type = ""
            for assertion in child:
                prop = assertion.tag.rsplit("}", 1)[-1]
                val = _value(assertion)
                if prop == "type":
                    individual_type = val
                else:
                    properties.setdefault(prop, []).append(val)
            individuals[name] = {"type": individual_type, **properties}

    return {"declarations": declarations, "individuals": individuals}


def _first(individual, key, default=""):
    values = individual.get(key, [])
    return values[0] if values else default


def establishments(kb):
    pairs = [
        (name, _first(item, "nom_etablissement", name))
        for name, item in kb["individuals"].items()
        if item["type"] == "EtablissementFinancier"
    ]
    return sorted(pairs, key=lambda pair: pair[1])


def products_for_establishment(kb, establishment):
    products = []
    for name, item in kb["individuals"].items():
        if item["type"] not in {
            "CreditScolaire", "CreditConsommation", "CreditAutomobile", "CreditImmobilier", "ProduitCredit"
        }:
            continue
        if establishment not in item.get("proposer", []):
            continue
        products.append({
            "id": name,
            "name": _first(item, "libelle_produit", name),
            "type": item["type"],
            "months_max": int(_first(item, "duree_max_mois", "0") or 0),
            "months_min": int(_first(item, "duree_min_mois", "0") or 0),
            "annual_rate": float(_first(item, "taux_annuel", "0") or 0),
            "max_annual_rate": float(_first(item, "taux_maximal_annuel", "0") or 0),
            "amount_max": float(_first(item, "montant_max_fcfa", "0") or 0),
            "insurance_required": _first(item, "assurance_obligatoire", "false").lower() == "true",
        })
    return products


def rules_for_establishment(kb, establishment):
    rules = []
    for name, item in kb["individuals"].items():
        if item["type"] != "Regle" or establishment not in item.get("definir_regle", []):
            continue
        rule = {key: _first(item, key) for key in (
            "code", "critere", "operateur", "seuil", "unite", "type_client_cible",
            "type_regle", "consequence", "ordre", "libelle", "message_explication",
            "condition_application",
        )}
        rule["id"] = name
        rules.append(rule)
    return sorted(rules, key=lambda rule: int(rule["ordre"] or 0))


def required_documents(kb, product_id, client_type):
    labels = {
        name: _first(item, "libelle_document", name)
        for name, item in kb["individuals"].items()
        if item["type"] == "TypeDocument"
    }
    required = []
    for item in kb["individuals"].values():
        if item["type"] != "DocumentExige" or product_id not in item.get("exiger_produit", []):
            continue
        audience = _first(item, "exige_pour", "tous").lower()
        if audience not in ("tous", "salarié", "salarie", "fonctionnaire", "salarie_du_prive", client_type.lower()):
            continue
        document_type = _first(item, "exiger_type_document")
        if document_type in labels:
            required.append((document_type, labels[document_type]))
    return list(dict.fromkeys(required))


def summarize(kb):
    return {
        "classes": len(kb["declarations"]["Class"]),
        "object_properties": len(kb["declarations"]["ObjectProperty"]),
        "data_properties": len(kb["declarations"]["DatatypeProperty"]),
        "individuals": len(kb["individuals"]),
    }
