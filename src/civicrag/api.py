from typing import Annotated
from fastapi import FastAPI, Depends, Query
from pydantic import BaseModel,Field
from psycopg import Connection

from .db import connect
from .config import settings
from .retrieve import search
app = FastAPI(title="Boston Civic RAG", version="0.1.0")

def get_conn():
    with connect() as conn:
        yield conn

Conn = Annotated[Connection, Depends(get_conn)]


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