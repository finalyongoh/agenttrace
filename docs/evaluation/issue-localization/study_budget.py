"""Reconcile the shared research cap using confirmed cache reads only."""

import json
from math import isclose


def booked_amount(state, amount, raw):
    if state != "complete":
        return amount
    receipt = json.loads(raw)
    if receipt["model"] != "gpt-6.2-sol":
        return amount
    inputs, cached, outputs = (receipt[k] for k in ("input", "cached", "output"))
    if not all(type(n) is int and n >= 0 for n in (inputs, cached, outputs)) or cached > inputs:
        raise ValueError("invalid usage receipt")
    undiscounted = (inputs * 2.50 + outputs * 10) / 1_000_000
    if not isclose(undiscounted, amount, rel_tol=0, abs_tol=1e-10):
        raise ValueError("receipt does not match journal")
    return ((inputs - cached) * 2.50 + cached * 0.10 + outputs * 10) / 1_000_000


def booked_total(connection):
    rows = connection.execute("select state,amount,receipt from calls")
    return sum(booked_amount(*row) for row in rows)
