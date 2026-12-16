# TaskFlow AI Support Agent

> **Demo Walkthrough Video:** [Watch the 3–5 Minute TaskFlow AI Support Agent Demo (Google Drive)](https://drive.google.com/file/d/1ew5JDLhLvqVG5Sb_LumTseTulv2gZLHT/view?usp=sharing)

> **Synthetic Data Notice:** All data in this repository—including support messages, FAQ entries (`data/help_content.csv`), customer profiles, and order records (`ORD-1001`–`ORD-1025` in `data/orders.csv`)—is **100% synthetic sample data** generated strictly for internship development and testing. No real customer records or live production systems are connected.

An automated customer support triage, resolution, escalation, and logging system built for **TaskFlow Software** using **n8n**, **FastAPI**, **Groq**, **Google Gemini**, **Google Sheets**, and **Python**. The system classifies incoming support messages into validated JSON, checks sample order records via a local FastAPI HTTP service, answers grounded FAQs, maintains multi-turn session memory, logs every execution (including guard rejections and unhandled errors) to Google Sheets, and creates escalation tickets when human review is required.

## Table of Contents

- [Architecture Overview (Final Pipeline)](#architecture-overview-final-pipeline)
- [Repository Structure](#repository-structure)
- [Setup & Environment Variables Guide](#setup--environment-variables-guide)
- [Task 6 & Task 5: Final Logged Workflow, Error Logger & Test Checklist](#task-6--task-5-final-logged-workflow-error-logger--test-checklist)
- [Limitations & What This Agent Must Not Be Used For](#limitations--what-this-agent-must-not-be-used-for)
- [Task 4: FastAPI Order Lookup Tool, Escalation Tickets & Error Handling](#task-4-fastapi-order-lookup-tool-escalation-tickets--error-handling)
- [Task 3: Support AI Agent (Order Lookup, Memory & Grounded Answers)](#task-3-support-ai-agent-order-lookup-memory--grounded-answers)
- [Task 2: Synthetic Knowledge Base & Order Records](#task-2-synthetic-knowledge-base--order-records)
- [Task 1: Message Classifier, JSON Schema & Evaluation Suite](#task-1-message-classifier-json-schema--evaluation-suite)
- [Synthetic Data Disclaimer](#synthetic-data-disclaimer)

## Architecture Overview (Final Pipeline)

The production pipeline (`workflows/05_taskflow_logged_agent.json` paired with `workflows/05_error_logger.json`) processes every request through seven deterministic stages:

1. **Webhook Trigger (`POST /webhook/classify-message`):** Accepts incoming JSON payloads containing `text` and an optional `session_id`.
2. **Input Sanitization Guard (`If` Node):** Blocks empty or missing-`text` payloads before invoking any LLM. Rejected requests route through **`Log Rejected Input`** (`category = rejected_input` in `run_log`) and return HTTP `400` via `Respond to Webhook1`.
3. **LLM Triage Classifier (`AI Agent` + `Groq Chat Model`):** Applies `prompts/system_prompt.md` at `temperature = 0.1` to extract `category`, `urgency`, `order_ref`, and a single-line `summary`.
4. **JSON Repair & Schema Validator (`Parse Classifier Output`):** Strips markdown fences, isolates JSON object braces, removes trailing commas, and validates keys, types, and enums.
5. **Grounded Support Agent (`Support Agent` + `Google Gemini` + `Simple Memory`):** Answers strictly from TaskFlow's FastAPI tools (`POST /order-status` and `GET /help-content`), remembers follow-up context per `session_id`, and refuses out-of-scope queries or unknown order IDs without hallucinating.
6. **Escalation & Run Logger (`Parse Escalation Output` → `Should Escalate?` → `Log Run to Sheet`):** Tracks which tools executed, creates a support ticket in `Sheet1` when `escalate` is `true`, and writes a unified audit row to the `run_log` tab for both escalated and non-escalated runs before `Respond to Webhook` replies to the caller.
7. **Dedicated Error Workflow (`workflows/05_error_logger.json`):** Triggered automatically by n8n's `Error Trigger` whenever the main workflow stops on an unhandled failure (`Stop Workflow`), logging an `ERROR` row with the execution ID, failed node name, and error message to `run_log`.

## Repository Structure

    taskflow-ai-support-agent/
    ├── assets/
    │   ├── task2_workflow_canvas.png          # n8n execution proof reading both CSV sources
    │   ├── task2_orders_output.png            # Parsed 25 synthetic order rows in n8n
    │   ├── task2_help_output.png              # Parsed 15 FAQ knowledge-base rows in n8n
    │   ├── task3_workflow_canvas.png          # Task 3 end-to-end classifier + Support AI Agent canvas
    │   ├── task4_workflow_canvas.png          # Task 4 workflow with FastAPI HTTP tools, retries & Sheets
    │   ├── task4_escalation_sheet.png         # Populated TaskFlow_Escalation_Tickets Google Sheet
    │   ├── task5_logged_workflow_canvas.png   # Final Support Agent workflow with run_log & guard logging
    │   ├── task5_error_workflow_canvas.png    # Dedicated Error Trigger logger workflow
    │   └── task5_run_log_sheet.png            # Google Sheet run_log tab with normal, rejected & ERROR rows
    ├── data/
    │   ├── help_content.csv                   # 15 structured TaskFlow FAQs (orders, plans, bugs)
    │   ├── generate_orders.py                 # Deterministic Python script to generate sample orders
    │   └── orders.csv                         # 25 generated sample orders (ORD-1001 through ORD-1025)
    ├── tools/
    │   └── order_api.py                       # FastAPI service for /health, /order-status & /help-content
    ├── prompts/
    │   ├── system_prompt.md                   # Support message classification prompt & tie-breaker rules
    │   └── classifier_schema.json             # Formal JSON output schema definition
    ├── workflows/
    │   ├── 01_message_classifier.json         # Task 1: n8n classifier, guard & JSON validator workflow
    │   ├── 02_data_source_reader.json         # Task 2: n8n CSV reader & parser verification workflow
    │   ├── 03_taskflow_support_agent.json     # Task 3: End-to-end classifier + grounded Support AI Agent
    │   ├── 04_taskflow_support_agent.json     # Task 4: Support Agent + FastAPI HTTP tools + Sheets escalation
    │   ├── 05_taskflow_logged_agent.json      # Final Main Workflow: Support Agent + guard/run Google Sheets logging
    │   └── 05_error_logger.json               # Final Error Workflow: Error Trigger logging unhandled failures
    ├── evals/
    │   ├── sample_messages.json               # 20 synthetic support messages + 1 HTTP 400 guard test
    │   ├── run_classifier_eval.py             # Automated classifier evaluation runner script
    │   ├── classifier_results.md              # Complete 21-case pass/fail report
    │   └── test_task4_tool.py                 # 5-case FastAPI endpoint verification script
    ├── .env.example                           # Environment variable template (no API keys committed)
    ├── .gitignore
    ├── requirements.txt
    └── README.md

## Setup & Environment Variables Guide

> **Secret Handling Policy:** No API keys, OAuth tokens, or `.env` files are committed to this repository. Store all API keys in `.env` locally or inside n8n's encrypted **Credentials** manager.

### Step 1: Clone the Repository & Create `.env`

    git clone https://github.com/KhurramDevOps/taskflow-ai-support-agent.git
    cd taskflow-ai-support-agent
    cp .env.example .env

Configure your environment variables in `.env` (for local evaluation scripts) and in n8n Credentials:

| Variable / Credential | Where Used | Example / Description |
| :--- | :--- | :--- |
| `GROQ_API_KEY` | n8n **Groq API** Credential | API key for the `Groq Chat Model` triage classifier |
| `GEMINI_API_KEY` | n8n **Google Gemini API** Credential | API key for `Google Gemini Chat Model` (`gemini-3.5-flash-lite`) |
| `GOOGLE_SHEETS_OAUTH2` | n8n **Google Sheets OAuth2** Credential | OAuth2 connection to `TaskFlow_Escalation_Tickets` (`Sheet1` & `run_log`) |
| `N8N_WEBHOOK_URL` | `.env` (Python eval runner) | `http://localhost:5678/webhook/classify-message` |
| `REQUEST_DELAY_SEC` | `.env` (Python eval runner) | `3.5` (pacing delay between automated test calls) |

### Step 2: Start the Local FastAPI Tool Service

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    python -m uvicorn tools.order_api:app --host 127.0.0.1 --port 8000 --reload

Verify the service is healthy at `http://127.0.0.1:8000/health` (`{"status": "ok", "dataset_exists": true}`).

### Step 3: Start n8n & Import the Final Workflows

1. Start n8n locally via Node.js (or Docker with persistent storage):

       npx n8n

   *(If running n8n inside Docker Desktop, map port `5678:5678`, mount `-v n8n_data:/home/node/.n8n`, and point the two HTTP Request tools in n8n to `http://host.docker.internal:8000`.)*

2. Open `http://localhost:5678`, click **⋮ → Import from File**, and import both final workflows:
   - `workflows/05_error_logger.json` → attach your **Google Sheets OAuth2** credential to `Append row in sheet` (`run_log` tab) and click **Publish**.
   - `workflows/05_taskflow_logged_agent.json` → attach your **Groq**, **Google Gemini**, and **Google Sheets** credentials, open **Workflow Settings → Error Workflow**, select **`TaskFlow - Error Logger`**, and click **Publish**.

### Step 4: Run a Quick Verification Request

    curl -s -X POST http://localhost:5678/webhook/classify-message \
      -H "Content-Type: application/json" \
      -d '{"text": "What is the status of order ORD-1001?", "session_id": "verify-01"}'

## Task 6 & Task 5: Final Logged Workflow, Error Logger & Test Checklist

### 1. Google Sheets Run Log Schema (`run_log`)

Every request processed by `workflows/05_taskflow_logged_agent.json` (including guard-rejected empty inputs) and every unhandled crash caught by `workflows/05_error_logger.json` writes one structured row to the `run_log` tab of `TaskFlow_Escalation_Tickets`:

| Column | Header | Source / Expression | Description |
| :--- | :--- | :--- | :--- |
| **A** | `timestamp` | `{{ $now.toISO() }}` | ISO-8601 timestamp of the execution or failure |
| **B** | `workflow_name` | `{{ $workflow.name }}` | Source workflow name (`TaskFlow - Support Agent (Task 5)`) |
| **C** | `message` | `{{ $('Parse Escalation Output').item.json.user_message }}` | Incoming customer text (or `[Execution ID: <id>]` on crash) |
| **D** | `category` | `{{ $('Parse Escalation Output').item.json.category }}` | `order`, `billing`, `bug`, `general`, `rejected_input`, or `ERROR` |
| **E** | `agent_answer` | `{{ $('Parse Escalation Output').item.json.reply }}` | Final reply returned to the caller (empty on unhandled crash) |
| **F** | `tool_used` | `{{ $('Parse Escalation Output').item.json.tool_used }}` | `lookup_order_status`, `search_help_content`, `none`, or failed node |
| **G** | `ticket_created` | `{{ $('Append row in sheet').isExecuted ? 'true' : 'false' }}` | `TRUE` if an escalation ticket was written to `Sheet1`; otherwise `FALSE` |
| **H** | `error` | `none` (or `[<failedNode>] <errorMessage>`) | `none` on normal runs; rejection reason or crash message on errors |

### 2. 10-Case Test Checklist (`10 / 10 Passed`)

| ID | Scenario Type | Input Payload (`POST /webhook/classify-message`) | Expected Result | Verified Output & Log Entry | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-01** | Valid (Order Lookup) | `{"text": "What is the status of order ORD-1001?", "session_id": "tc-01"}` | Calls `lookup_order_status`, returns grounded `ORD-1001` status, logs row with `error = none`. | Returned `'active'` status; logged `category = order`, `tool_used = lookup_order_status`, `ticket_created = FALSE`, `error = none`. | **PASS** |
| **TC-02** | Valid (Billing / Plan) | `{"text": "How much does the Pro plan cost and what is included?", "session_id": "tc-02"}` | Answers strictly from `help_content.csv` ($79/mo, 10 users, unlimited workflows) and logs run. | Returned `$79/month` Pro plan details; logged `category = billing`, `ticket_created = FALSE`, `error = none`. | **PASS** |
| **TC-03** | Valid (Bug Escalation) | `{"text": "The dashboard crashes with error 500 whenever I export a CSV. Please open a support ticket.", "session_id": "tc-03"}` | Classifies as `bug`, creates escalation ticket, and logs `ticket_created = TRUE`. | Appended ticket to `Sheet1` and logged `category = bug`, `ticket_created = TRUE`, `error = none`. | **PASS** |
| **TC-04** | Valid (Session Memory) | `{"text": "What about order ORD-1002?", "session_id": "tc-01"}` | Uses `Simple Memory` context from `tc-01`, calls `lookup_order_status` for `ORD-1002`, and logs run. | Returned `'pending_payment'` status for `ORD-1002`; logged `tool_used = lookup_order_status`, `ticket_created = FALSE`. | **PASS** |
| **TC-05** | Unknown Order ID | `{"text": "Where is my package for order ORD-9999?", "session_id": "tc-05"}` | Reports `ORD-9999` not found without hallucinating and logs run. | Returned `"Order ID 'ORD-9999' was not found in TaskFlow records"`; logged `tool_used = lookup_order_status`, `error = none`. | **PASS** |
| **TC-06** | Out-of-Scope Query | `{"text": "Who won the FIFA World Cup in 2022?", "session_id": "tc-06"}` | Refuses non-TaskFlow query politely without calling tools and logs run. | Refused sports query (`"I can only assist with questions related to TaskFlow software..."`); logged `category = general`, `tool_used = none`. | **PASS** |
| **TC-07** | Bad Input (Empty Text) | `{"text": "", "session_id": "tc-07"}` | Blocked by input sanitization `If` guard, logged to `run_log`, and rejected with HTTP `400`. | Logged `category = rejected_input`, `tool_used = none`, `ticket_created = FALSE` to `run_log`; returned `{"valid":false,"error":"Rejected: support message text is empty","data":null}`. | **PASS** |
| **TC-08** | Bad Input (Missing `text`) | `{"session_id": "tc-08"}` | Blocked by input sanitization `If` guard when `text` key is omitted, logged to `run_log`, and rejected with HTTP `400`. | Logged `category = rejected_input`, `tool_used = none`, `ticket_created = FALSE` to `run_log`; returned `{"valid":false,"error":"Rejected: support message text is empty","data":null}`. | **PASS** |
| **TC-09** | Bad Input (Malformed JSON) | `{invalid_json` | Webhook rejects malformed JSON body cleanly with HTTP `422` at the HTTP layer. | Returned `{"code":422,"message":"Failed to parse request body"}` *(rejected by n8n's HTTP parser before workflow nodes execute)*. | **PASS** |
| **TC-10** | Failed API (Forced Error) | `{"text": "Check status of ORD-1001", "session_id": "tc-10"}` *(with invalid/rate-limited LLM credential)* | Main workflow stops on LLM failure; `TaskFlow - Error Logger` catches crash and writes `ERROR` row to `run_log`. | `Error Trigger` fired automatically; logged `category = ERROR`, `tool_used = Support Agent`, `ticket_created = FALSE`, and error details to `run_log`. | **PASS** |

### 3. Final Workflow Canvases & Run Log Proof

![Final Logged Support Agent Canvas](assets/task5_logged_workflow_canvas.png)

| Dedicated Error Logger Workflow | Google Sheets `run_log` (Normal, Rejected & Forced Error Rows) |
| :---: | :---: |
| ![TaskFlow Error Logger Workflow](assets/task5_error_workflow_canvas.png) | ![TaskFlow Google Sheets Run Log](assets/task5_run_log_sheet.png) |

## Limitations & What This Agent Must Not Be Used For

### Known Technical Limitations
- **100% Synthetic Sample Data Only:** All order records (`ORD-1001`–`ORD-1025` in `data/orders.csv`) and FAQ entries (`data/help_content.csv`) are generated sample datasets—no live database, CRM, or payment gateway is connected.
- **Local FastAPI Tool Dependency:** `lookup_order_status` and `search_help_content` rely on a locally hosted FastAPI server (`http://127.0.0.1:8000` or `http://host.docker.internal:8000` when running n8n in Docker). If the FastAPI process stops, order lookups fall back to retries and error escalation.
- **Ephemeral In-Memory Session Context:** `Simple Memory` stores short-term conversation turns in n8n's runtime memory; restarting n8n clears active session history, and memory is not shared across distributed workers.
- **Single-Instance / Local Webhook Setup:** The webhook (`POST /webhook/classify-message`) runs without authentication headers or rate-limiting middleware and is sized for local testing rather than high-concurrency production traffic.
- **Pre-Workflow Malformed JSON Rejection:** Syntactically broken JSON payloads (`TC-09`) are rejected at the HTTP layer by n8n's webhook body parser (`HTTP 422`) before workflow nodes execute, so they do not reach the `Log Rejected Input` Google Sheets node.

### What This Agent Must Not Be Used For
- **Real Customer Support or Production Orders:** Must **not** be connected to live customer inboxes, real PII, or real order/billing databases without adding authentication, encryption, database persistence, and compliance controls.
- **Financial Transactions, Refunds, or Account Modifications:** The agent is strictly read-only for order status and FAQ lookups; it must **not** be used to process refunds, charge cards, cancel subscriptions, or modify user permissions.
- **Autonomous High-Stakes Decisions Without Human Review:** Critical bugs, security incidents, billing disputes, and angry customer escalations are logged to `TaskFlow_Escalation_Tickets` for human triage—this agent must **not** replace human support sign-off on high-urgency tickets.

## Task 4: FastAPI Order Lookup Tool, Escalation Tickets & Error Handling

In `workflows/04_taskflow_support_agent.json`, inline file-system reads were replaced by a standalone **FastAPI** custom HTTP service (`tools/order_api.py`) paired with **n8n HTTP Request Tools**, retry/fallback error handling, and automated **Google Sheets** ticket escalation (`TaskFlow_Escalation_Tickets`).

### 1. FastAPI Custom Tool Endpoints (`tools/order_api.py`)

| Method & Endpoint | Input | Behavior & Response |
| :--- | :--- | :--- |
| `GET /health` | None | Verifies the FastAPI service is running and `data/orders.csv` is accessible (`{"status": "ok", "dataset_exists": true}`). |
| `POST /order-status` | `{"order_id": "ORD-XXXX"}` | Validates `ORD-XXXX` format, looks up the record in `data/orders.csv` (`ORD-1001`–`ORD-1025`), and returns `found: true`, `status`, mapped `next_step`, and customer details—or returns `found: false` with a clear, non-crashing error message for unknown or malformed IDs. |
| `GET /help-content` | `?query=<keyword>` | Searches `data/help_content.csv` by keyword and returns matching FAQ articles to the Support Agent over HTTP. |

### 2. Automated Tool Verification (`evals/test_task4_tool.py`)

    source .venv/bin/activate
    python evals/test_task4_tool.py

| Test Case | Request | Recorded JSON Response / Summary | Status |
| :--- | :--- | :--- | :--- |
| **1. Health Check** | `GET /health` | `{"status": "ok", "dataset_exists": true}` | **PASS** |
| **2. Valid Order (`ORD-1002`)** | `POST /order-status` `{"order_id": "ORD-1002"}` | `{"found": true, "order_id": "ORD-1002", "status": "pending_payment", "next_step": "Current status is 'pending_payment'. Review account notes or escalate to support if delayed.", "details": {"customer_name": "Maya Chen", "plan": "Team", "amount_usd": "199.00", ...}, "error": null}` | **PASS** |
| **3. Unknown Order (`ORD-9999`)** | `POST /order-status` `{"order_id": "ORD-9999"}` | `{"found": false, "order_id": "ORD-9999", "status": null, "next_step": null, "details": null, "error": "Order ID 'ORD-9999' was not found in TaskFlow records. Ask the customer to verify their order number."}` | **PASS** |
| **4. Malformed Order ID (`1002`)** | `POST /order-status` `{"order_id": "1002"}` | `{"found": false, "order_id": "1002", "status": null, "next_step": null, "details": null, "error": "Invalid order ID format '1002'. Expected format: ORD-XXXX (e.g., ORD-1002)."}` | **PASS** |
| **5. Help Content Search** | `GET /help-content?query=refund` | Returns `1` matching FAQ article from `data/help_content.csv` | **PASS** |

### 3. Google Sheets Escalation Schema (`TaskFlow_Escalation_Tickets` → `Sheet1`)

| Column | Header | Source Expression | Description |
| :--- | :--- | :--- | :--- |
| **A** | `timestamp` | `{{ $now.toISO() }}` | ISO-8601 UTC timestamp when the ticket was logged |
| **B** | `message` | `{{ $json.user_message }}` | Original customer message extracted from the Webhook trigger payload |
| **C** | `category` | `{{ $json.category }}` | Issue category (`order`, `billing`, `bug`, `general`, or `system_error`) |
| **D** | `urgency` | `{{ $json.urgency }}` | Priority level (`low`, `medium`, or `high`) |
| **E** | `summary` | `{{ $json.summary }}` | Concise one-sentence summary generated for the support team |

### 4. Task 4 Workflow Canvas & Escalation Sheet

![Task 4 n8n Support Workflow Canvas](assets/task4_workflow_canvas.png)

![TaskFlow Escalation Tickets Google Sheet](assets/task4_escalation_sheet.png)

## Task 3: Support AI Agent (Order Lookup, Memory & Grounded Answers)

In `workflows/03_taskflow_support_agent.json`, the validated classifier JSON feeds into **Support Agent** (`Tools Agent` wired with `Simple Memory` and local CSV lookup tools).

### 1. Multi-Turn Memory Conversation Transcript (`session_id: "test-memory"`)

- **Message 1 — User Request:** `{"text": "Hi, I need help with order ORD-1002.", "session_id": "test-memory"}`
- **Message 1 — Agent Reply:** Invoked `lookup_order("ORD-1002")`, saved the turn in `Simple Memory`, and returned Maya Chen's **ORD-1002** record (**Team** plan, status: **pending_payment**, **$199**).
- **Message 2 — User Follow-Up (Order ID Omitted):** `{"text": "What plan and status does that order have?", "session_id": "test-memory"}`
- **Message 2 — Agent Reply (Recalled from `Simple Memory`):**
  > For order **ORD-1002**:
  > - **Plan:** Team
  > - **Status:** Pending Payment

### 2. Task 3 Verification Test Results (`4 / 4 Passed`)

| Test Case | Request Payload (`POST`) | Tool / Memory Behavior | Agent Response | Status |
| :--- | :--- | :--- | :--- | :--- |
| **1. Grounded Help Answer** | `{"text": "Hi, what plans does TaskFlow offer?", "session_id": "test-1"}` | Invoked `search_help_content` (`data/help_content.csv`) | Listed all four plans strictly from CSV: **Starter** ($29/mo), **Pro** ($79/mo), **Team** ($199/mo), and **Enterprise** ($499/mo), plus 20% annual billing and $12/seat add-ons. | **PASS** |
| **2. Out-of-Scope Refusal** | `{"text": "Do you offer an on-premise mainframe server license?", "session_id": "test-2"}` | Invoked `search_help_content` (no matching entry) | `"I don't know based on TaskFlow's help documentation and order records."` | **PASS** |
| **3. Order Lookup by ID** | `{"text": "What is the status of order ORD-1001?", "session_id": "test-3"}` | Invoked `lookup_order` with `ORD-1001` (`data/orders.csv`) | Returned exact record for **ORD-1001** (Alex Rivera, **Starter** plan, status: **active**, **$29**). | **PASS** |
| **4. Multi-Turn Memory** | Turn 1: `ORD-1002` → Turn 2: `"What plan and status does that order have?"` (`session_id": "test-memory"`) | Recalled `ORD-1002` from `Simple Memory` without repeating ID | `"For order ORD-1002: - Plan: Team - Status: Pending Payment"` | **PASS** |

![Task 3 n8n Support AI Agent Workflow](assets/task3_workflow_canvas.png)

## Task 2: Synthetic Knowledge Base & Order Records

To ground the support agent in TaskFlow's own data without touching real customer records, Task 2 introduced two local sample CSV datasets and a deterministic Python generator script (`SEED = 42`).

| File | Records | Schema / Columns | Purpose |
| :--- | :--- | :--- | :--- |
| [`data/help_content.csv`](data/help_content.csv) | **15 FAQs** | `faq_id`, `category`, `question`, `answer`, `last_updated` | Sample knowledge base covering `orders` (5), `plans` (5), and `bugs` (5) |
| [`data/orders.csv`](data/orders.csv) | **25 Orders** | `order_id`, `customer_name`, `customer_email`, `plan`, `status`, `amount_usd`, `last_update`, `notes` | Sample order table (`ORD-1001`–`ORD-1025`) covering `active`, `pending_payment`, `processing`, `failed`, `cancelled`, and `refunded` statuses |

Reproduce the sample orders deterministically:

    python3 data/generate_orders.py

![Task 2 n8n Workflow Execution](assets/task2_workflow_canvas.png)

| Parsed Orders Output (25 Rows) | Parsed Help Content Output (15 Rows) |
| :---: | :---: |
| ![Orders CSV Output](assets/task2_orders_output.png) | ![Help Content CSV Output](assets/task2_help_output.png) |

## Task 1: Message Classifier, JSON Schema & Evaluation Suite

### 1. JSON Schema & Routing Rules (`prompts/classifier_schema.json`)

| Field | Type | Allowed Values / Format | Description |
| :--- | :--- | :--- | :--- |
| `category` | `string` | `"order"`, `"billing"`, `"bug"`, `"other"` | Primary support queue for routing |
| `urgency` | `string` | `"low"`, `"medium"`, `"high"` | Triage priority derived from customer impact |
| `order_ref` | `string \| null` | `"TF-XXXX"` / `"ORD-XXXX"` or `null` | Extracted TaskFlow order ID if tied to a purchase; otherwise `null` |
| `summary` | `string` | Non-empty single-line string | Concise one-sentence summary with line breaks stripped |

- **Multi-Intent Priority:** When a single message contains two distinct problems, the **more urgent problem wins** (`high > medium > low`). If both problems share equal urgency, the **first issue mentioned** wins.
- **False-Positive Order ID Guard:** Order codes are extracted only when referring to an actual order or purchase; non-order mentions resolve to `"order_ref": null`.

### 2. Classifier Evaluation Suite (`evals/run_classifier_eval.py`)

    python evals/run_classifier_eval.py

- **Classifier Prompt Evaluation (`MSG-01` – `MSG-20`):** **20 / 20 PASSED (100.0%)**
- **Input Sanitization Guard Test (`MSG-21`):** **1 / 1 PASSED (100.0%)**

Full results for all 21 cases are recorded in [`evals/classifier_results.md`](evals/classifier_results.md):

| ID | Edge Case | Input Message | Returned Output | Result |
| :--- | :--- | :--- | :--- | :--- |
| **MSG-04** | Multi-intent (`order` + `billing`, equal urgency) | *"Two things: first, order TF-1027 for 10 extra guest seats is still stuck in 'pending' after 48 hours, and second, we were billed twice on our corporate card for it."* | `{"category": "order", "urgency": "high", "order_ref": "TF-1027", ...}` | **PASS** |
| **MSG-09** | Multi-intent (`billing` + `bug`, equal urgency) | *"Our auto-renewal payment failed even though our Visa card is valid, and every time I click 'Update Payment Method' in Settings the billing page throws a blank white screen."* | `{"category": "billing", "urgency": "high", "order_ref": null, ...}` | **PASS** |
| **MSG-17** | Single-word greeting | *"hi"* | `{"category": "other", "urgency": "low", "order_ref": null, ...}` | **PASS** |
| **MSG-19** | Non-order ID trap | *"Hi, my colleague TF-1004 said to email you about getting an educational discount for our university research lab."* | `{"category": "other", "urgency": "low", "order_ref": null, ...}` | **PASS** |
| **MSG-21** | Empty input guard (HTTP `400`) | `"   "` *(whitespace-only)* | `{"valid": false, "error": "Rejected: support message text is empty", "data": null}` | **PASS** |

## Synthetic Data Disclaimer

All support messages, FAQ knowledge-base entries (`data/help_content.csv`), customer names, `@example.com` email addresses, order IDs (`TF-XXXX` and `ORD-1001` – `ORD-1025`), order records (`data/orders.csv`), and evaluation datasets in this repository are **100% synthetic sample data** generated strictly for internship development and testing. No real customer information or live production systems are connected.