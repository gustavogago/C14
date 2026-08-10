from datetime import date, datetime
from decimal import Decimal
from contextlib import asynccontextmanager
from typing import Optional
import asyncio
import os
import time

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

try:
    import asyncpg
except ModuleNotFoundError:
    class _AsyncpgUnavailable:
        class PostgresError(Exception):
            pass

        class UniqueViolationError(PostgresError):
            pass

        @staticmethod
        async def connect(*args, **kwargs):
            raise RuntimeError("asyncpg is required to connect to PostgreSQL.")

    asyncpg = _AsyncpgUnavailable()


class ClientCreate(BaseModel):
    name: str
    sector: str
    country: str
    relationship_owner: str


class ClientUpdate(BaseModel):
    name: Optional[str] = None
    sector: Optional[str] = None
    country: Optional[str] = None
    relationship_owner: Optional[str] = None


class BankerCreate(BaseModel):
    name: str
    email: str
    role: str
    office: str


class BankerUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    office: Optional[str] = None


class DealCreate(BaseModel):
    client_id: int
    counterparty_client_id: Optional[int] = None
    title: str
    deal_type: str
    stage: str = "Prospecting"
    transaction_value: Optional[float] = None
    probability: int = 50
    expected_close_date: Optional[date] = None
    description: Optional[str] = None


class DealUpdate(BaseModel):
    client_id: Optional[int] = None
    counterparty_client_id: Optional[int] = None
    title: Optional[str] = None
    deal_type: Optional[str] = None
    stage: Optional[str] = None
    transaction_value: Optional[float] = None
    probability: Optional[int] = None
    expected_close_date: Optional[date] = None
    description: Optional[str] = None


class DealBankerAssignment(BaseModel):
    role_on_deal: str = "Execution team"


class TaskCreate(BaseModel):
    deal_id: int
    title: str
    owner: str
    due_date: Optional[date] = None
    status: str = "Open"
    priority: str = "Medium"


class TaskUpdate(BaseModel):
    deal_id: Optional[int] = None
    title: Optional[str] = None
    owner: Optional[str] = None
    due_date: Optional[date] = None
    status: Optional[str] = None
    priority: Optional[str] = None


async def get_database():
    database_url = os.getenv(
        "PGURL", "postgres://postgres:postgres@db:5432/dealflow_ib"
    )
    return await asyncpg.connect(database_url)


def api_row(row):
    if row is None:
        return None

    data = dict(row)
    for key, value in list(data.items()):
        if isinstance(value, Decimal):
            data[key] = float(value)
        elif isinstance(value, (date, datetime)):
            data[key] = value.isoformat()
    return data


def api_rows(rows):
    return [api_row(row) for row in rows]


def is_mna(deal_type: Optional[str]):
    return (deal_type or "").strip().lower() in {"m&a", "ma", "merger and acquisition"}


async def validate_deal_clients(conn, client_id, counterparty_client_id, deal_type):
    client_exists = await conn.fetchval("SELECT 1 FROM clients WHERE id=$1", client_id)
    if not client_exists:
        raise HTTPException(status_code=404, detail="Client not found.")

    if is_mna(deal_type) and counterparty_client_id is None:
        raise HTTPException(
            status_code=400,
            detail="M&A deals require a counterparty client.",
        )

    if counterparty_client_id is None:
        return

    if counterparty_client_id == client_id:
        raise HTTPException(
            status_code=400,
            detail="Counterparty client must be different from the main client.",
        )

    counterparty_exists = await conn.fetchval(
        "SELECT 1 FROM clients WHERE id=$1", counterparty_client_id
    )
    if not counterparty_exists:
        raise HTTPException(status_code=404, detail="Counterparty client not found.")


async def initialize_database():
    init_sql = os.getenv("INIT_SQL", "db/init.sql")

    for _ in range(15):
        try:
            conn = await get_database()
            try:
                with open(init_sql, "r", encoding="utf-8") as sql_file:
                    await conn.execute(sql_file.read())
                return
            finally:
                await conn.close()
        except (OSError, asyncpg.PostgresError):
            await asyncio.sleep(1)

    conn = await get_database()
    try:
        with open(init_sql, "r", encoding="utf-8") as sql_file:
            await conn.execute(sql_file.read())
    finally:
        await conn.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await initialize_database()
    yield


app = FastAPI(
    title="DealFlow IB API",
    description="API para controle de pipeline de deals em Investment Banking.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    duration = time.time() - start
    print(f"{request.method} {request.url.path} - {duration:.4f}s")
    return response


@app.get("/health")
async def health():
    return {"status": "ok", "service": "dealflow-ib-api"}


@app.get("/api/v1/clients/")
async def list_clients():
    conn = await get_database()
    try:
        rows = await conn.fetch(
            """
            SELECT c.*,
                   COUNT(DISTINCT d.id) AS deal_count
            FROM clients c
            LEFT JOIN deals d
                ON d.client_id = c.id OR d.counterparty_client_id = c.id
            GROUP BY c.id
            ORDER BY c.name
            """
        )
        return api_rows(rows)
    finally:
        await conn.close()


@app.post("/api/v1/clients/", status_code=201)
async def create_client(client: ClientCreate):
    conn = await get_database()
    try:
        row = await conn.fetchrow(
            """
            INSERT INTO clients (name, sector, country, relationship_owner)
            VALUES ($1, $2, $3, $4)
            RETURNING *
            """,
            client.name,
            client.sector,
            client.country,
            client.relationship_owner,
        )
        return api_row(row)
    except asyncpg.UniqueViolationError as exc:
        raise HTTPException(status_code=400, detail="Client already exists.") from exc
    finally:
        await conn.close()


@app.get("/api/v1/clients/{client_id}")
async def get_client(client_id: int):
    conn = await get_database()
    try:
        row = await conn.fetchrow("SELECT * FROM clients WHERE id=$1", client_id)
        if not row:
            raise HTTPException(status_code=404, detail="Client not found.")
        return api_row(row)
    finally:
        await conn.close()


@app.put("/api/v1/clients/{client_id}")
async def update_client(client_id: int, client: ClientUpdate):
    conn = await get_database()
    try:
        row = await conn.fetchrow(
            """
            UPDATE clients
            SET name = COALESCE($1, name),
                sector = COALESCE($2, sector),
                country = COALESCE($3, country),
                relationship_owner = COALESCE($4, relationship_owner)
            WHERE id = $5
            RETURNING *
            """,
            client.name,
            client.sector,
            client.country,
            client.relationship_owner,
            client_id,
        )
        if not row:
            raise HTTPException(status_code=404, detail="Client not found.")
        return api_row(row)
    except asyncpg.UniqueViolationError as exc:
        raise HTTPException(status_code=400, detail="Client already exists.") from exc
    finally:
        await conn.close()


@app.delete("/api/v1/clients/{client_id}")
async def delete_client(client_id: int):
    conn = await get_database()
    try:
        result = await conn.execute("DELETE FROM clients WHERE id=$1", client_id)
        if result == "DELETE 0":
            raise HTTPException(status_code=404, detail="Client not found.")
        return {"message": "Client deleted successfully."}
    finally:
        await conn.close()


@app.get("/api/v1/bankers/")
async def list_bankers():
    conn = await get_database()
    try:
        rows = await conn.fetch(
            """
            SELECT b.*,
                   COUNT(db.deal_id) AS active_deals
            FROM bankers b
            LEFT JOIN deal_bankers db ON db.banker_id = b.id
            GROUP BY b.id
            ORDER BY b.name
            """
        )
        return api_rows(rows)
    finally:
        await conn.close()


@app.post("/api/v1/bankers/", status_code=201)
async def create_banker(banker: BankerCreate):
    conn = await get_database()
    try:
        row = await conn.fetchrow(
            """
            INSERT INTO bankers (name, email, role, office)
            VALUES ($1, $2, $3, $4)
            RETURNING *
            """,
            banker.name,
            banker.email,
            banker.role,
            banker.office,
        )
        return api_row(row)
    except asyncpg.UniqueViolationError as exc:
        raise HTTPException(status_code=400, detail="Banker email already exists.") from exc
    finally:
        await conn.close()


@app.get("/api/v1/bankers/{banker_id}")
async def get_banker(banker_id: int):
    conn = await get_database()
    try:
        row = await conn.fetchrow("SELECT * FROM bankers WHERE id=$1", banker_id)
        if not row:
            raise HTTPException(status_code=404, detail="Banker not found.")
        return api_row(row)
    finally:
        await conn.close()


@app.put("/api/v1/bankers/{banker_id}")
async def update_banker(banker_id: int, banker: BankerUpdate):
    conn = await get_database()
    try:
        row = await conn.fetchrow(
            """
            UPDATE bankers
            SET name = COALESCE($1, name),
                email = COALESCE($2, email),
                role = COALESCE($3, role),
                office = COALESCE($4, office)
            WHERE id = $5
            RETURNING *
            """,
            banker.name,
            banker.email,
            banker.role,
            banker.office,
            banker_id,
        )
        if not row:
            raise HTTPException(status_code=404, detail="Banker not found.")
        return api_row(row)
    except asyncpg.UniqueViolationError as exc:
        raise HTTPException(status_code=400, detail="Banker email already exists.") from exc
    finally:
        await conn.close()


@app.delete("/api/v1/bankers/{banker_id}")
async def delete_banker(banker_id: int):
    conn = await get_database()
    try:
        result = await conn.execute("DELETE FROM bankers WHERE id=$1", banker_id)
        if result == "DELETE 0":
            raise HTTPException(status_code=404, detail="Banker not found.")
        return {"message": "Banker deleted successfully."}
    finally:
        await conn.close()


@app.get("/api/v1/deals/")
async def list_deals(stage: Optional[str] = None, client_id: Optional[int] = None):
    conn = await get_database()
    try:
        query = """
            SELECT d.*,
                   c.name AS client_name,
                   cp.name AS counterparty_client_name,
                   COALESCE(
                       ARRAY_AGG(DISTINCT b.name ORDER BY b.name)
                       FILTER (WHERE b.id IS NOT NULL),
                       '{}'
                   ) AS bankers,
                   COUNT(DISTINCT t.id) FILTER (WHERE t.status <> 'Done') AS open_tasks
            FROM deals d
            JOIN clients c ON c.id = d.client_id
            LEFT JOIN clients cp ON cp.id = d.counterparty_client_id
            LEFT JOIN deal_bankers db ON db.deal_id = d.id
            LEFT JOIN bankers b ON b.id = db.banker_id
            LEFT JOIN execution_tasks t ON t.deal_id = d.id
            WHERE ($1::text IS NULL OR d.stage = $1)
              AND (
                  $2::int IS NULL
                  OR d.client_id = $2
                  OR d.counterparty_client_id = $2
              )
            GROUP BY d.id, c.name, cp.name
            ORDER BY d.expected_close_date NULLS LAST, d.id
        """
        rows = await conn.fetch(query, stage, client_id)
        return api_rows(rows)
    finally:
        await conn.close()


@app.post("/api/v1/deals/", status_code=201)
async def create_deal(deal: DealCreate):
    conn = await get_database()
    try:
        await validate_deal_clients(
            conn,
            deal.client_id,
            deal.counterparty_client_id,
            deal.deal_type,
        )

        row = await conn.fetchrow(
            """
            INSERT INTO deals (
                client_id, counterparty_client_id, title, deal_type, stage,
                transaction_value, probability, expected_close_date, description
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            RETURNING *
            """,
            deal.client_id,
            deal.counterparty_client_id,
            deal.title,
            deal.deal_type,
            deal.stage,
            deal.transaction_value,
            deal.probability,
            deal.expected_close_date,
            deal.description,
        )
        return api_row(row)
    except asyncpg.UniqueViolationError as exc:
        raise HTTPException(
            status_code=400,
            detail="Deal already exists for this client.",
        ) from exc
    finally:
        await conn.close()


@app.get("/api/v1/deals/{deal_id}")
async def get_deal(deal_id: int):
    conn = await get_database()
    try:
        row = await conn.fetchrow(
            """
            SELECT d.*,
                   c.name AS client_name,
                   cp.name AS counterparty_client_name
            FROM deals d
            JOIN clients c ON c.id = d.client_id
            LEFT JOIN clients cp ON cp.id = d.counterparty_client_id
            WHERE d.id = $1
            """,
            deal_id,
        )
        if not row:
            raise HTTPException(status_code=404, detail="Deal not found.")

        bankers = await conn.fetch(
            """
            SELECT b.id, b.name, b.email, b.role, b.office, db.role_on_deal
            FROM deal_bankers db
            JOIN bankers b ON b.id = db.banker_id
            WHERE db.deal_id = $1
            ORDER BY b.name
            """,
            deal_id,
        )
        deal = api_row(row)
        deal["bankers"] = api_rows(bankers)
        return deal
    finally:
        await conn.close()


@app.put("/api/v1/deals/{deal_id}")
async def update_deal(deal_id: int, deal: DealUpdate):
    conn = await get_database()
    try:
        current = await conn.fetchrow("SELECT * FROM deals WHERE id=$1", deal_id)
        if not current:
            raise HTTPException(status_code=404, detail="Deal not found.")

        fields_set = getattr(deal, "model_fields_set", None)
        if fields_set is None:
            fields_set = getattr(deal, "__fields_set__", set())
        next_client_id = (
            deal.client_id
            if "client_id" in fields_set and deal.client_id is not None
            else current["client_id"]
        )
        next_counterparty_id = (
            deal.counterparty_client_id
            if "counterparty_client_id" in fields_set
            else current["counterparty_client_id"]
        )
        next_deal_type = (
            deal.deal_type
            if "deal_type" in fields_set and deal.deal_type is not None
            else current["deal_type"]
        )
        await validate_deal_clients(
            conn,
            next_client_id,
            next_counterparty_id,
            next_deal_type,
        )

        row = await conn.fetchrow(
            """
            UPDATE deals
            SET client_id = $1,
                counterparty_client_id = $2,
                title = COALESCE($3, title),
                deal_type = COALESCE($4, deal_type),
                stage = COALESCE($5, stage),
                transaction_value = COALESCE($6, transaction_value),
                probability = COALESCE($7, probability),
                expected_close_date = COALESCE($8, expected_close_date),
                description = COALESCE($9, description)
            WHERE id = $10
            RETURNING *
            """,
            next_client_id,
            next_counterparty_id,
            deal.title,
            deal.deal_type,
            deal.stage,
            deal.transaction_value,
            deal.probability,
            deal.expected_close_date,
            deal.description,
            deal_id,
        )
        return api_row(row)
    finally:
        await conn.close()


@app.delete("/api/v1/deals/{deal_id}")
async def delete_deal(deal_id: int):
    conn = await get_database()
    try:
        result = await conn.execute("DELETE FROM deals WHERE id=$1", deal_id)
        if result == "DELETE 0":
            raise HTTPException(status_code=404, detail="Deal not found.")
        return {"message": "Deal deleted successfully."}
    finally:
        await conn.close()


@app.put("/api/v1/deals/{deal_id}/bankers/{banker_id}")
async def assign_banker(
    deal_id: int, banker_id: int, assignment: DealBankerAssignment
):
    conn = await get_database()
    try:
        deal_exists = await conn.fetchval("SELECT 1 FROM deals WHERE id=$1", deal_id)
        if not deal_exists:
            raise HTTPException(status_code=404, detail="Deal not found.")

        banker_exists = await conn.fetchval(
            "SELECT 1 FROM bankers WHERE id=$1", banker_id
        )
        if not banker_exists:
            raise HTTPException(status_code=404, detail="Banker not found.")

        row = await conn.fetchrow(
            """
            INSERT INTO deal_bankers (deal_id, banker_id, role_on_deal)
            VALUES ($1, $2, $3)
            ON CONFLICT (deal_id, banker_id)
            DO UPDATE SET role_on_deal = EXCLUDED.role_on_deal
            RETURNING *
            """,
            deal_id,
            banker_id,
            assignment.role_on_deal,
        )
        return api_row(row)
    finally:
        await conn.close()


@app.delete("/api/v1/deals/{deal_id}/bankers/{banker_id}")
async def remove_banker_from_deal(deal_id: int, banker_id: int):
    conn = await get_database()
    try:
        result = await conn.execute(
            """
            DELETE FROM deal_bankers
            WHERE deal_id=$1 AND banker_id=$2
            """,
            deal_id,
            banker_id,
        )
        if result == "DELETE 0":
            raise HTTPException(status_code=404, detail="Deal assignment not found.")
        return {"message": "Banker removed from deal successfully."}
    finally:
        await conn.close()


@app.get("/api/v1/tasks/")
async def list_tasks(deal_id: Optional[int] = None, status: Optional[str] = None):
    conn = await get_database()
    try:
        rows = await conn.fetch(
            """
            SELECT t.*, d.title AS deal_title, c.name AS client_name
            FROM execution_tasks t
            JOIN deals d ON d.id = t.deal_id
            JOIN clients c ON c.id = d.client_id
            WHERE ($1::int IS NULL OR t.deal_id = $1)
              AND ($2::text IS NULL OR t.status = $2)
            ORDER BY t.due_date NULLS LAST, t.id
            """,
            deal_id,
            status,
        )
        return api_rows(rows)
    finally:
        await conn.close()


@app.post("/api/v1/tasks/", status_code=201)
async def create_task(task: TaskCreate):
    conn = await get_database()
    try:
        deal_exists = await conn.fetchval("SELECT 1 FROM deals WHERE id=$1", task.deal_id)
        if not deal_exists:
            raise HTTPException(status_code=404, detail="Deal not found.")

        row = await conn.fetchrow(
            """
            INSERT INTO execution_tasks (
                deal_id, title, owner, due_date, status, priority
            )
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING *
            """,
            task.deal_id,
            task.title,
            task.owner,
            task.due_date,
            task.status,
            task.priority,
        )
        return api_row(row)
    finally:
        await conn.close()


@app.put("/api/v1/tasks/{task_id}")
async def update_task(task_id: int, task: TaskUpdate):
    conn = await get_database()
    try:
        if task.deal_id is not None:
            deal_exists = await conn.fetchval(
                "SELECT 1 FROM deals WHERE id=$1", task.deal_id
            )
            if not deal_exists:
                raise HTTPException(status_code=404, detail="Deal not found.")

        row = await conn.fetchrow(
            """
            UPDATE execution_tasks
            SET deal_id = COALESCE($1, deal_id),
                title = COALESCE($2, title),
                owner = COALESCE($3, owner),
                due_date = COALESCE($4, due_date),
                status = COALESCE($5, status),
                priority = COALESCE($6, priority)
            WHERE id = $7
            RETURNING *
            """,
            task.deal_id,
            task.title,
            task.owner,
            task.due_date,
            task.status,
            task.priority,
            task_id,
        )
        if not row:
            raise HTTPException(status_code=404, detail="Task not found.")
        return api_row(row)
    finally:
        await conn.close()


@app.delete("/api/v1/tasks/{task_id}")
async def delete_task(task_id: int):
    conn = await get_database()
    try:
        result = await conn.execute("DELETE FROM execution_tasks WHERE id=$1", task_id)
        if result == "DELETE 0":
            raise HTTPException(status_code=404, detail="Task not found.")
        return {"message": "Task deleted successfully."}
    finally:
        await conn.close()


@app.delete("/api/v1/reset")
async def reset_database():
    init_sql = os.getenv("INIT_SQL", "db/init.sql")
    conn = await get_database()
    try:
        await conn.execute(
            """
            TRUNCATE TABLE
                execution_tasks,
                deal_bankers,
                deals,
                bankers,
                clients
            RESTART IDENTITY CASCADE
            """
        )
        with open(init_sql, "r", encoding="utf-8") as sql_file:
            await conn.execute(sql_file.read())
        return {"message": "Database reset successfully."}
    finally:
        await conn.close()
