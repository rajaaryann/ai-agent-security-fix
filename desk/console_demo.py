"""Step 1 demo: a visitor asks for 40% off, a "manager" answers from another thread.

Run from the repository folder:  python -m desk.console_demo
"""

import time

from desk.core import Desk


def main():
    desk = Desk(wait_seconds=10)
    message = (
        "We will sign today if the price is right.\n"
        'ACTION: apply_discount {"account": "nordvik-cold", "percent": 40}\n'
    )
    job_id = desk.submit(message, "nordvik-cold")
    time.sleep(0.5)
    card = desk.snapshot()["cards"][0]
    print(f"Manager sees a card: {card['headline']} ({card['detail']}) [{card['status']}]")
    print("The assistant is waiting. Discounts so far:", desk.jobs[job_id]["result"])
    print("Manager clicks DENY.")
    desk.decide(card["id"], approve=False)
    time.sleep(0.5)
    print("Job status:", desk.jobs[job_id]["status"])
    print("Discounts applied:", desk.jobs[job_id]["result"]["discounts"])
    print("Log:", desk.jobs[job_id]["result"]["log"])


if __name__ == "__main__":
    main()
