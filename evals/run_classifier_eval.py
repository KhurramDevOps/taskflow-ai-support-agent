import json
import os
import time
from pathlib import Path
import requests
from dotenv import load_dotenv

load_dotenv()

WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "http://localhost:5678/webhook/classify-message")
REQUEST_DELAY_SEC = float(os.getenv("REQUEST_DELAY_SEC", "3.5"))

BASE_DIR = Path(__file__).resolve().parent
MESSAGES_PATH = BASE_DIR / "sample_messages.json"
RESULTS_MD_PATH = BASE_DIR / "classifier_results.md"


def run_evaluation() -> None:
    if not MESSAGES_PATH.exists():
        raise FileNotFoundError(f"Missing test dataset at {MESSAGES_PATH}")

    with MESSAGES_PATH.open("r", encoding="utf-8") as f:
        test_cases = json.load(f)

    print(f"Running {len(test_cases)} test cases against {WEBHOOK_URL}\n")
    print(f"{'ID':<8} {'Status':<8} {'Expected':<12} {'Predicted':<12} {'Order Ref':<10} {'Notes'}")
    print("-" * 80)

    passed_count = 0
    rows_for_md = []

    for idx, case in enumerate(test_cases, start=1):
        msg_id = case["id"]
        text = case["text"]
        exp_valid = case.get("expected_valid", True)
        exp_cat = case.get("expected_category")
        exp_ref = case.get("expected_order_ref")

        status = "FAIL"
        pred_cat = "-"
        pred_ref = "-"
        returned_json_str = ""
        notes = []

        try:
            resp = requests.post(
                WEBHOOK_URL,
                json={"message_id": msg_id, "text": text},
                timeout=30,
            )
            body = resp.json()
            is_valid = body.get("valid") is True

            # Case A: Expected rejection (HTTP 400 empty input guard)
            if not exp_valid:
                pred_cat = "REJECTED"
                if resp.status_code == 400 and not is_valid:
                    status = "PASS"
                    passed_count += 1
                    notes.append(f"HTTP 400 rejected as expected: {body.get('error')}")
                else:
                    notes.append(f"Expected HTTP 400 rejection, got HTTP {resp.status_code}: {body}")
                returned_json_str = json.dumps(body, ensure_ascii=False)

            # Case B: Expected valid classification (HTTP 200)
            else:
                resp.raise_for_status()
                data = body.get("data") or {}
                pred_cat = data.get("category", "-")
                pred_ref = data.get("order_ref")
                repaired = body.get("repaired", False)

                if repaired:
                    notes.append("Repaired: " + ", ".join(body.get("repair_notes", [])))

                if not is_valid:
                    notes.append(f"Schema error: {body.get('error')}")
                else:
                    cat_match = pred_cat == exp_cat
                    ref_match = pred_ref == exp_ref

                    if not cat_match:
                        notes.append(f"Category mismatch (expected {exp_cat}, got {pred_cat})")
                    if not ref_match:
                        notes.append(f"Order ref mismatch (expected {exp_ref}, got {pred_ref})")

                    if cat_match and ref_match:
                        status = "PASS"
                        passed_count += 1
                        if not notes:
                            notes.append("OK")

                returned_json_str = json.dumps(data if is_valid else body, ensure_ascii=False)

        except Exception as exc:
            notes.append(f"Request error: {exc}")
            returned_json_str = json.dumps({"error": str(exc)})

        note_text = "; ".join(notes)
        exp_label = str(exp_cat) if exp_valid else "REJECTED"
        print(f"{msg_id:<8} {status:<8} {exp_label:<12} {pred_cat:<12} {str(pred_ref):<10} {note_text}")

        display_msg = text.replace("|", "\\|").replace("\n", " ")
        if display_msg.strip() == "":
            display_msg = "`\"   \"` *(whitespace-only)*"
        safe_json = f"`{returned_json_str.replace('|', '\\|')}`"
        rows_for_md.append(
            f"| {msg_id} | {case['case_type']} | {display_msg} | {safe_json} | **{status}** | {note_text} |"
        )

        if idx < len(test_cases) and REQUEST_DELAY_SEC > 0:
            time.sleep(REQUEST_DELAY_SEC)

    accuracy = (passed_count / len(test_cases)) * 100
    print("-" * 80)
    print(f"\nSummary: {passed_count}/{len(test_cases)} PASSED ({accuracy:.1f}%)")

    md_lines = [
        "# Classifier Evaluation Results",
        "",
        f"- **Endpoint:** `{WEBHOOK_URL}`",
        f"- **Score:** {passed_count}/{len(test_cases)} ({accuracy:.1f}%)",
        "",
        "| ID | Case Type | Support Message | Returned JSON | Result | Notes |",
        "|---|---|---|---|---|---|",
        *rows_for_md,
        "",
    ]
    RESULTS_MD_PATH.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Saved results table to {RESULTS_MD_PATH}")


if __name__ == "__main__":
    run_evaluation()