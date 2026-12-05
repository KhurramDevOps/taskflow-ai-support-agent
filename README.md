# TaskFlow AI Support Agent

An automated customer support triage and resolution system built for **TaskFlow Software** using **n8n**, **Groq**, and **Python**. The system classifies incoming support messages into validated JSON, checks synthetic order records, answers grounded FAQs, creates escalation tickets when needed, and logs every execution.

## Table of Contents

- [Repository Structure](#repository-structure)
- [Architecture Overview](#architecture-overview)
- [JSON Schema & Routing Rules](#json-schema--routing-rules)
- [How to Run the Evaluation Suite](#how-to-run-the-evaluation-suite)
- [Validation & Failure Handling](#validation--failure-handling)
- [Evaluation Summary & Key Edge Cases](#evaluation-summary--key-edge-cases)
- [Task 2: Synthetic Knowledge Base & Order Records](#task-2-synthetic-knowledge-base--order-records)
- [Synthetic Data Disclaimer](#synthetic-data-disclaimer)

## Repository Structure

    taskflow-ai-support-agent/
    ├── assets/
    │   ├── task2_workflow_canvas.png   # n8n execution proof reading both CSV sources
    │   ├── task2_orders_output.png     # Parsed 25 synthetic order rows in n8n
    │   └── task2_help_output.png       # Parsed 15 FAQ knowledge-base rows in n8n
    ├── data/
    │   ├── help_content.csv            # 15 structured TaskFlow FAQs (orders, plans, bugs)
    │   ├── generate_orders.py          # Deterministic Python script to generate sample orders
    │   └── orders.csv                  # 25 generated fake orders (ORD-1001 through ORD-1025)
    ├── prompts/
    │   ├── system_prompt.md            # Support message classification prompt & tie-breaker rules
    │   └── classifier_schema.json      # Formal JSON output schema definition
    ├── workflows/
    │   ├── 01_message_classifier.json  # Task 1: n8n classifier, guard & JSON validator workflow
    │   └── 02_data_source_reader.json  # Task 2: n8n CSV reader & parser verification workflow
    ├── evals/
    │   ├── sample_messages.json        # 20 synthetic support messages + 1 HTTP 400 guard test
    │   ├── run_classifier_eval.py      # Automated evaluation runner script
    │   └── classifier_results.md       # Complete 21-case pass/fail report
    ├── .env.example                    # Environment variable template (no API keys committed)
    ├── .gitignore
    ├── requirements.txt
    └── README.md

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

- **Multi-Intent Priority:** When a single message contains two distinct problems, the **more urgent problem wins** (`high > medium > low`). If both problems share equal urgency, the **first issue mentioned** wins.
- **False-Positive Order ID Guard:** `TF-XXXX` codes are extracted only when referring to an actual order or purchase. Non-order mentions (e.g., *"my colleague TF-1004 said to email you"*) resolve to `"order_ref": null`.

## How to Run the Evaluation Suite

Follow these steps to set up the project locally and reproduce the 21-case evaluation run:

### Step 1: Clone the Repository

    git clone https://github.com/KhurramDevOps/taskflow-ai-support-agent.git
    cd taskflow-ai-support-agent

### Step 2: Start n8n & Import the Workflow

1. Start your local n8n instance on port `5678`:

       npx n8n

   *(Or run via Docker: `docker run -d --name n8n -p 5678:5678 -v ~/.n8n:/home/node/.n8n n8nio/n8n`.)*
2. Open `http://localhost:5678` in your browser and create a new workflow.
3. Click **⋮ (top right) → Import from File** and select `workflows/01_message_classifier.json`.
4. Open the **Groq Chat Model** node, attach your Groq API credential (`GROQ_API_KEY`), and save the workflow.
5. Toggle the workflow switch at the top right to **Active** so `POST http://localhost:5678/webhook/classify-message` is live.

### Step 3: Set Up the Python Environment

Open a second terminal window inside `taskflow-ai-support-agent/` and install the dependencies:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

### Step 4: Configure Environment Variables

Copy `.env.example` to `.env` (never commit `.env` to GitHub):

    cp .env.example .env

Verify the default values in `.env`:

    N8N_WEBHOOK_URL=http://localhost:5678/webhook/classify-message
    REQUEST_DELAY_SEC=3.5

### Step 5: Run the Evaluation Script

Execute the batch runner to test all 20 synthetic support messages plus the HTTP `400` input sanitization guard:

    python evals/run_classifier_eval.py

The script prints live `PASS`/`FAIL` results in the terminal and writes the complete report table to [`evals/classifier_results.md`](evals/classifier_results.md).

## Validation & Failure Handling

The JavaScript validation node (`Code` node) repairs recoverable formatting defects and rejects invalid inputs or schema violations before any downstream node executes:

### 1. Recoverable Malformed JSON (Repaired)

- **Raw LLM Output:**

      {"category": "order", "urgency": "high", "order_ref": "TF-1004", "summary": "Upgrade pending.",}

- **Validator Action:** Strips markdown code fences and removes the trailing comma before `}`, returning `"valid": true, "repaired": true, "repair_notes": ["Stripped markdown code fences", "Removed trailing comma"]`.

### 2. Unrecoverable Schema Error or Empty Input (Rejected)

- **Failing Input / Output:** Sending whitespace-only `"text": "   "` to `/webhook/classify-message` (or an LLM response missing a required field such as `"urgency"`).
- **Validator Action:** Blocked from downstream execution with HTTP `400`:

      {
        "valid": false,
        "repaired": false,
        "repair_notes": [],
        "error": "Rejected: support message text is empty",
        "data": null
      }

## Evaluation Summary & Key Edge Cases

- **Classifier Prompt Evaluation (`MSG-01` – `MSG-20`):** **20 / 20 PASSED (100.0%)**
- **Input Sanitization Guard Test (`MSG-21`):** **1 / 1 PASSED (100.0%)** *(tracked separately from prompt accuracy)*

Full results for all 21 cases are available in [`evals/classifier_results.md`](evals/classifier_results.md). Below are representative edge cases demonstrating multi-intent routing, false-positive ID filtering, minimal text handling, and input rejection:

| ID | Edge Case | Input Message | Returned Output | Result |
| :--- | :--- | :--- | :--- | :--- |
| **MSG-04** | Multi-intent (`order` + `billing`, equal urgency) | *"Two things: first, order TF-1027 for 10 extra guest seats is still stuck in 'pending' after 48 hours, and second, we were billed twice on our corporate card for it."* | `{"category": "order", "urgency": "high", "order_ref": "TF-1027", ...}` | **PASS** |
| **MSG-09** | Multi-intent (`billing` + `bug`, equal urgency) | *"Our auto-renewal payment failed even though our Visa card is valid, and every time I click 'Update Payment Method' in Settings the billing page throws a blank white screen."* | `{"category": "billing", "urgency": "high", "order_ref": null, ...}` | **PASS** |
| **MSG-17** | Single-word greeting | *"hi"* | `{"category": "other", "urgency": "low", "order_ref": null, ...}` | **PASS** |
| **MSG-19** | Non-order ID trap | *"Hi, my colleague TF-1004 said to email you about getting an educational discount for our university research lab."* | `{"category": "other", "urgency": "low", "order_ref": null, ...}` | **PASS** |
| **MSG-21** | Empty input guard (HTTP `400`) | `"   "` *(whitespace-only)* | `{"valid": false, "error": "Rejected: support message text is empty", "data": null}` | **PASS** |

## Task 2: Synthetic Knowledge Base & Order Records

To ground the support agent in TaskFlow's own data without touching real customer records, Task 2 introduces two local CSV datasets and a deterministic Python generator script.

### 1. Data Sources & Schemas

| File | Records | Schema / Columns | Purpose |
| :--- | :--- | :--- | :--- |
| [`data/help_content.csv`](data/help_content.csv) | **15 FAQs** | `faq_id`, `category`, `question`, `answer`, `last_updated` | Structured knowledge base covering `orders` (5), `plans` (5), and `bugs` (5) |
| [`data/orders.csv`](data/orders.csv) | **25 Orders** | `order_id`, `customer_name`, `customer_email`, `plan`, `status`, `amount_usd`, `last_update`, `notes` | Synthetic order table (`ORD-1001`–`ORD-1025`) covering `active`, `pending_payment`, `processing`, `failed`, `cancelled`, and `refunded` statuses |

### 2. Reproducing the Sample Orders

[`data/generate_orders.py`](data/generate_orders.py) uses Python 3 standard libraries (`csv`, `random`, `datetime`, `pathlib`) with a fixed seed (`SEED = 42`) so anyone cloning this repository can deterministically regenerate `data/orders.csv`:

    python3 data/generate_orders.py

### 3. Verifying n8n Data Ingestion

The workflow [`workflows/02_data_source_reader.json`](workflows/02_data_source_reader.json) reads both local CSV files in parallel branches using **Read/Write Files from Disk** and **Extract from File (CSV)** nodes.

1. Start n8n with file-read permission granted to the local `data/` directory:

       N8N_RESTRICT_FILE_ACCESS_TO="$(pwd)/data" npx n8n start

2. Import `workflows/02_data_source_reader.json` into n8n and click **Execute workflow**.
3. Confirm that the orders branch outputs **25 items** (`ORD-1001`–`ORD-1025`) and the help content branch outputs **15 items** (`FAQ-01`–`FAQ-15`).

![Task 2 n8n Workflow Execution](assets/task2_workflow_canvas.png)

| Parsed Orders Output (25 Rows) | Parsed Help Content Output (15 Rows) |
| :---: | :---: |
| ![Orders CSV Output](assets/task2_orders_output.png) | ![Help Content CSV Output](assets/task2_help_output.png) |

## Synthetic Data Disclaimer

All support messages, FAQ knowledge-base entries (`data/help_content.csv`), customer names, `@example.com` email addresses, order IDs (`TF-XXXX` and `ORD-1001` – `ORD-1025`), order records (`data/orders.csv`), and evaluation datasets in this repository are **100% synthetic/fake data** generated strictly for internship development and testing. No real customer information or live production systems are connected.