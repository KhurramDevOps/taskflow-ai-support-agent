# TaskFlow AI Support Agent

> **Note:** All data in this repository—including support messages, FAQ entries, customer profiles, and order records (`ORD-1001`–`ORD-1025`)—is **100% synthetic/fake data** generated strictly for internship development and testing. No real customer records or live production systems are connected.

An automated customer support triage and resolution system built for **TaskFlow Software** using **n8n**, **FastAPI**, **Groq**, **Google Gemini**, **Google Sheets**, and **Python**. The system classifies incoming support messages into validated JSON, checks synthetic order records via a local FastAPI HTTP service, answers grounded FAQs, maintains multi-turn session memory, logs every execution to Google Sheets, captures unhandled failures via a dedicated n8n Error Workflow, and creates escalation tickets when needed.

## Table of Contents

- [Task 5: Run Logging, Error Workflow & Test Checklist](#task-5-run-logging-error-workflow--test-checklist)
- [Task 4: FastAPI Order Lookup Tool, Escalation Tickets & Error Handling](#task-4-fastapi-order-lookup-tool-escalation-tickets--error-handling)
- [Architecture Overview](#architecture-overview)
- [Task 3: Support AI Agent (Order Lookup, Memory & Grounded Answers)](#task-3-support-ai-agent-order-lookup-memory--grounded-answers)
- [Repository Structure](#repository-structure)
- [JSON Schema & Routing Rules](#json-schema--routing-rules)
- [How to Run the Evaluation Suite](#how-to-run-the-evaluation-suite)
- [Validation & Failure Handling](#validation--failure-handling)
- [Evaluation Summary & Key Edge Cases](#evaluation-summary--key-edge-cases)
- [Task 2: Synthetic Knowledge Base & Order Records](#task-2-synthetic-knowledge-base--order-records)
- [Synthetic Data Disclaimer](#synthetic-data-disclaimer)

## Task 5: Run Logging, Error Workflow & Test Checklist

To ensure complete observability across both successful and failing executions, Task 5 adds structured per-run logging in Google Sheets (`run_log` tab) alongside a dedicated n8n **Error Workflow** (`workflows/05_error_logger.json`).

### 1. Logging & Error Architecture

- **Main Logged Support Agent (`workflows/05_taskflow_logged_agent.json`):** Both the escalated (`Should Escalate? → true → Append row in sheet`) and non-escalated (`Should Escalate? → false`) branches converge into **`Log Run to Sheet`** (`Google Sheets → Append Row`) immediately before `Respond to Webhook`. Every run records `timestamp`, `workflow_name`, `message`, `category`, `agent_answer`, `tool_used` (`lookup_order_status`, `search_help_content`, or `none`), `ticket_created` (`TRUE`/`FALSE`), and `error` (`none`).
- **Dedicated Error Logger Workflow (`workflows/05_error_logger.json`):** Linked via **Workflow Settings → Error Workflow** on the main agent, with **On Error** set to **Stop Workflow** on the LLM agent nodes. When an unrecoverable failure occurs (such as an invalid API key or upstream LLM error), n8n's `Error Trigger` fires `TaskFlow - Error Logger`, normalizes the execution ID, failed node name, and error message in a JavaScript `Code` node, and appends a `category = ERROR` row to the same `run_log` sheet.

### 2. Google Sheets Run Log Schema (`run_log`)

| Column | Header | Source / Expression | Description |
| :--- | :--- | :--- | :--- |
| **A** | `timestamp` | `{{ $now.toISO() }}` | ISO-8601 timestamp of the run or failure |
| **B** | `workflow_name` | `{{ $workflow.name }}` | Source workflow name (`TaskFlow - Support Agent (Task 5)`) |
| **C** | `message` | `{{ $('Parse Escalation Output').item.json.user_message }}` | Incoming customer text (or `[Execution ID: <id>]` on crash) |
| **D** | `category` | `{{ $('Parse Escalation Output').item.json.category }}` | Classified category (`order`, `billing`, `bug`, `general`, or `ERROR`) |
| **E** | `agent_answer` | `{{ $('Parse Escalation Output').item.json.reply }}` | Final reply returned to the user (empty on unhandled crash) |
| **F** | `tool_used` | `{{ $('Parse Escalation Output').item.json.tool_used }}` | Agent tools invoked (`lookup_order_status`, `search_help_content`, `none`, or failed node) |
| **G** | `ticket_created` | `{{ $('Append row in sheet').isExecuted ? 'true' : 'false' }}` | `TRUE` if an escalation ticket was appended; otherwise `FALSE` |
| **H** | `error` | `none` (or `[<failedNode>] <errorMessage>`) | `none` on normal runs; failed node and error message on crash |

### 3. 10-Case Test Checklist (`10 / 10 Passed`)

Anyone cloning this repository can run the checklist below against `POST http://localhost:5678/webhook/classify-message` and verify each row in `run_log`:

| ID | Scenario Type | Input Payload (`POST /webhook/classify-message`) | Expected Result | Verified Output & Log Entry | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-01** | Valid (Order Lookup) | `{"text": "What is the status of order ORD-1001?", "session_id": "tc-01"}` | Calls `lookup_order_status`, returns grounded `ORD-1001` status, logs row with `error = none`. | Returned `'active'` status; logged `category = order`, `tool_used = lookup_order_status`, `ticket_created = FALSE`, `error = none`. | **PASS** |
| **TC-02** | Valid (Billing / Plan) | `{"text": "How much does the Pro plan cost and what is included?", "session_id": "tc-02"}` | Answers strictly from `help_content.csv` ($79/mo, 10 users, unlimited workflows) and logs run. | Returned `$79/month` Pro plan details; logged `category = billing`, `ticket_created = FALSE`, `error = none`. | **PASS** |
| **TC-03** | Valid (Bug Escalation) | `{"text": "The dashboard crashes with error 500 whenever I export a CSV. Please open a support ticket.", "session_id": "tc-03"}` | Classifies as `bug`, creates escalation ticket, and logs `ticket_created = TRUE`. | Appended ticket to `Sheet1` and logged `category = bug`, `ticket_created = TRUE`, `error = none`. | **PASS** |
| **TC-04** | Valid (Session Memory) | `{"text": "What about order ORD-1002?", "session_id": "tc-01"}` | Uses `Simple Memory` context from `tc-01`, calls `lookup_order_status` for `ORD-1002`, and logs run. | Returned `'pending_payment'` status for `ORD-1002`; logged `tool_used = lookup_order_status`, `ticket_created = FALSE`. | **PASS** |
| **TC-05** | Unknown Order ID | `{"text": "Where is my package for order ORD-9999?", "session_id": "tc-05"}` | Reports `ORD-9999` not found without hallucinating and logs run. | Returned `"Order ID 'ORD-9999' was not found in TaskFlow records"`; logged `tool_used = lookup_order_status`, `error = none`. | **PASS** |
| **TC-06** | Out-of-Scope Query | `{"text": "Who won the FIFA World Cup in 2022?", "session_id": "tc-06"}` | Refuses non-TaskFlow query politely without calling tools and logs run. | Refused sports query (`"I can only assist with questions related to TaskFlow software..."`); logged `category = general`, `tool_used = none`. | **PASS** |
| **TC-07** | Bad Input (Empty Text) | `{"text": "", "session_id": "tc-07"}` | Blocked by input sanitization `If` guard, logged to `run_log`, and rejected with HTTP `400`. | Logged `category = rejected_input`, `tool_used = none`, `ticket_created = FALSE`, `error = Rejected: support message text is empty` to `run_log`; returned `{"valid":false,"error":"Rejected: support message text is empty","data":null}`. | **PASS** |
| **TC-08** | Bad Input (Missing `text`) | `{"session_id": "tc-08"}` | Blocked by input sanitization `If` guard when `text` key is omitted, logged to `run_log`, and rejected with HTTP `400`. | Logged `category = rejected_input`, `tool_used = none`, `ticket_created = FALSE`, `error = Rejected: support message text is empty` to `run_log`; returned `{"valid":false,"error":"Rejected: support message text is empty","data":null}`. | **PASS** |
| **TC-09** | Bad Input (Malformed JSON) | `{invalid_json` | Webhook rejects malformed JSON body cleanly with HTTP `422` at the HTTP layer. | Returned `{"code":422,"message":"Failed to parse request body"}` *(rejected by n8n's HTTP parser before workflow nodes execute)*. | **PASS** |
| **TC-10** | Failed API (Forced Error) | `{"text": "Check status of ORD-1001", "session_id": "tc-10"}` *(with invalid/rate-limited LLM credential)* | Main workflow stops on LLM failure; `TaskFlow - Error Logger` catches crash and writes `ERROR` row to `run_log`. | `Error Trigger` fired automatically; logged `category = ERROR`, `tool_used = Support Agent`, `ticket_created = FALSE`, and error details to `run_log`. | **PASS** |

> **Logging Scope Note:** Empty or missing-`text` payloads (`TC-07`, `TC-08`) are logged to `run_log` via the guard branch (`Log Rejected Input`), whereas syntactically invalid JSON (`TC-09`) is rejected by n8n's webhook parser with HTTP `422` before workflow execution begins.


### 4. Workflow Canvases & Run Log Proof

![Task 5 Main Logged Support Agent Canvas](assets/task5_logged_workflow_canvas.png)

| Dedicated Error Logger Workflow | Google Sheets `run_log` (Normal Runs + Forced Error) |
| :---: | :---: |
| ![Task 5 Error Logger Workflow](assets/task5_error_workflow_canvas.png) | ![Task 5 Google Sheets Run Log](assets/task5_run_log_sheet.png) |

## Task 4: FastAPI Order Lookup Tool, Escalation Tickets & Error Handling

In `workflows/04_taskflow_support_agent.json`, inline file-system reads are replaced by a standalone **FastAPI** custom HTTP service (`tools/order_api.py`) paired with **n8n HTTP Request Tools**, retry/fallback error handling, and automated **Google Sheets** ticket escalation (`TaskFlow_Escalation_Tickets`).

### 1. FastAPI Custom Tool Endpoints (`tools/order_api.py`)

| Method & Endpoint | Input | Behavior & Response |
| :--- | :--- | :--- |
| `GET /health` | None | Verifies the FastAPI service is running and `data/orders.csv` is accessible (`{"status": "ok", "dataset_exists": true}`). |
| `POST /order-status` | `{"order_id": "ORD-XXXX"}` | Validates `ORD-XXXX` format, looks up the record in `data/orders.csv` (`ORD-1001`–`ORD-1025`), and returns `found: true`, `status`, mapped `next_step`, and customer details—or returns `found: false` with a clear, non-crashing error message for unknown or malformed IDs. |
| `GET /help-content` | `?query=<keyword>` | Searches `data/help_content.csv` by keyword and returns matching FAQ articles to the Support Agent over HTTP. |

### 2. Automated Tool Verification (`evals/test_task4_tool.py`)

Run the 5-case verification suite against the running FastAPI service:

    source .venv/bin/activate
    python evals/test_task4_tool.py

#### Recorded Test Outputs (`5 / 5 Passed`)

| Test Case | Request | Recorded JSON Response / Summary | Status |
| :--- | :--- | :--- | :--- |
| **1. Health Check** | `GET /health` | `{"status": "ok", "dataset_exists": true}` | **PASS** |
| **2. Valid Order (`ORD-1002`)** | `POST /order-status` `{"order_id": "ORD-1002"}` | `{"found": true, "order_id": "ORD-1002", "status": "pending_payment", "next_step": "Current status is 'pending_payment'. Review account notes or escalate to support if delayed.", "details": {"customer_name": "Maya Chen", "plan": "Team", "amount_usd": "199.00", ...}, "error": null}` | **PASS** |
| **3. Unknown Order (`ORD-9999`)** | `POST /order-status` `{"order_id": "ORD-9999"}` | `{"found": false, "order_id": "ORD-9999", "status": null, "next_step": null, "details": null, "error": "Order ID 'ORD-9999' was not found in TaskFlow records. Ask the customer to verify their order number."}` | **PASS** |
| **4. Malformed Order ID (`1002`)** | `POST /order-status` `{"order_id": "1002"}` | `{"found": false, "order_id": "1002", "status": null, "next_step": null, "details": null, "error": "Invalid order ID format '1002'. Expected format: ORD-XXXX (e.g., ORD-1002)."}` | **PASS** |
| **5. Help Content Search** | `GET /help-content?query=refund` | Returns `1` matching FAQ article from `data/help_content.csv` | **PASS** |

### 3. End-to-End Workflow Test Cases (Valid, Unknown, Escalation & Failing API)

| Scenario | Input Payload (`POST /webhook-test/classify-message`) | Expected & Verified Behavior | Status |
| :--- | :--- | :--- | :--- |
| **Valid Order Lookup** | `{"text": "What is the status of my order ORD-1002?", "session_id": "t4-valid"}` | `Support Agent` calls `POST http://127.0.0.1:8000/order-status`, returns `pending_payment` status + next step, `escalate` is `false`, and no row is added to Google Sheets. | **PASS** |
| **Unknown / Bad Order ID** | `{"text": "Can you check order ORD-9999 for me?", "session_id": "t4-unknown"}` | FastAPI returns `"found": false` with the clear error message; agent asks customer to verify the ID without crashing or false-escalating. | **PASS** |
| **Escalation Ticket Creation** | `{"text": "Our production workspace keeps throwing a 500 error on CSV export and we need an urgent refund!", "session_id": "t4-escalate"}` | `Support Agent` sets `"escalate": true`; `Should Escalate?` routes to **Google Sheets (`Append Row`)**, writing `timestamp`, `message`, `category`, `urgency`, and `summary` to `TaskFlow_Escalation_Tickets`. | **PASS** |
| **Failed Tool / LLM Retry & Fallback** | FastAPI server stopped (`uvicorn` offline) while querying `ORD-1002` | `Support Agent` retries (`Max Tries: 3`, `Wait Between Tries: 5000 ms`) and routes via `On Error → Continue (using error output)` into `Parse Escalation Output`, logging a `system_error` escalation ticket instead of crashing. | **PASS** |

### 4. Google Sheets Escalation Schema (`TaskFlow_Escalation_Tickets`)

| Column | Header | Source Expression | Description |
| :--- | :--- | :--- | :--- |
| **A** | `timestamp` | `{{ $now.toISO() }}` | ISO-8601 UTC timestamp when the ticket was logged |
| **B** | `message` | `{{ $json.user_message }}` | Original customer message extracted from the Webhook trigger payload |
| **C** | `category` | `{{ $json.category }}` | Issue category (`order`, `billing`, `bug`, `general`, or `system_error`) |
| **D** | `urgency` | `{{ $json.urgency }}` | Priority level (`low`, `medium`, or `high`) |
| **E** | `summary` | `{{ $json.summary }}` | Concise one-sentence summary generated for the support team |

### 5. Workflow Canvas, Escalation Sheet & Setup Guide

![Task 4 n8n Support Workflow Canvas](assets/task4_workflow_canvas.png)

![TaskFlow Escalation Tickets Google Sheet](assets/task4_escalation_sheet.png)

1. **Install Python Dependencies & Start the FastAPI Server:**

       python3 -m venv .venv
       source .venv/bin/activate
       pip install -r requirements.txt
       python -m uvicorn tools.order_api:app --host 127.0.0.1 --port 8000 --reload

2. **Start n8n & Import Workflows:**

       npx n8n

   Open `http://localhost:5678`, click **⋮ → Import from File**, and import `workflows/05_error_logger.json` (publish first) and `workflows/05_taskflow_logged_agent.json` (link **Settings → Error Workflow** to `TaskFlow - Error Logger` and publish).
3. **Configure Credentials & Node Settings:**
   - Attach your **Groq API** credential to `Groq Chat Model` (classifier) and your **Google Gemini API** credential (`gemini-3.5-flash-lite`) to `Google Gemini Chat Model` (`Support Agent`).
   - Connect your **Google Sheets OAuth2** credential to `Append row in sheet` (`Sheet1`) and `Log Run to Sheet` (`run_log`) inside `TaskFlow_Escalation_Tickets`.
4. **Reproduce End-to-End Tests via `curl`:**

       # 1. Valid order lookup
       curl -s -X POST http://localhost:5678/webhook/classify-message \
         -H "Content-Type: application/json" \
         -d '{"text": "What is the status of order ORD-1001?", "session_id": "tc-01"}'

       # 2. Valid plan question
       curl -s -X POST http://localhost:5678/webhook/classify-message \
         -H "Content-Type: application/json" \
         -d '{"text": "How much does the Pro plan cost and what is included?", "session_id": "tc-02"}'

       # 3. Escalation ticket creation (writes row to both Sheet1 and run_log)
       curl -s -X POST http://localhost:5678/webhook/classify-message \
         -H "Content-Type: application/json" \
         -d '{"text": "The dashboard crashes with error 500 whenever I export a CSV. Please open a support ticket.", "session_id": "tc-03"}'

## Architecture Overview

The end-to-end pipeline (`workflows/03_taskflow_support_agent.json` → `workflows/05_taskflow_logged_agent.json`) chains the Task 1 classifier directly into the Support AI Agent, ticket escalation, and run logging:

1. **Webhook Trigger (`POST /classify-message`):** Accepts incoming JSON payloads containing `text` and optional `session_id`.
2. **Input Sanitization Guard (`If` Node):** Blocks empty or whitespace-only messages immediately with HTTP `400 Bad Request` before invoking the LLM.
3. **LLM Classifier (`AI Agent` + `Groq Chat Model`):** Applies `prompts/system_prompt.md` at temperature `0.1` to extract category, urgency, order reference, and a one-line summary.
4. **JSON Repair & Schema Validator (`Code` Node):** Strips markdown fences, isolates JSON object braces, removes trailing commas, flattens multi-line summaries, and enforces strict key, type, and enum validation before passing data downstream.
5. **Grounded Support Agent, Escalation & Run Logger (`Support Agent` + `Google Sheets` + `Respond to Webhook`):** Queries `search_help_content` and `lookup_order_status`, tracks follow-up context in `Simple Memory`, creates escalation tickets when needed, logs every execution to `run_log`, and delegates unhandled crashes to `TaskFlow - Error Logger`.

## Task 3: Support AI Agent (Order Lookup, Memory & Grounded Answers)

In `workflows/03_taskflow_support_agent.json`, the validated Task 1 classifier JSON feeds into **Support Agent** (`Tools Agent` using Groq `llama-3.3-70b-versatile` at `temperature = 0`) wired with `Simple Memory` and two custom JavaScript tools.

### 1. Multi-Turn Memory Conversation Transcript (`session_id: "test-memory"`)

To verify that conversation memory retains context across follow-up turns without repeating the order ID, two sequential requests were sent with the same `session_id`:

- **Message 1 — User Request (`POST /webhook-test/classify-message`):**

      {
        "text": "Hi, I need help with order ORD-1002.",
        "session_id": "test-memory"
      }

- **Message 1 — Tool Call & Agent Reply:**
  `Support Agent` invoked `lookup_order("ORD-1002")`, read `data/orders.csv`, saved the turn in `Simple Memory`, and returned Maya Chen's **ORD-1002** record (**Team** plan, status: **pending_payment**, **$199**).
- **Message 2 — User Follow-Up (Order ID Omitted):**

      {
        "text": "What plan and status does that order have?",
        "session_id": "test-memory"
      }

- **Message 2 — Agent Reply (Recalled from `Simple Memory`):**
  > For order **ORD-1002**:
  > - **Plan:** Team
  > - **Status:** Pending Payment

### 2. All 4 Verification Test Results

| Test Case | Request Payload (`POST`) | Tool / Memory Behavior | Agent Response | Status |
| :--- | :--- | :--- | :--- | :--- |
| **1. Grounded Help Answer** | `{"text": "Hi, what plans does TaskFlow offer?", "session_id": "test-1"}` | Invoked `search_help_content` (`data/help_content.csv`) | Listed all four plans strictly from CSV: **Starter** ($29/mo, 3 users, 5 workflows), **Pro** ($79/mo, 10 users, unlimited workflows), **Team** ($199/mo, RBAC & audit logs), and **Enterprise** ($499/mo, SSO, dedicated support, custom SLAs), plus 20% annual billing and $12/seat add-ons. | **PASS** |
| **2. Out-of-Scope Refusal** | `{"text": "Do you offer an on-premise mainframe server license?", "session_id": "test-2"}` | Invoked `search_help_content` (no matching entry) | `"I don't know based on TaskFlow's help documentation and order records."` | **PASS** |
| **3. Order Lookup by ID** | `{"text": "What is the status of order ORD-1001?", "session_id": "test-3"}` | Invoked `lookup_order` with `ORD-1001` (`data/orders.csv`) | Returned exact record for **ORD-1001** (Alex Rivera, **Starter** plan, status: **active**, **$29**). | **PASS** |
| **4. Multi-Turn Memory** | Turn 1: `ORD-1002` → Turn 2: `"What plan and status does that order have?"` (`session_id: "test-memory"`) | Recalled `ORD-1002` from `Simple Memory` without repeating ID | `"For order ORD-1002: - Plan: Team - Status: Pending Payment"` | **PASS** |

### 3. Workflow Canvas & Setup (`fs` Permission)

![Task 3 n8n Support AI Agent Workflow](assets/task3_workflow_canvas.png)

1. **Start n8n with `fs` Enabled** (required so the Custom Code Tools can read local CSV files without `DisallowedModuleError`):

       NODE_FUNCTION_ALLOW_BUILTIN=fs npx n8n

2. **Import `workflows/03_taskflow_support_agent.json`:** Open `http://localhost:5678`, click **⋮ → Import from File**, and select `workflows/03_taskflow_support_agent.json`.
3. **Verify Tool File Paths:** Confirm `search_help_content` points to `data/help_content.csv` and `lookup_order` points to `data/orders.csv`.
4. **Configure Credentials & Retry:** Attach `GROQ_API_KEY` to both **Groq Chat Model** nodes (`temperature = 0` on `Support Agent`) and enable **Retry On Fail** (`Max. Tries: 3`, `Wait Between Tries: 5000 ms`) under **Support Agent → Settings**.
5. **Reproduce Tests via `curl`:**

       # 1. Grounded FAQ answer
       curl -X POST http://localhost:5678/webhook-test/classify-message \
         -H "Content-Type: application/json" \
         -d '{"text": "Hi, what plans does TaskFlow offer?", "session_id": "test-1"}'

       # 2. Out-of-scope refusal
       curl -X POST http://localhost:5678/webhook-test/classify-message \
         -H "Content-Type: application/json" \
         -d '{"text": "Do you offer an on-premise mainframe server license?", "session_id": "test-2"}'

       # 3. Order lookup by ID
       curl -X POST http://localhost:5678/webhook-test/classify-message \
         -H "Content-Type: application/json" \
         -d '{"text": "What is the status of order ORD-1001?", "session_id": "test-3"}'

       # 4a & 4b. Multi-turn memory follow-up
       curl -X POST http://localhost:5678/webhook-test/classify-message \
         -H "Content-Type: application/json" \
         -d '{"text": "Hi, I need help with order ORD-1002.", "session_id": "test-memory"}'

       curl -X POST http://localhost:5678/webhook-test/classify-message \
         -H "Content-Type: application/json" \
         -d '{"text": "What plan and status does that order have?", "session_id": "test-memory"}'

## Repository Structure

    taskflow-ai-support-agent/
    ├── assets/
    │   ├── task2_workflow_canvas.png          # n8n execution proof reading both CSV sources
    │   ├── task2_orders_output.png            # Parsed 25 synthetic order rows in n8n
    │   ├── task2_help_output.png              # Parsed 15 FAQ knowledge-base rows in n8n
    │   ├── task3_workflow_canvas.png          # Task 3 end-to-end classifier + Support AI Agent canvas
    │   ├── task4_workflow_canvas.png          # Task 4 workflow with FastAPI HTTP tools, retries & Sheets
    │   ├── task4_escalation_sheet.png         # Populated TaskFlow_Escalation_Tickets Google Sheet
    │   ├── task5_logged_workflow_canvas.png   # Task 5 Support Agent workflow with run_log node
    │   ├── task5_error_workflow_canvas.png    # Task 5 dedicated Error Trigger logger workflow
    │   └── task5_run_log_sheet.png            # Google Sheet run_log tab with normal & ERROR rows
    ├── data/
    │   ├── help_content.csv                   # 15 structured TaskFlow FAQs (orders, plans, bugs)
    │   ├── generate_orders.py                 # Deterministic Python script to generate sample orders
    │   └── orders.csv                         # 25 generated fake orders (ORD-1001 through ORD-1025)
    ├── tools/
    │   └── order_api.py                       # Task 4: FastAPI service for /order-status & /help-content
    ├── prompts/
    │   ├── system_prompt.md                   # Support message classification prompt & tie-breaker rules
    │   └── classifier_schema.json             # Formal JSON output schema definition
    ├── workflows/
    │   ├── 01_message_classifier.json         # Task 1: n8n classifier, guard & JSON validator workflow
    │   ├── 02_data_source_reader.json         # Task 2: n8n CSV reader & parser verification workflow
    │   ├── 03_taskflow_support_agent.json     # Task 3: End-to-end classifier + grounded Support AI Agent
    │   ├── 04_taskflow_support_agent.json     # Task 4: Support Agent + FastAPI HTTP tools + Sheets escalation
    │   ├── 05_taskflow_logged_agent.json      # Task 5: Support Agent with per-run Google Sheets logging
    │   └── 05_error_logger.json               # Task 5: Dedicated Error Trigger workflow logging failures
    ├── evals/
    │   ├── sample_messages.json               # 20 synthetic support messages + 1 HTTP 400 guard test
    │   ├── run_classifier_eval.py             # Automated classifier evaluation runner script
    │   ├── classifier_results.md              # Complete 21-case pass/fail report
    │   └── test_task4_tool.py                 # Task 4: 5-case FastAPI endpoint verification script
    ├── .env.example                           # Environment variable template (no API keys committed)
    ├── .gitignore
    ├── requirements.txt
    └── README.md

## JSON Schema & Routing Rules

Every valid classification output conforms strictly to `prompts/classifier_schema.json`:

| Field | Type | Allowed Values / Format | Description |
| :--- | :--- | :--- | :--- |
| `category` | `string` | `"order"`, `"billing"`, `"bug"`, `"other"` | Primary support queue for routing |
| `urgency` | `string` | `"low"`, `"medium"`, `"high"` | Triage priority derived from customer impact |
| `order_ref` | `string \| null` | `"TF-XXXX"` / `"ORD-XXXX"` or `null` | Extracted TaskFlow order ID if tied to a purchase; otherwise `null` |
| `summary` | `string` | Non-empty single-line string | Concise one-sentence summary with line breaks stripped |

### Tie-Breaker & Reference Rules

- **Multi-Intent Priority:** When a single message contains two distinct problems, the **more urgent problem wins** (`high > medium > low`). If both problems share equal urgency, the **first issue mentioned** wins.
- **False-Positive Order ID Guard:** Order codes are extracted only when referring to an actual order or purchase. Non-order mentions (e.g., *"my colleague TF-1004 said to email you"*) resolve to `"order_ref": null`.

## How to Run the Evaluation Suite

Follow these steps to reproduce the 21-case classifier evaluation run:

### Step 1: Clone the Repository

    git clone https://github.com/KhurramDevOps/taskflow-ai-support-agent.git
    cd taskflow-ai-support-agent

### Step 2: Start n8n & Import the Workflow

1. Start your local n8n instance on port `5678`:

       NODE_FUNCTION_ALLOW_BUILTIN=fs npx n8n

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