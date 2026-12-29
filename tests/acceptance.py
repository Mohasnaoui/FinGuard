"""Use on a fresh, disposable database only. Amounts are integer centimes."""

import json
import os
import uuid
from concurrent import futures
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = os.getenv("API", "http://localhost:8080/api")


def call(path="/state", data=None, code=200):
    request = Request(
        BASE + path,
        data=json.dumps(data).encode() if data else None,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=10) as res:
            assert res.status == code, (path, res.status, code)
            return json.load(res)
    except HTTPError as e:
        assert e.code == code, (path, e.code, e.read())
        return {}


def payment(source=1, merchant=2, amount=2000000, **extra):
    return {
        "id": str(uuid.uuid4()),
        "source": source,
        "merchant": merchant,
        "amount": amount,
        "channel": "WEB",
        "authenticated": True,
        "newDevice": False,
    } | extra


def submit(p, code=200):
    return call("/operations", p, code)


def balances():
    return [a["balance"] for a in call()["accounts"]]


def review(row, fraud, code=200):
    return call(
        "/operations/" + row["id"] + "/review",
        {"fraud": fraud, "note": "Test analyste"},
        code,
    )


def test():
    assert call()["metrics"]["total"] == 0, "Use a fresh database"
    before = balances()
    good = payment()
    with futures.ThreadPoolExecutor(8) as pool:
        rows = list(pool.map(submit, [good] * 8))
        assert all(r["status"] == "APPROVED" for r in rows)
        assert balances()[0] == before[0] - good["amount"]
        submit(good | {"amount": 199}, 409)
        submit(payment(amount=-1), 400)
        submit(payment(source=999), 400)
        submit(payment(target=1, channel="TRANSFER", merchant=None), 400)
        print("PASS validation + 8 parallel retries")
        bad = submit(payment(merchant=3))
        assert bad["status"] == "REVIEW" and bad["authenticated"]
        assert review(bad, True)["status"] == "DECLINED"
        review(bad, False, 409)
        assert balances()[0] == before[0] - good["amount"]
        assert submit(payment(authenticated=False))["status"] == "DECLINED"
        print("PASS same amount + fraud decision + authentication")
        other = submit(payment(source=3, merchant=3))
        assert review(other, False)["status"] == "APPROVED"
        review(other, False, 409)
        assert balances()[2] == before[2] - other["amount"]
        print("PASS release once")

        def transfer(a, b, n):
            return payment(a, None, n, target=b, channel="TRANSFER")

        start = balances()
        ops = list(pool.map(submit, [transfer(2, 4, 5000000), transfer(2, 4, 5000000)]))
        assert sorted(r["status"] for r in ops) == ["APPROVED", "DECLINED"], ops
        assert balances()[1] == start[1] - 5000000 and sum(balances()) == sum(start)
        ops = list(pool.map(submit, [transfer(2, 4, 100), transfer(4, 2, 100)]))
        assert all(r["status"] == "APPROVED" for r in ops)
        assert sum(balances()) == sum(start)
        print("PASS competing transfers + opposite directions + conservation")
        assert (
            submit(payment(source=4, merchant=5, channel="ATM", amount=20000))["status"]
            == "APPROVED"
        )
        for _ in range(5):
            submit(payment(source=4, channel="POS", amount=2500))
        assert "rapprochées" in submit(payment(source=4, amount=2500))["reasons"]
        print("PASS multichannel velocity")


if __name__ == "__main__":
    test()
