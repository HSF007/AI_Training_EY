# E-commerce Returns & Refund Processing

### Key Features

- Automated return eligibility review.
- AI-powered risk assessment.
- Rule-based risk validation.
- Automatic approval for low-risk requests.
- Human manager approval for high-value or high-risk requests.
- Workflow pause and resume functionality.
- Customer-facing decision generation.
- Asynchronous multi-agent execution.

---

## 2. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| Microsoft Agent Framework | Multi-agent workflow orchestration |
| OpenAI-compatible API | AI model integration |
| AsyncOpenAI | Asynchronous model communication |
| python-dotenv | Environment variable management |
| JSON | Return request input data |
| Dataclasses | Structured manager approval request |

---

## 3. Workflow Architecture

The workflow consists of four major stages involving three AI agents and one approval gateway.

```text
           Customer Return Request
                      |
                      v
          +-----------------------+
          |   EligibilityAgent    |
          |                       |
          | Checks return policy  |
          | and item eligibility  |
          +-----------------------+
                      |
                      v
          +-----------------------+
          |      RiskAgent        |
          |                       |
          | Assesses return risk  |
          | and assigns LOW/HIGH  |
          +-----------------------+
                      |
                      v
          +-----------------------+
          |    ApprovalGateway    |
          |                       |
          | Checks amount & risk  |
          +-----------------------+
                      |
             +--------+--------+
             |                 |
             v                 v
       LOW RISK /          HIGH VALUE /
       LOW VALUE           HIGH RISK
             |                 |
             v                 v
       AUTO APPROVAL      WORKFLOW PAUSES
                               |
                               v
                       MANAGER REVIEW
                               |
                         Approve / Reject
                               |
                               v
                       WORKFLOW RESUMES
                               |
             +-----------------+
             |
             v
       +-----------------------+
       |   CustomerResponse    |
       |        Agent          |
       |                       |
       | Generates final       |
       | decision record       |
       +-----------------------+
                      |
                      v
               FINAL OUTPUT
```

---

## 4. Agent Responsibilities

### 4.1 EligibilityAgent

**Purpose:** Evaluate whether a customer return request meets the return policy.

The agent reviews the following information:

- Whether the return request is within 30 days of delivery.
- Whether the customer invoice is available.
- Whether the item is unopened or damaged with supporting photographs.
- Whether previous returns in the last 90 days are fewer than three.

The agent generates eligibility findings based on the supplied return request.

**Executor:** `eligibility_review`

The executor sends the return request to the EligibilityAgent and stores its response in the `review` field.

### 4.2 RiskAgent

**Purpose:** Assess the potential risk associated with a return request.

The agent evaluates:

- Previous return frequency.
- Missing invoice or supporting evidence.
- High-value refund requests.
- Inconsistencies in return details.
- Product condition and return evidence.

The agent produces one of two risk classifications:

- `LOW`
- `HIGH`

Additional Python-based checks validate the AI-generated risk assessment.

**Executor:** `risk_review`

The executor stores the final risk classification in the `risk` field and forwards the updated request to the ApprovalGateway.

### 4.3 ApprovalGateway

**Purpose:** Decide whether a return request can be automatically approved or requires human manager approval.

The ApprovalGateway is implemented as a custom `Executor`, rather than an AI agent.

It applies the following conditions:

| Condition | Action |
|---|---|
| Amount below INR 25,000 and risk LOW | Automatic approval |
| Amount INR 25,000 or above | Manager approval |
| Risk HIGH | Manager approval |

**Automatic Approval:**

If manager approval is not required:

- Decision is set to `AUTO_APPROVED`.
- Decision maker is recorded as `Demo approval policy`.
- The workflow continues to the final summary stage.

**Manager Approval:**

If the request is high-value or high-risk:

- The workflow pauses using `ctx.request_info()`.
- A structured `ManagerApprovalRequest` is generated.
- The request ID, product, amount, and risk classification are displayed.
- The manager is asked to approve or reject the request.

### 4.4 Human-in-the-Loop Approval

The system uses the `@response_handler` decorator to handle the manager's response.

The manager can enter:

- `approve`
- `reject`

The `on_manager_decision()` method processes the response.

Depending on the manager's decision:

- `approve` → `MANAGER_APPROVED`
- `reject` → `MANAGER_REJECTED`

The decision maker is recorded as `Human manager`.

The workflow then resumes using `ctx.send_message()` and forwards the updated request to the final summary executor.

### 4.5 CustomerResponseAgent

**Purpose:** Generate the final customer-facing decision record.

The agent receives the complete return request, including:

- Request ID and order ID.
- Product information.
- Requested refund amount.
- Eligibility findings.
- Risk assessment.
- Final approval decision.
- Decision maker.

It generates a professional and concise customer response.

The agent is instructed not to claim that an actual refund, replacement, or payment has been processed.

**Executor:** `final_summary`

The final result is displayed using `ctx.yield_output()`.

---

## 5. Workflow Execution Steps

### Step 1: Load Environment Variables

The application loads environment variables from the `.env` file using `python-dotenv`.

The following configuration values are required:

- `AZURE_OPENAI_API_KEY`
- `AZURE_OPENAI_BASE_URL`
- `AZURE_OPENAI_MODEL`

These values are used to configure the OpenAI-compatible asynchronous client.

### Step 2: Load Return Requests

The application reads customer return requests from `returns.json`.

The JSON file contains the input information required for eligibility and risk evaluation.

Each return request is processed independently.

### Step 3: Initialize the AI Client

An `AsyncOpenAI` client is initialized using the configured API key and base URL.

The `OpenAIChatClient` is created with the configured model.

This client is shared by the AI agents in the workflow.

### Step 4: Build the Workflow

The `build_workflow()` function creates the three AI agents and their corresponding executors.

The `WorkflowBuilder` connects the executors in the following order:

1. `eligibility_review`
2. `risk_review`
3. `ApprovalGateway`
4. `final_summary`

The workflow starts execution from `eligibility_review`.

### Step 5: Perform Eligibility Review

The EligibilityAgent receives the customer return request.

It evaluates the return policy conditions and generates eligibility findings.

The findings are added to the request as the `review` field.

### Step 6: Perform Risk Assessment

The RiskAgent analyzes the updated request and assigns a risk classification.

Additional Python conditions validate the risk result.

The final classification is added to the request as the `risk` field.

### Step 7: Evaluate Approval Requirements

The ApprovalGateway checks two conditions:

- Is the requested amount INR 25,000 or higher?
- Is the assigned risk HIGH?

If neither condition is satisfied, the request is automatically approved.

Otherwise, the workflow requests manager approval.

### Step 8: Handle Manager Approval

For high-value or high-risk requests, the workflow pauses and waits for human input.

The manager reviews the request details and enters either `approve` or `reject`.

The response is collected using the pending request ID and passed back to the workflow.

The response handler updates the decision and resumes execution.

### Step 9: Generate Final Decision Record

The CustomerResponseAgent generates the final customer-facing response.

The `final_summary` executor displays the decision record using `ctx.yield_output()`.

### Step 10: Process the Next Request

After the current workflow completes, the application moves to the next return request in `returns.json`.

The same process is repeated until all return requests have been processed.

---

## 6. Human-in-the-Loop Workflow Mechanism

The Human-in-the-Loop functionality is implemented using three important Agent Framework components.

| Component | Responsibility |
|---|---|
| `ctx.request_info()` | Pauses the workflow and requests human input |
| `@response_handler` | Receives and processes the manager's response |
| `ctx.send_message()` | Sends the updated request back into the workflow |

The `run_one()` function handles workflow execution and response collection.

It listens to workflow events:

- `request_info`: Captures pending manager approval requests.
- `output`: Captures the final workflow output.

After receiving manager input, the function passes the response dictionary back through `workflow.run(responses=responses)` to resume the workflow.

This enables the workflow to continue execution without restarting the entire return request.

---

## 7. Project Structure

```text
E-commerce-Help-Agent-Assessment/
│
├── returns_workflow.py
│
├── returns.json
│
├── .env
│
└── README.md
```

### File Description

| File | Description |
|---|---|
| `returns_workflow.py` | Main application containing agents, executors, workflow orchestration, and manager approval logic |
| `returns.json` | Input dataset containing customer return requests |
| `.env` | Stores API configuration and environment variables |
| `README.md` | Project documentation and execution instructions |

---

## 8. Environment Configuration

Create a `.env` file in the project directory.

Add the following configuration:

```env
AZURE_OPENAI_API_KEY=your_api_key
AZURE_OPENAI_BASE_URL=your_base_url
AZURE_OPENAI_MODEL=your_model_name
```

Replace the placeholder values with your actual API configuration.

Do not commit the `.env` file or expose API credentials in source control.

---

## 9. Installation and Execution

### Prerequisites

- Python 3.10 or later.
- An OpenAI-compatible model endpoint.
- Required API credentials.
- Access to the Microsoft Agent Framework package.

### Step 1: Create a Virtual Environment

```bash
python -m venv .venv
```

### Step 2: Activate the Virtual Environment

**Windows:**

```bash
.venv\Scripts\activate
```

**Linux/macOS:**

```bash
source .venv/bin/activate
```

### Step 3: Install Dependencies

```bash
python -m pip install -r requirements.txt
```

Ensure that the installed Agent Framework version supports the workflow APIs used in the project.

### Step 4: Configure Environment Variables

Create the `.env` file and configure the API credentials as described in Section 8.

### Step 5: Prepare Input Data

Add customer return requests to `returns.json`.

### Step 6: Execute the Application

Run the following command:

```bash
python returns_workflow.py
```

The application starts processing each return request sequentially.

If a request requires manager approval, enter `approve` or `reject` in the terminal.