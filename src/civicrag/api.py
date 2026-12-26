from typing import Annotated
from fastapi import FastAPI, Depends
from pydantic import BaseModel,Field
from psycopg import Connection

from .db import connect
from .config import settings

app = FastAPI(title="Boston Civic RAG", version="0.1.0")

def get_conn():
    with connect() as conn:
        yield conn

Conn = Annotated[Connection, Depends(get_conn)]

#Get method to return the amount of rows for the table, will most likely return whatever value you specified when running the data ingester
@app.get("/v1/health")
def health(conn: Conn):
    return {"status": "ok", **conn.execute("SELECT count(*) AS chunks FROM chunks").fetchone()}