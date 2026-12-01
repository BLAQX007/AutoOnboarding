#### AutoOnboard — Zero-Touch IAM Provisioning & Security Offboarding Engine

A lightweight Identity & Access Management (IAM) and Role-Based Access Control (RBAC) automation tool built for IT Help Desk and Service Desk operations. 

*(Save your dashboard screenshot as screenshot.png in this folder so GitHub displays it here automatically.)* 

#### What Problem It Solves

Manual employee onboarding and offboarding is one of the highest-volume bottlenecks for Tier-1 IT support—and missed offboarding steps leave behind orphaned accounts and major security risks. **AutoOnboard** automates user provisioning from declarative department profiles, prevents duplicate accounts through idempotency, and enforces a strict one-click offboarding checklist. 

#### Key Features

* **Declarative RBAC (roles.yaml):** Maps departments (Engineering, Sales, Finance, IT Support) to Active Directory Organizational Units (OUs), security groups, and SaaS licenses without hardcoding rules.
* **Idempotent Provisioning:** Submitting an existing employee safely re-syncs their department groups and active status without crashing or resetting active credentials.
* **One-Click Security Offboarding:** Disables the account, moves it to OU=Disabled_Users, strips all security groups and licenses, invalidates sessions, and logs an immutable audit event.
* **Ticket-Ready Summaries:** Automatically generates copy-pasteable resolution checklists for Jira, ServiceNow, or Zendesk tickets.
* **REST API + Admin Web Console:** Includes a dark-mode IT Operations UI (/) and JSON webhook endpoints (/api/onboard, /api/offboard/{username}) with interactive OpenAPI docs (/docs).

#### Project Structure

Show Code

Hide Code

Download diagram SVG

ASCII

AutoOnboarding/
├── app.py              # FastAPI web console & REST JSON webhook endpoints
├── engine.py           # Idempotent provisioning, password generator & offboarding logic
├── database.py         # SQLite persistence & immutable security audit log
├── roles.yaml          # Declarative department-to-RBAC access matrix
├── requirements.txt    # Python dependencies
└── screenshot.png      # Admin console preview

Use code with caution.

Copy code text to clipboard.

#### Tech Stack

* **Backend:** Python 3.12, FastAPI, Uvicorn
* **Database:** SQLite3
* **Configuration:** PyYAML

#### Quick Start

bash

git clone https://github.com/YOUR_USERNAME/autoonboard.git
cd autoonboard
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload

Use code with caution.

Copy code text to clipboard.

* **Admin Console:** Open http://127.0.0.1:8000
* **API Docs (Swagger UI):** Open http://127.0.0.1:8000/docs