# Field-Service Assistant Chat Agent

Chat assistant for field technicians. Answers from `backend/data/knowledge.md`
(attached as inline file data to Gemini) and takes actions on work orders via tool calls.
Business rules (ownership, status flow, tool allowlist) are enforced in code.

## Prerequisites

- Docker + Docker Compose **or** Python 3.10+ and Node 18+
- A [Gemini API key](https://aistudio.google.com/apikey)

## Setup

```bash
cp .env.example .env
# edit .env and set GEMINI_API_KEY=...
```

Do **not** commit `.env` or your API key.

## Run (one command)

### Docker

```bash
docker compose up --build
```

- UI: http://localhost:5173  
- API: http://localhost:8000  

### Local (no Docker)

```bash
chmod +x start.sh
./start.sh
```

Same URLs as above.

## Example prompts

| Prompt | Expected |
|--------|----------|
| How do I reset a CU unit? | Answer from knowledge §1 |
| What’s the thermostat portal password? | Not in the knowledge base |
| Show me WO-001 | Returns Ravi’s work order |
| Update WO-004 to Completed | Refused (not owned + illegal jump) |
| Update WO-002 to In Progress | Succeeds |
| Mark it complete | Refused (next step is On Hold, not Completed) |
| Escalate WO-006 — exposed wiring hazard | Succeeds |

## Project layout

```
backend/app/                   FastAPI + Gemini agent + tools/rules/store
backend/data/knowledge.md      Allowed knowledge (inline file to Gemini)
backend/data/work_orders.json  Current user and work-order seed data
frontend/                      Minimal Vite + React chat UI
DECISIONS.md                   Design choices for the take-home
```

## API

- `GET /api/health`
- `POST /api/chat` `{ "sessionId": "...", "message": "..." }` → `{ "reply": "..." }`

## Current user

Seeded from `backend/data/work_orders.json`: **Ravi Kumar** (`tech-ravi`). Only
work orders assigned to him can be read or mutated.
