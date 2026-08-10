from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, patch, mock_open
import os
import sys

import pytest
from fastapi.testclient import TestClient


sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def mock_database():
    with patch("main.get_database") as mock_get_database:
        conn = AsyncMock()
        mock_get_database.return_value = conn
        yield conn


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_list_clients(client, mock_database):
    mock_database.fetch.return_value = [
        {
            "id": 1,
            "name": "Atlas Energia Renovavel",
            "sector": "Energy",
            "country": "Brazil",
            "relationship_owner": "Marina Lopes",
            "deal_count": 2,
        }
    ]

    response = client.get("/api/v1/clients/")

    assert response.status_code == 200
    assert response.json()[0]["name"] == "Atlas Energia Renovavel"


def test_create_client(client, mock_database):
    mock_database.fetchrow.return_value = {
        "id": 4,
        "name": "Nova Foods",
        "sector": "Consumer",
        "country": "Brazil",
        "relationship_owner": "Ana Costa",
    }

    response = client.post(
        "/api/v1/clients/",
        json={
            "name": "Nova Foods",
            "sector": "Consumer",
            "country": "Brazil",
            "relationship_owner": "Ana Costa",
        },
    )

    assert response.status_code == 201
    assert response.json()["id"] == 4
    mock_database.fetchrow.assert_called_once()


def test_get_client_not_found(client, mock_database):
    mock_database.fetchrow.return_value = None

    response = client.get("/api/v1/clients/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Client not found."


def test_update_client(client, mock_database):
    mock_database.fetchrow.return_value = {
        "id": 1,
        "name": "Atlas Energia",
        "sector": "Energy",
        "country": "Brazil",
        "relationship_owner": "Marina Lopes",
    }

    response = client.put(
        "/api/v1/clients/1",
        json={"name": "Atlas Energia"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Atlas Energia"


def test_delete_client(client, mock_database):
    mock_database.execute.return_value = "DELETE 1"

    response = client.delete("/api/v1/clients/1")

    assert response.status_code == 200
    assert response.json()["message"] == "Client deleted successfully."


def test_list_deals_serializes_decimal_and_dates(client, mock_database):
    mock_database.fetch.return_value = [
        {
            "id": 1,
            "client_id": 1,
            "counterparty_client_id": 3,
            "client_name": "Atlas Energia Renovavel",
            "counterparty_client_name": "Orion Data Centers",
            "title": "Sell-side process",
            "deal_type": "M&A",
            "stage": "Prospecting",
            "transaction_value": Decimal("250000000.00"),
            "probability": 60,
            "expected_close_date": date(2026, 9, 30),
            "description": "Buyer outreach",
            "bankers": ["Clara Monteiro"],
            "open_tasks": 2,
        }
    ]

    response = client.get("/api/v1/deals/")

    assert response.status_code == 200
    body = response.json()[0]
    assert body["transaction_value"] == 250000000.0
    assert body["expected_close_date"] == "2026-09-30"
    assert body["counterparty_client_name"] == "Orion Data Centers"


def test_create_deal_requires_existing_client(client, mock_database):
    mock_database.fetchval.return_value = None

    response = client.post(
        "/api/v1/deals/",
        json={
            "client_id": 999,
            "title": "New mandate",
            "deal_type": "M&A",
            "stage": "Prospecting",
            "probability": 40,
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Client not found."


def test_create_deal(client, mock_database):
    mock_database.fetchval.return_value = 1
    mock_database.fetchrow.return_value = {
        "id": 10,
        "client_id": 1,
        "counterparty_client_id": None,
        "title": "IPO readiness",
        "deal_type": "ECM",
        "stage": "Pitch",
        "transaction_value": Decimal("500000000.00"),
        "probability": 45,
        "expected_close_date": None,
        "description": None,
    }

    response = client.post(
        "/api/v1/deals/",
        json={
            "client_id": 1,
            "title": "IPO readiness",
            "deal_type": "ECM",
            "stage": "Pitch",
            "transaction_value": 500000000,
            "probability": 45,
        },
    )

    assert response.status_code == 201
    assert response.json()["title"] == "IPO readiness"


def test_create_mna_deal_with_counterparty(client, mock_database):
    mock_database.fetchval.side_effect = [1, 1]
    mock_database.fetchrow.return_value = {
        "id": 11,
        "client_id": 1,
        "counterparty_client_id": 3,
        "title": "Sale to strategic buyer",
        "deal_type": "M&A",
        "stage": "Pitch",
        "transaction_value": Decimal("300000000.00"),
        "probability": 50,
        "expected_close_date": None,
        "description": None,
    }

    response = client.post(
        "/api/v1/deals/",
        json={
            "client_id": 1,
            "counterparty_client_id": 3,
            "title": "Sale to strategic buyer",
            "deal_type": "M&A",
            "stage": "Pitch",
            "transaction_value": 300000000,
            "probability": 50,
        },
    )

    assert response.status_code == 201
    assert response.json()["counterparty_client_id"] == 3


def test_create_mna_deal_requires_counterparty(client, mock_database):
    mock_database.fetchval.return_value = 1

    response = client.post(
        "/api/v1/deals/",
        json={
            "client_id": 1,
            "title": "Sale process",
            "deal_type": "M&A",
            "stage": "Pitch",
            "probability": 50,
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "M&A deals require a counterparty client."


def test_get_deal_with_assigned_bankers(client, mock_database):
    mock_database.fetchrow.return_value = {
        "id": 1,
        "client_id": 1,
        "counterparty_client_id": 3,
        "client_name": "Atlas Energia Renovavel",
        "counterparty_client_name": "Orion Data Centers",
        "title": "Sell-side process",
        "deal_type": "M&A",
        "stage": "Management Presentation",
        "transaction_value": Decimal("250000000.00"),
        "probability": 65,
        "expected_close_date": date(2026, 9, 30),
        "description": "Buyer outreach",
    }
    mock_database.fetch.return_value = [
        {
            "id": 2,
            "name": "Thiago Araujo",
            "email": "thiago.araujo@dealflowib.com",
            "role": "Vice President",
            "office": "Sao Paulo",
            "role_on_deal": "Execution lead",
        }
    ]

    response = client.get("/api/v1/deals/1")

    assert response.status_code == 200
    body = response.json()
    assert body["client_name"] == "Atlas Energia Renovavel"
    assert body["counterparty_client_name"] == "Orion Data Centers"
    assert body["bankers"][0]["role_on_deal"] == "Execution lead"


def test_update_mna_counterparty(client, mock_database):
    mock_database.fetchrow.side_effect = [
        {
            "id": 1,
            "client_id": 1,
            "counterparty_client_id": 2,
            "title": "Sell-side process",
            "deal_type": "M&A",
            "stage": "Pitch",
            "transaction_value": Decimal("250000000.00"),
            "probability": 50,
            "expected_close_date": None,
            "description": None,
        },
        {
            "id": 1,
            "client_id": 1,
            "counterparty_client_id": 3,
            "title": "Sell-side process",
            "deal_type": "M&A",
            "stage": "Pitch",
            "transaction_value": Decimal("250000000.00"),
            "probability": 50,
            "expected_close_date": None,
            "description": None,
        },
    ]
    mock_database.fetchval.side_effect = [1, 1]

    response = client.put(
        "/api/v1/deals/1",
        json={"counterparty_client_id": 3},
    )

    assert response.status_code == 200
    assert response.json()["counterparty_client_id"] == 3


def test_assign_banker_to_deal(client, mock_database):
    mock_database.fetchval.side_effect = [1, 1]
    mock_database.fetchrow.return_value = {
        "deal_id": 1,
        "banker_id": 2,
        "role_on_deal": "Execution lead",
    }

    response = client.put(
        "/api/v1/deals/1/bankers/2",
        json={"role_on_deal": "Execution lead"},
    )

    assert response.status_code == 200
    assert response.json()["role_on_deal"] == "Execution lead"


def test_remove_banker_assignment_not_found(client, mock_database):
    mock_database.execute.return_value = "DELETE 0"

    response = client.delete("/api/v1/deals/1/bankers/99")

    assert response.status_code == 404
    assert response.json()["detail"] == "Deal assignment not found."


def test_create_task(client, mock_database):
    mock_database.fetchval.return_value = 1
    mock_database.fetchrow.return_value = {
        "id": 1,
        "deal_id": 1,
        "title": "Update model",
        "owner": "Pedro Sato",
        "due_date": None,
        "status": "Open",
        "priority": "High",
    }

    response = client.post(
        "/api/v1/tasks/",
        json={
            "deal_id": 1,
            "title": "Update model",
            "owner": "Pedro Sato",
            "status": "Open",
            "priority": "High",
        },
    )

    assert response.status_code == 201
    assert response.json()["priority"] == "High"


def test_update_task_not_found(client, mock_database):
    mock_database.fetchrow.return_value = None

    response = client.put("/api/v1/tasks/404", json={"status": "Done"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Task not found."


@patch("builtins.open", new_callable=mock_open, read_data="SELECT 1;")
def test_reset_database(mock_file, client, mock_database):
    mock_database.execute.return_value = "OK"

    response = client.delete("/api/v1/reset")

    assert response.status_code == 200
    assert response.json()["message"] == "Database reset successfully."
    assert mock_database.execute.call_count == 2
