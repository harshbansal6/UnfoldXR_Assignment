"""FastAPI entrypoint for the field-service chat agent."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .agent import ChatAgent
from .knowledge import KnowledgeBase
from .store import WorkOrderStore

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "backend" / "data"
load_dotenv(ROOT / ".env")

KNOWLEDGE_PATH = Path(
    os.getenv("KNOWLEDGE_PATH", str(DATA_DIR / "knowledge.md"))
)
WORK_ORDERS_PATH = Path(
    os.getenv("WORK_ORDERS_PATH", str(DATA_DIR / "work_orders.json"))
)

store = WorkOrderStore.from_file(WORK_ORDERS_PATH)
knowledge = KnowledgeBase(KNOWLEDGE_PATH)

try:
    agent = ChatAgent(store, knowledge)
except RuntimeError:
    agent = None  # type: ignore[assignment]

app = FastAPI(title="Field-Service Assistant", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    sessionId: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)


class ChatResponse(BaseModel):
    reply: str


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "gemini_configured": agent is not None,
        "current_user": store.current_user,
    }


@app.post("/api/chat", response_model=ChatResponse)
def chat(body: ChatRequest) -> ChatResponse:
    if agent is None:
        raise HTTPException(
            status_code=503,
            detail="GEMINI_API_KEY is not configured. Set it in .env and restart.",
        )
    try:
        reply = agent.handle_turn(body.sessionId, body.message.strip())
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return ChatResponse(reply=reply)
