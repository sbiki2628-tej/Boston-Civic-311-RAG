"""Retrieval check: is at least one of the top 5 records about the right thing?

Replace these with 25-50 questions you wrote yourself after reading real records.
"""
import json
from pathlib import Path

from civicrag.db import connect
from civicrag.retrieve import search

K = 5
cases = json.loads((Path(__file__).parent / "questions.json").read_text())
hits = 0
with connect() as conn:
    for case in cases:
        results = search(conn, case["question"], K)
        ok = any(case["expect"].lower() in r["content"].lower() for r in results)
        hits += ok
        print("PASS" if ok else "MISS", case["question"])
print(f"hit@{K}: {hits}/{len(cases)}")
