"""Replayable scenarios. UUIDs make the default onboarding safe to restart."""

import json
import os
import random
import time
import uuid
from urllib.request import Request, urlopen

API = os.getenv("API", "http://localhost:8080/api")


def send(payload=None):
    req = Request(
        API + ("/operations" if payload else "/state"),
        data=json.dumps(payload).encode() if payload else None,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=8) as r:
        return json.load(r)


def demo():
    for i in range(90):
        try:
            send()
            break
        except OSError:
            time.sleep(2)
    else:
        raise RuntimeError("Backend inaccessible")
    scenarios = [
        (1, 1, 25, "POS", True, False),
        (2, 4, 950, "WEB", True, False),
        (3, 2, 2250, "WEB", True, False),
        (4, 5, 400, "ATM", False, False),
        (3, 1, 83, "POS", True, False),
        (2, 3, 7800, "WEB", True, True),
        (4, 4, 560, "WEB", True, False),
        (1, 2, 20000, "WEB", True, False),
        (2, 5, 600, "ATM", True, False),
        (3, 3, 12400, "WEB", True, False),
        (1, 3, 20000, "WEB", True, False),
    ]
    for n, (source, merchant, mad, channel, auth, device) in enumerate(scenarios):
        key = str(uuid.uuid5(uuid.NAMESPACE_URL, f"finguard-demo-v1/{n}"))
        print(
            send(
                {
                    "id": key,
                    "source": source,
                    "merchant": merchant,
                    "amount": mad * 100,
                    "channel": channel,
                    "authenticated": auth,
                    "newDevice": device,
                }
            )["status"],
            flush=True,
        )
    seconds = int(os.getenv("INTERVAL", "0"))
    while seconds > 0:
        time.sleep(seconds)
        send(
            {
                "id": str(uuid.uuid4()),
                "source": random.randint(1, 4),
                "merchant": random.choice([1, 2, 3, 4]),
                "amount": random.randint(100, 50000),
                "channel": "WEB",
                "authenticated": True,
                "newDevice": False,
            }
        )


if __name__ == "__main__":
    demo()
