from datetime import date
from typing import Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from db import init_db, create_trip, get_trip, get_latest_trip
from assistant import answer_question
from memory import remember_trip_for_session, get_trip_for_session

app = FastAPI(title="AI-Powered Travel & Weather Advisory", version="1.0.0")

@app.on_event("startup")
def startup():
    init_db()

class TripCreate(BaseModel):
    employee_id: str = Field(min_length=1, max_length=80)
    destination: str = Field(min_length=2, max_length=120)
    start_date: date
    end_date: date
    purpose: str = Field(min_length=2, max_length=300)

class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    session_id: str = Field(min_length=1, max_length=120)
    trip_id: Optional[int] = None
    employee_id: Optional[str] = None

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/trips", status_code=201)
def create_trip_endpoint(payload: TripCreate):
    if payload.end_date < payload.start_date:
        raise HTTPException(422, "end_date must be on or after start_date")
    if payload.start_date < date.today():
        raise HTTPException(422, "start_date must be today or in the future")
    trip_id = create_trip(payload.model_dump())
    return {"trip_id": trip_id, "message": "Trip saved successfully"}

@app.get("/trips/{trip_id}")
def retrieve_trip_endpoint(trip_id: int):
    trip = get_trip(trip_id)
    if not trip:
        raise HTTPException(404, "Trip not found")
    return trip

@app.post("/assistant/chat")
def chat_endpoint(payload: ChatRequest):
    trip = None
    if payload.trip_id is not None:
        trip = get_trip(payload.trip_id)
        if not trip:
            raise HTTPException(404, "Trip not found")
        remember_trip_for_session(payload.session_id, trip["id"])
    else:
        remembered_id = get_trip_for_session(payload.session_id)
        if remembered_id:
            trip = get_trip(remembered_id)
        if trip is None and payload.employee_id:
            trip = get_latest_trip(payload.employee_id)
            if trip:
                remember_trip_for_session(payload.session_id, trip["id"])
    if trip is None:
        raise HTTPException(
            400,
            "No trip is associated with this session. Supply trip_id on the first chat request, "
            "or employee_id to use the employee's latest trip."
        )
    try:
        answer = answer_question(payload.question, payload.session_id, trip)
        return {"session_id": payload.session_id, "trip_id": trip["id"], "answer": answer}
    except Exception as exc:
        # Avoid returning secrets or stack traces to clients.
        raise HTTPException(503, f"Assistant service unavailable: {type(exc).__name__}") from exc
