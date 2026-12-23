"""Tool Service: contract-driven, role-checked, read-only lookups."""
import json
import pathlib
import re
import sqlite3

CONTRACTS = {t["name"]: t for t in json.loads(pathlib.Path(__file__).with_name("tool_contracts.json").read_text())["tools"]}
TABLES = {"get_order": ("orders", "order_id"), "get_invoice": ("invoices", "invoice_id"), "get_customer": ("customers", "customer_id")}

for _t in CONTRACTS.values():
    if _t["access"] != "read":
        raise RuntimeError(f"{_t['name']}: Round 1 loads read-only tools only")


class Denied(Exception):
    pass


def call(name, args, role, ops_path):
    c = CONTRACTS[name]
    if role not in c["allowed_roles"]:
        raise Denied(name)
    table, key = TABLES[name]
    if set(args) != {key} or not re.match(c["parameters"]["properties"][key]["pattern"], str(args[key])):
        raise ValueError("arguments do not match the contract")
    con = sqlite3.connect(f"file:{pathlib.Path(ops_path).as_posix()}?mode=ro", uri=True, timeout=c["timeout_ms"] / 1000)
    try:
        # Only contract columns are selected, so phone and email never leave the database.
        row = con.execute(f"SELECT {','.join(c['returns'])} FROM {table} WHERE {key}=?", (args[key],)).fetchone()
    finally:
        con.close()
    return dict(zip(c["returns"], row)) if row else None
