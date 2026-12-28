from typing import Annotated
from fastapi import FastAPI, Depends, Query, HTTPException
from pydantic import BaseModel,Field
from psycopg import Connection
from datetime import date

from .answer import answer
from .db import connect
from .config import settings
from .retrieve import search
from .stats import get_stats

app = FastAPI(title="Boston Civic RAG", version="0.1.0")

def get_conn():
    with connect() as conn:
        yield conn

Conn = Annotated[Connection, Depends(get_conn)]

class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    neighborhood: str | None = None

#Get method to return the amount of rows for the table, will most likely return whatever value you specified when running the data ingester
@app.get("/v1/health")
def health(conn: Conn):
    return {"status": "ok", **conn.execute("SELECT count(*) AS chunks FROM chunks").fetchone()}

#Get method to return the amount of rows by neighborhood
@app.get("/v1/health/neighborhood")
def health_neighborhood(conn: Conn):
    rows = conn.execute("SELECT neighborhood,count(*) AS chunks FROM chunks GROUP BY neighborhood ORDER BY chunks DESC").fetchall()
    return {"status": "ok", "rows":rows}

#Get method runs vector search using text, wrapper method from retrieve.py
@app.get("/v1/search")
def search_records(conn: Conn, q: Annotated[str, Query(min_length=3, max_length=500)], neighborhood:str | None = None, k: Annotated[int, Query(ge=1, le=20)] = 8,):
    return {"results": search(conn, q, k, neighborhood)}

#Get method to get the count of data entries from service requests using specfic neighborhoods, defaults to city wide search if given none for neighborhood
@app.get("/v1/stats")
def stats(conn: Conn, since: Annotated[date, Query(description="ISO date format, YYYY-MM-DD")], neighborhood: str | None = None):
    neighborhood_lower = None
    if neighborhood:
        neighborhood_lower = " ".join(neighborhood.split()).lower() or None
    return{"since":since, "neighborhood": neighborhood, "by_type":get_stats(conn,since,neighborhood_lower)}

#TODO:remove method after testing is done to ensure that chunks and service request entries total to the same count
@app.get("/v1/stats/health")
def health_service_requests(conn: Conn):
    return {"status": "ok", **conn.execute("SELECT count(*) AS requets FROM service_requests").fetchone()}

#Wrapper method for running our LLM analysis post vector search, and returning it to the User
@app.post("/v1/ask")
def ask(body: Ask, conn: Conn):
    if not settings.anthropic_api_key:
        raise HTTPException(503, "Set ANTHROPIC_API_KEY to use /v1/ask. /v1/search works without it")
    return answer(body.question, search(conn, body.question, 8, body.neighborhood))