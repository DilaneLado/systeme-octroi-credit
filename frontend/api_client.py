import os

import requests


API_BASE_URL = os.getenv("CREDIT_API_URL", "http://127.0.0.1:8000/api").rstrip("/")
TIMEOUT_SECONDS = 3


class ApiUnavailable(RuntimeError):
    pass


def _request(method, path, **kwargs):
    try:
        response = requests.request(
            method,
            f"{API_BASE_URL}/{path.lstrip('/')}",
            timeout=TIMEOUT_SECONDS,
            **kwargs,
        )
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as exc:
        raise ApiUnavailable(str(exc)) from exc


def get_clients():
    return _request("GET", "clients/")


def get_etablissements():
    return _request("GET", "etablissements/")


def create_client(payload):
    return _request("POST", "clients/", json=payload)


def get_demandes():
    return _request("GET", "demandes/")


def create_demande(payload):
    return _request("POST", "demandes/", json=payload)


def simulate_document_receipt(demande_id, etat_pieces, pieces_recues, pieces_demandees=None):
    return _request(
        "POST",
        f"demandes/{demande_id}/simuler-reception-pieces/",
        json={
            "etat_pieces": etat_pieces,
            "pieces_recues": pieces_recues,
            "pieces_demandees": pieces_demandees or [],
        },
    )


def get_produits():
    return _request("GET", "demandes/produits/")


def get_tableau_de_bord():
    return _request("GET", "tableau-de-bord/")


def save_analysis(payload):
    return _request("POST", "analyses/enregistrer/", json=payload)


def get_analyses():
    return _request("GET", "analyses/")


def validate_analysis(analysis_id, decision_agent, commentaire_agent="", agent_validateur="", pieces_demandees=None):
    return _request(
        "POST",
        f"analyses/{analysis_id}/valider/",
        json={
            "decision_agent": decision_agent,
            "commentaire_agent": commentaire_agent,
            "agent_validateur": agent_validateur,
            "pieces_demandees": pieces_demandees or [],
        },
    )
