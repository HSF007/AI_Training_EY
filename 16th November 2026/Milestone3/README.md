# AI-Powered Travel & Weather Advisory

A implementation using FastAPI, SQLite, Redis, LangChain, Ollama and Open-Meteo.

## Architecture

1. FastAPI validates and exposes trip/chat endpoints.
2. SQLite persists trip records.
3. LangChain tools retrieve the saved trip and live forecast.
4. A two-stage workflow passes verified tool output to a local Ollama model for the advisory.
5. `RedisChatMessageHistory` stores conversation messages per session. A separate Redis key associates a session with its trip ID so follow-ups can omit the destination/trip ID.

## Prerequisites

- Python 3.10+
- Docker installed and running
- Ollama installed and running
- Internet access for Open-Meteo

## Setup

```bash
# 1. Create and activate a virtual environment
python -m venv .venv

# Windows:
.venv\Scripts\activate

# macOS/Linux:
source .venv/bin/activate

# 2. Install packages
pip install -r requirements.txt

# 3. Pull the free local model
ollama pull qwen2.5:3b

# 4. Start Redis in another terminal
docker run -d --name redis -p 6379:6379 redis

# Check if Redis server is running successfully
docker exec redis redis-cli ping

# 5. Configure environment
cp .env.example .env
# Export variables manually, or use your preferred dotenv loader.
# Defaults work when Ollama and Redis run locally.

# 6. Start the API
uvicorn app:app --reload
```

Open Swagger UI at http://127.0.0.1:8000/docs.

## Example assessment flow

**You can also take sample data from `sample_trip.sql` file.**

Use a real upcoming trip date inside Open-Meteo's forecast horizon.

### 1. Create a trip

`POST /trips`

```json
{
  "employee_id": "EMP104",
  "destination": "Jaipur",
  "start_date": "2026-11-18",
  "end_date": "2026-11-20",
  "purpose": "Client meeting"
}
```

The response contains a `trip_id`. Replace `1` below with the returned ID.

### 2. Ask for weather advice

`POST /assistant/chat`

```json
{
  "question": "What weather should I expect for my trip?",
  "session_id": "SESSION_EMP104",
  "trip_id": 1
}
```
Use `session_id` as it is or can you any but keep it same for one conversation. 

### 3. Ask a follow-up in the same session

```json
{
  "question": "Will I need an umbrella there?",
  "session_id": "SESSION_EMP104"
}
```

The API remembers the trip ID and LangChain Redis history for this session.

### 4. Retrieve the trip

`GET /trips/1`

### 5. Test employee-based trip resolution

If no trip is already linked to the session, send `employee_id`:

```json
{
  "question": "Summarize the weather for my upcoming trip.",
  "session_id": "SESSION_EMP104",
  "employee_id": "EMP104"
}
```

## Failure handling

- Invalid or past trip dates are rejected by FastAPI.
- Unknown trip IDs return HTTP 404.
- A chat without an associated trip returns HTTP 400.
- Unknown cities, unsupported forecast dates and provider failures are passed to the model as explicit unavailable results; weather is not fabricated.
- A missing Redis/Ollama service produces a clear HTTP 503 response.

## Notes:

- Open-Meteo forecast availability is limited to its published forecast horizon. This implementation conservatively rejects trip end dates more than 15 days from today.
- Weather is fetched for the saved trip's full date range on each chat request, ensuring follow-up answers use current provider data.
- Redis session history is isolated by session ID. Use a distinct unpredictable session ID per conversation.
- The free Open-Meteo tier is subject to its usage and attribution terms. See https://open-meteo.com/.
