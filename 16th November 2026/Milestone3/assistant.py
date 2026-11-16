import os
from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables.history import RunnableWithMessageHistory
from memory import get_history
from tools import lookup_trip, fetch_destination_weather

MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
llm = ChatOllama(model=MODEL, temperature=0.2)

prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a concise corporate travel and weather advisory assistant.
Use ONLY the supplied tool results for trip and weather facts. Never invent weather.
If forecast data is unavailable, say so clearly and provide only general non-weather advice.
Mention destination and dates. Give a short weather summary and 3-4 practical packing/travel
suggestions when forecast data exists. Treat prior conversation as context, not as a source
of new weather facts. Distinguish forecast facts from general suggestions."""),
    MessagesPlaceholder(variable_name="history"),
    ("human", "Employee question: {question}\nVerified trip record: {trip}\nVerified weather result: {weather}")
])

base_chain = prompt | llm | StrOutputParser()
conversation = RunnableWithMessageHistory(
    base_chain,
    get_history,
    input_messages_key="question",
    history_messages_key="history"
)

def answer_question(question: str, session_id: str, trip: dict) -> str:
    # Stage 1: invoke LangChain tools to obtain verified facts.
    trip_result = lookup_trip.invoke({"trip_id": int(trip["id"])})
    if trip_result.get("error"):
        raise ValueError(trip_result["error"])
    weather_result = fetch_destination_weather.invoke({
        "destination": trip_result["destination"],
        "start_date": trip_result["start_date"],
        "end_date": trip_result["end_date"]
    })
    # Stage 2: LangChain prompt + local Ollama model generates the advisory.
    return conversation.invoke(
        {"question": question, "trip": trip_result, "weather": weather_result},
        config={"configurable": {"session_id": session_id}}
    )
