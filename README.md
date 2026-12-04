# TaskFlow AI Support Agent

An automated customer support triage and resolution system built for **TaskFlow Software** using **n8n**, **Groq**, and **Python**. The system classifies incoming support messages into validated JSON, checks synthetic order records, answers grounded FAQs, creates escalation tickets when needed, and logs every execution.

## Table of Contents

* [Repository Structure](#repository-structure)
* [Architecture Overview](#architecture-overview)
* [JSON Schema & Routing Rules](#json-schema--routing-rules)
* [How to Run the Evaluation Suite](#how-to-run-the-evaluation-suite)
* [Validation & Failure Handling](#validation--failure-handling)
* [Evaluation Summary & Key Edge Cases](#evaluation-summary--key-edge-cases)
* [Synthetic Data Disclaimer](#synthetic-data-disclaimer)

## Repository Structure

```text
taskflow-ai-support-agent/
├── prompts/
│   ├── system_prompt.md            # Support message classification prompt & tie-breaker rules
│   └── classifier_schema.json      # Formal JSON output schema definition
├── workflows/
│   └── 01_message_classifier.json  # Exported n8n classifier, guard & JSON validator workflow
├── evals/
│   ├── sample_messages.json        # 20 synthetic support messages + 1 HTTP 400 guard test
│   ├── run_classifier_eval.py      # Automated evaluation runner script
│   └── classifier_results.md       # Complete 21-case pass/fail report
├── .env.example                    # Environment variable template (no API keys committed)
├── .gitignore
├── requirements.txt
└── README.md
```

## Architecture Overview

The classifier pipeline (`workflows/01_message_classifier.json`) processes every incoming support message through five stages:

1. **Webhook Trigger (`POST /classify-message`):** Accepts incoming JSON payloads containing `message_id` and `text`.
2. **Input Sanitization Guard (`If` Node):** Blocks empty or whitespace-only messages immediately with HTTP `400 Bad Request` before invoking the LLM.
3. **LLM Classifier (`AI Agent` + `Groq Chat Model`):** Applies `prompts/system_prompt.md` at temperature `0.1` to extract category, urgency, order reference, and a one-line summary.
4. **JSON Repair & Schema Validator (`Code` Node):** Strips markdown fences, isolates JSON object braces, removes trailing commas, flattens multi-line summaries, and enforces strict key, type, and enum validation before passing data downstream.
5. **Webhook Response:** Returns HTTP `200` with `{ valid, repaired, repair_notes, error, data }` for valid payloads, or HTTP `400` when input is rejected.

## JSON Schema & Routing Rules

Every valid classification output conforms strictly to `prompts/classifier_schema.json`:

| Field | Type | Allowed Values / Format | Description |
| :--- | :--- | :--- | :--- |
| `category` | `string` | `"order"`, `"billing"`, `"bug"`, `"other"` | Primary support queue for routing |
| `urgency` | `string` | `"low"`, `"medium"`, `"high"` | Triage priority derived from customer impact |
| `order_ref` | `string \| null` | `"TF-XXXX"` or `null` | Extracted TaskFlow order ID if tied to a purchase; otherwise `null` |
| `summary` | `string` | Non-empty single-line string | Concise one-sentence summary with line breaks stripped |

### Tie-Breaker & Reference Rules

* **Multi-Intent Priority:** When a single message contains two distinct problems, the **more urgent problem wins** (`high > medium > low`). If both problems share equal urgency, the **first issue mentioned** wins.
* **False-Positive Order ID Guard:** `TF-XXXX` codes are extracted only when referring to an actual order or purchase. Non-order mentions (e.g., *"my colleague TF-1004 said to email you"*) resolve to `"order_ref": null`.

## How to Run the Evaluation Suite

Follow these steps to set up the project locally and reproduce the 21-case evaluation run:

### Step 1: Clone the Repository

```bash
git clone https://github.com/KhurramDevOps/taskflow-ai-support-agent.git
cd taskflow-ai-support-agent
```

### Step 2: Start n8n & Import the Workflow

1. Start your local n8n instance on port `5678`:

   ```bash
   npx n8n
   ```

   *(Or run via Docker: `docker run -d --name n8n -p 5678:5678 -v ~/.n8n:/home/node/.n8n n8nio/n8n`.)*
2. Open `http://localhost:5678` in your browser and create a new workflow.
3. Click **⋮ (top right) → Import from File** and select `workflows/01_message_classifier.json`.
4. Open the **Groq Chat Model** node, attach your Groq API credential (`GROQ_API_KEY`), and save the workflow.
5. Toggle the workflow switch at the top right to **Active** so `POST http://localhost:5678/webhook/classify-message` is live.

### Step 3: Set Up the Python Environment

Open a second terminal window inside `taskflow-ai-support-agent/` and install the dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Copy `.env.example` to `.env` (never commit `.env` to GitHub):

```bash
cp .env.example .env
```

Verify the default values in `.env`:

```env
N8N_WEBHOOK_URL=http://localhost:5678/webhook/classify-message
REQUEST_DELAY_SEC=3.5
```

### Step 5: Run the Evaluation Script

Execute the batch runner to test all 20 synthetic support messages plus the HTTP `400` input sanitization guard:

```bash
python evals/run_classifier_eval.py
```

The script prints live `PASS`/`FAIL` results in the terminal and writes the complete report table to [`evals/classifier_results.md`](evals/classifier_results.md).

## Validation & Failure Handling

The JavaScript validation node (`Code` node) repairs recoverable formatting defects and rejects invalid inputs or schema violations before any downstream node executes:

### 1. Recoverable Malformed JSON (Repaired)

* **Raw LLM Output:**

  ```text
  ```json
  {"category": "order", "urgency": "high", "order_ref": "TF-1004", "summary": "Upgrade pending.",}
  ```
  ```

* **Validator Action:** Strips markdown code fences and removes the trailing comma before `}`, returning `"valid": true, "repaired": true, "repair_notes": ["Stripped markdown code fences", "Removed trailing comma"]`.

### 2. Unrecoverable Schema Error or Empty Input (Rejected)

* **Failing Input / Output:** Sending whitespace-only `"text": "   "` to `/webhook/classify-message` (or an LLM response missing a required field such as `"urgency"`).
* **Validator Action:** Blocked from downstream execution with HTTP `400`:

  ```json
  {
    "valid": false,
    "repaired": false,
    "repair_notes": [],
    "error": "Rejected: support message text is empty",
    "data": null
  }
  ```

## Evaluation Summary & Key Edge Cases

* **Classifier Prompt Evaluation (`MSG-01` – `MSG-20`):** **20 / 20 PASSED (100.0%)**
* **Input Sanitization Guard Test (`MSG-21`):** **1 / 1 PASSED (100.0%)** *(tracked separately from prompt accuracy)*

Full results for all 21 cases are available in [`evals/classifier_results.md`](evals/classifier_results.md). Below are representative edge cases demonstrating multi-intent routing, false-positive ID filtering, minimal text handling, and input rejection:

| ID | Edge Case | Input Message | Returned Output | Result |
| :--- | :--- | :--- | :--- | :--- |
| **MSG-04** | Multi-intent (`order` + `billing`, equal urgency) | *"Two things: first, order TF-1027 for 10 extra guest seats is still stuck in 'pending' after 48 hours, and second, we were billed twice on our corporate card for it."* | `{"category": "order", "urgency": "high", "order_ref": "TF-1027", ...}` | **PASS** |
| **MSG-09** | Multi-intent (`billing` + `bug`, equal urgency) | *"Our auto-renewal payment failed even though our Visa card is valid, and every time I click 'Update Payment Method' in Settings the billing page throws a blank white screen."* | `{"category": "billing", "urgency": "high", "order_ref": null, ...}` | **PASS** |
| **MSG-17** | Single-word greeting | *"hi"* | `{"category": "other", "urgency": "low", "order_ref": null, ...}` | **PASS** |
| **MSG-19** | Non-order ID trap | *"Hi, my colleague TF-1004 said to email you about getting an educational discount for our university research lab."* | `{"category": "other", "urgency": "low", "order_ref": null, ...}` | **PASS** |
| **MSG-21** | Empty input guard (HTTP `400`) | `"   "` *(whitespace-only)* | `{"valid": false, "error": "Rejected: support message text is empty", "data": null}` | **PASS** |

## Synthetic Data Disclaimer

All support messages, order IDs (`TF-XXXX`), and evaluation datasets in this repository are **100% synthetic data** generated for internship development and testing. No real customer information or live production systems are connected.