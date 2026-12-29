"""Run this only after the ML service has been stopped in the test stack."""

from acceptance import balances, payment, submit

start = balances()
op = submit(payment(amount=3500))
assert op["status"] == "REVIEW" and op["score"] is None and op["model"] == "offline"
assert start == balances()
print("PASS no debit during ML outage")
