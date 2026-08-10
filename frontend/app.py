import os

import requests
from flask import Flask, flash, redirect, render_template, request, url_for


app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dealflow-dev-secret")

API_URL = os.getenv("API_URL", "http://backend:8000/api/v1").rstrip("/")


def api_request(method, path, **kwargs):
    try:
        response = requests.request(method, f"{API_URL}{path}", timeout=5, **kwargs)
    except requests.RequestException as exc:
        flash(f"API communication error: {exc}", "error")
        return None

    if response.status_code >= 400:
        detail = "Request failed."
        try:
            detail = response.json().get("detail", detail)
        except ValueError:
            detail = response.text or detail
        flash(detail, "error")
        return None

    if not response.text:
        return None

    return response.json()


def optional_date(value):
    return value or None


def optional_float(value):
    return float(value) if value else None


def optional_int(value):
    return int(value) if value else None


@app.route("/")
def dashboard():
    clients = api_request("GET", "/clients/") or []
    bankers = api_request("GET", "/bankers/") or []
    deals = api_request("GET", "/deals/") or []
    tasks = api_request("GET", "/tasks/") or []

    total_pipeline = sum(float(deal.get("transaction_value") or 0) for deal in deals)
    weighted_pipeline = sum(
        float(deal.get("transaction_value") or 0)
        * int(deal.get("probability") or 0)
        / 100
        for deal in deals
    )
    open_tasks = [task for task in tasks if task.get("status") != "Done"]

    return render_template(
        "dashboard.html",
        active_page="dashboard",
        clients=clients,
        bankers=bankers,
        deals=deals,
        tasks=tasks,
        total_pipeline=total_pipeline,
        weighted_pipeline=weighted_pipeline,
        open_tasks=open_tasks,
    )


@app.route("/clientes", methods=["GET", "POST"])
def clients():
    if request.method == "POST":
        payload = {
            "name": request.form["name"],
            "sector": request.form["sector"],
            "country": request.form["country"],
            "relationship_owner": request.form["relationship_owner"],
        }
        created = api_request("POST", "/clients/", json=payload)
        if created:
            flash("Client created.", "success")
            return redirect(url_for("clients"))

    clients_data = api_request("GET", "/clients/") or []
    return render_template(
        "clientes.html",
        active_page="clientes",
        clients=clients_data,
    )


@app.route("/clientes/<int:client_id>/editar", methods=["GET", "POST"])
def edit_client(client_id):
    if request.method == "POST":
        payload = {
            "name": request.form["name"],
            "sector": request.form["sector"],
            "country": request.form["country"],
            "relationship_owner": request.form["relationship_owner"],
        }
        updated = api_request("PUT", f"/clients/{client_id}", json=payload)
        if updated:
            flash("Client updated.", "success")
            return redirect(url_for("clients"))

    client = api_request("GET", f"/clients/{client_id}")
    if not client:
        return redirect(url_for("clients"))
    return render_template(
        "editar_cliente.html",
        active_page="clientes",
        client=client,
    )


@app.route("/clientes/<int:client_id>/excluir", methods=["POST"])
def delete_client(client_id):
    deleted = api_request("DELETE", f"/clients/{client_id}")
    if deleted:
        flash("Client deleted.", "success")
    return redirect(url_for("clients"))


@app.route("/bankers", methods=["GET", "POST"])
def bankers():
    if request.method == "POST":
        payload = {
            "name": request.form["name"],
            "email": request.form["email"],
            "role": request.form["role"],
            "office": request.form["office"],
        }
        created = api_request("POST", "/bankers/", json=payload)
        if created:
            flash("Banker created.", "success")
            return redirect(url_for("bankers"))

    bankers_data = api_request("GET", "/bankers/") or []
    return render_template(
        "bankers.html",
        active_page="bankers",
        bankers=bankers_data,
    )


@app.route("/bankers/<int:banker_id>/editar", methods=["GET", "POST"])
def edit_banker(banker_id):
    if request.method == "POST":
        payload = {
            "name": request.form["name"],
            "email": request.form["email"],
            "role": request.form["role"],
            "office": request.form["office"],
        }
        updated = api_request("PUT", f"/bankers/{banker_id}", json=payload)
        if updated:
            flash("Banker updated.", "success")
            return redirect(url_for("bankers"))

    banker = api_request("GET", f"/bankers/{banker_id}")
    if not banker:
        return redirect(url_for("bankers"))
    return render_template(
        "editar_banker.html",
        active_page="bankers",
        banker=banker,
    )


@app.route("/bankers/<int:banker_id>/excluir", methods=["POST"])
def delete_banker(banker_id):
    deleted = api_request("DELETE", f"/bankers/{banker_id}")
    if deleted:
        flash("Banker deleted.", "success")
    return redirect(url_for("bankers"))


@app.route("/deals", methods=["GET", "POST"])
def deals():
    if request.method == "POST":
        payload = {
            "client_id": int(request.form["client_id"]),
            "counterparty_client_id": optional_int(
                request.form.get("counterparty_client_id")
            ),
            "title": request.form["title"],
            "deal_type": request.form["deal_type"],
            "stage": request.form["stage"],
            "transaction_value": optional_float(request.form.get("transaction_value")),
            "probability": int(request.form["probability"]),
            "expected_close_date": optional_date(request.form.get("expected_close_date")),
            "description": request.form.get("description") or None,
        }
        created = api_request("POST", "/deals/", json=payload)
        if created:
            flash("Deal created.", "success")
            return redirect(url_for("deals"))

    clients_data = api_request("GET", "/clients/") or []
    deals_data = api_request("GET", "/deals/") or []
    return render_template(
        "deals.html",
        active_page="deals",
        clients=clients_data,
        deals=deals_data,
    )


@app.route("/deals/<int:deal_id>", methods=["GET"])
def deal_detail(deal_id):
    deal = api_request("GET", f"/deals/{deal_id}")
    if not deal:
        return redirect(url_for("deals"))
    bankers_data = api_request("GET", "/bankers/") or []
    tasks = api_request("GET", f"/tasks/?deal_id={deal_id}") or []
    return render_template(
        "deal_detail.html",
        active_page="deals",
        deal=deal,
        bankers=bankers_data,
        tasks=tasks,
    )


@app.route("/deals/<int:deal_id>/editar", methods=["GET", "POST"])
def edit_deal(deal_id):
    if request.method == "POST":
        payload = {
            "client_id": optional_int(request.form.get("client_id")),
            "counterparty_client_id": optional_int(
                request.form.get("counterparty_client_id")
            ),
            "title": request.form["title"],
            "deal_type": request.form["deal_type"],
            "stage": request.form["stage"],
            "transaction_value": optional_float(request.form.get("transaction_value")),
            "probability": int(request.form["probability"]),
            "expected_close_date": optional_date(request.form.get("expected_close_date")),
            "description": request.form.get("description") or None,
        }
        updated = api_request("PUT", f"/deals/{deal_id}", json=payload)
        if updated:
            flash("Deal updated.", "success")
            return redirect(url_for("deal_detail", deal_id=deal_id))

    deal = api_request("GET", f"/deals/{deal_id}")
    clients_data = api_request("GET", "/clients/") or []
    if not deal:
        return redirect(url_for("deals"))
    return render_template(
        "editar_deal.html",
        active_page="deals",
        deal=deal,
        clients=clients_data,
    )


@app.route("/deals/<int:deal_id>/excluir", methods=["POST"])
def delete_deal(deal_id):
    deleted = api_request("DELETE", f"/deals/{deal_id}")
    if deleted:
        flash("Deal deleted.", "success")
    return redirect(url_for("deals"))


@app.route("/deals/<int:deal_id>/bankers", methods=["POST"])
def assign_banker(deal_id):
    banker_id = int(request.form["banker_id"])
    payload = {"role_on_deal": request.form["role_on_deal"]}
    assigned = api_request(
        "PUT", f"/deals/{deal_id}/bankers/{banker_id}", json=payload
    )
    if assigned:
        flash("Banker assigned to deal.", "success")
    return redirect(url_for("deal_detail", deal_id=deal_id))


@app.route("/deals/<int:deal_id>/bankers/<int:banker_id>/remover", methods=["POST"])
def remove_banker(deal_id, banker_id):
    removed = api_request("DELETE", f"/deals/{deal_id}/bankers/{banker_id}")
    if removed:
        flash("Banker removed from deal.", "success")
    return redirect(url_for("deal_detail", deal_id=deal_id))


@app.route("/tarefas", methods=["GET", "POST"])
def tasks():
    if request.method == "POST":
        payload = {
            "deal_id": int(request.form["deal_id"]),
            "title": request.form["title"],
            "owner": request.form["owner"],
            "due_date": optional_date(request.form.get("due_date")),
            "status": request.form["status"],
            "priority": request.form["priority"],
        }
        created = api_request("POST", "/tasks/", json=payload)
        if created:
            flash("Task created.", "success")
            return redirect(url_for("tasks"))

    deals_data = api_request("GET", "/deals/") or []
    tasks_data = api_request("GET", "/tasks/") or []
    return render_template(
        "tarefas.html",
        active_page="tarefas",
        deals=deals_data,
        tasks=tasks_data,
    )


@app.route("/tarefas/<int:task_id>/status", methods=["POST"])
def update_task_status(task_id):
    updated = api_request(
        "PUT",
        f"/tasks/{task_id}",
        json={"status": request.form["status"]},
    )
    if updated:
        flash("Task status updated.", "success")
    return redirect(request.referrer or url_for("tasks"))


@app.route("/tarefas/<int:task_id>/excluir", methods=["POST"])
def delete_task(task_id):
    deleted = api_request("DELETE", f"/tasks/{task_id}")
    if deleted:
        flash("Task deleted.", "success")
    return redirect(request.referrer or url_for("tasks"))


@app.route("/reset", methods=["POST"])
def reset():
    reset_result = api_request("DELETE", "/reset")
    if reset_result:
        flash("Demo database restored.", "success")
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
        port=3000,
        host="0.0.0.0",
    )
