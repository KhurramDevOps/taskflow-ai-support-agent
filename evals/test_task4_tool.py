import requests

BASE_URL = "http://127.0.0.1:8000"


def run_tests():
    passed = 0
    total = 5

    # 1. Health check
    r1 = requests.get(f"{BASE_URL}/health", timeout=5)
    d1 = r1.json()
    ok1 = r1.status_code == 200 and d1.get("status") == "ok" and d1.get("dataset_exists") is True
    print(f"[{'PASS' if ok1 else 'FAIL'}] Health Check -> {d1}")
    passed += int(ok1)

    # 2. Valid order ID returns status + next_step
    r2 = requests.post(f"{BASE_URL}/order-status", json={"order_id": "ORD-1002"}, timeout=5)
    d2 = r2.json()
    ok2 = (
        r2.status_code == 200
        and d2.get("found") is True
        and bool(d2.get("status"))
        and bool(d2.get("next_step"))
    )
    print(f"[{'PASS' if ok2 else 'FAIL'}] Valid Order (ORD-1002) -> {d2}")
    passed += int(ok2)

    # 3. Unknown order ID returns found=False + clear error
    r3 = requests.post(f"{BASE_URL}/order-status", json={"order_id": "ORD-9999"}, timeout=5)
    d3 = r3.json()
    ok3 = r3.status_code == 200 and d3.get("found") is False and "not found" in (d3.get("error") or "").lower()
    print(f"[{'PASS' if ok3 else 'FAIL'}] Unknown Order (ORD-9999) -> {d3}")
    passed += int(ok3)

    # 4. Malformed order ID returns found=False + format error
    r4 = requests.post(f"{BASE_URL}/order-status", json={"order_id": "1002"}, timeout=5)
    d4 = r4.json()
    ok4 = r4.status_code == 200 and d4.get("found") is False and "format" in (d4.get("error") or "").lower()
    print(f"[{'PASS' if ok4 else 'FAIL'}] Malformed Order ID (1002) -> {d4}")
    passed += int(ok4)

    # 5. Help content search returns articles
    r5 = requests.get(f"{BASE_URL}/help-content", params={"query": "refund"}, timeout=5)
    d5 = r5.json()
    ok5 = r5.status_code == 200 and isinstance(d5.get("articles"), list) and len(d5["articles"]) > 0
    print(f"[{'PASS' if ok5 else 'FAIL'}] Help Content Search ('refund') -> {len(d5.get('articles', []))} article(s)")
    passed += int(ok5)

    print(f"\nSummary: {passed}/{total} passed")


if __name__ == "__main__":
    run_tests()