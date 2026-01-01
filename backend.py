import os
import feedparser
import yt_dlp
import json
from datetime import datetime
from typing import List
from fastapi import FastAPI, Query
from pydantic import BaseModel
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import OpenAIEmbeddings
from langchain_core.messages import SystemMessage
from langchain_openai import ChatOpenAI
import assemblyai as aai
from dotenv import load_dotenv

load_dotenv()

# ================== CONFIG ==================


aai.settings.api_key = ""

FAISS_DB_PATH = "podcast_faiss"
PERSONA_JSON_PATH = "persona.json"

# Initialize FastAPI
app = FastAPI()

# Initialize LLM
llm = ChatOpenAI(model="gpt-4o", temperature=0)

# ================== PERSONA HANDLER ==================
class Persona:
    def __init__(self, name, description):
        self.name = name
        self.description = description

    def respond(self, question: str) -> str:
        prompt = f"You are {self.name}. {self.description}\nQuestion: {question}"
        resp = llm.invoke([SystemMessage(content=prompt)])
        return resp.content

class PersonaManager:
    def __init__(self):
        self.personas = []

    def add_persona(self, persona: Persona):
        self.personas.append(persona)

    def multi_persona_debate(self, question: str) -> dict:
        responses = {}
        for persona in self.personas:
            responses[persona.name] = persona.respond(question)

        synthesis_prompt = (
            "You are an expert summarizer. Here are multiple answers to a question. "
            "Summarize the best insights:\n\n" +
            "\n\n".join([f"{name} says:\n{resp}" for name, resp in responses.items()])
        )
        synthesis = llm.invoke([SystemMessage(content=synthesis_prompt)])
        return {
            "summary": synthesis.content,
            "individual_responses": responses,
        }

# Save persona JSON
def save_personas_to_json(persona_manager: PersonaManager):
    personas_data = [
        {"name": p.name, "description": p.description}
        for p in persona_manager.personas
    ]
    with open(PERSONA_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(personas_data, f, indent=4)

# ================== PODCAST HANDLER ==================
class EpisodeMetadata(BaseModel):
    podcast_title: str
    episode_number: int
    published_date: str
    episode_title: str
    transcript: str

def download_audio_from_rss(rss_url: str) -> List[EpisodeMetadata]:
    feed = feedparser.parse(rss_url)
    podcast_title = feed.feed.get("title", "Unknown Podcast")

    episodes = []
    for idx, entry in enumerate(feed.entries[:20], start=1):
        episode_title = entry.get("title", f"Episode {idx}")
        published_date = entry.get("published", "")
        audio_url = None
        for link in entry.get("links", []):
            if link.get("type", "").startswith("audio"):
                audio_url = link.get("href")
                break

        if not audio_url:
            continue

        output_path = f"episode_{idx}.mp3"
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": output_path,
            "quiet": True
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([audio_url])

        transcript_text = transcribe_audio(output_path)

        episodes.append(EpisodeMetadata(
            podcast_title=podcast_title,
            episode_number=idx,
            published_date=published_date,
            episode_title=episode_title,
            transcript=transcript_text
        ))

    return episodes

# ================== TRANSCRIPTION ==================
def transcribe_audio(file_path: str) -> str:
    transcriber = aai.Transcriber()
    transcript = transcriber.transcribe(file_path)
    return transcript.text if transcript.status == aai.TranscriptStatus.completed else ""

# ================== FAISS STORAGE ==================
def store_in_faiss(episodes: List[EpisodeMetadata]):
    embeddings = OpenAIEmbeddings()
    texts = []
    metadata = []

    for ep in episodes:
        texts.append(ep.transcript)
        metadata.append({
            "podcast_title": ep.podcast_title,
            "episode_number": ep.episode_number,
            "published_date": ep.published_date,
            "episode_title": ep.episode_title
        })

    if os.path.exists(FAISS_DB_PATH):
        db = FAISS.load_local(FAISS_DB_PATH, embeddings, allow_dangerous_deserialization=True)
        db.add_texts(texts, metadata)
    else:
        db = FAISS.from_texts(texts, embeddings, metadatas=metadata)
    db.save_local(FAISS_DB_PATH)

# ================== FASTAPI ROUTES ==================
@app.post("/process_rss")
def process_rss_feed(rss_url: str = Query(..., description="RSS feed URL")):
    episodes = download_audio_from_rss(rss_url)
    store_in_faiss(episodes)

    persona_manager = PersonaManager()
    persona_manager.add_persona(Persona("Expert Analyst", "Provides deep analytical insights"))
    persona_manager.add_persona(Persona("Concise Summarizer", "Gives short, clear summaries"))
    save_personas_to_json(persona_manager)

    return {"message": f"Processed {len(episodes)} episodes and stored in FAISS."}

@app.get("/ask")
def ask_question(question: str):
    persona_manager = PersonaManager()
    if os.path.exists(PERSONA_JSON_PATH):
        with open(PERSONA_JSON_PATH, "r", encoding="utf-8") as f:
            persona_data = json.load(f)
            for p in persona_data:
                persona_manager.add_persona(Persona(p["name"], p["description"]))
    return persona_manager.multi_persona_debate(question)
