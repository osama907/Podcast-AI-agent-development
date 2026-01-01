# pdf_to_faiss_persona.py
import os
import re
import json
from typing import List, Optional

from dotenv import load_dotenv
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_community.vectorstores import FAISS
from langchain_community.document_loaders import PyPDFLoader
from langchain.schema import SystemMessage

# =========================
# ENV & GLOBAL CONFIG
# =========================
load_dotenv()

PDF_FOLDER = os.getenv(
    "PDF_FOLDER",
    r"C:\Users\PMYLS\Desktop\Gen-AI\Medical-Agent\podcost\podcast_transcripts"
)
DB_BASE_PATH = os.getenv("DB_BASE_PATH", "podcast_faiss")
PERSONA_PROFILE_FOLDER = os.getenv("PERSONA_PROFILE_FOLDER", "persona_profiles")
os.makedirs(PERSONA_PROFILE_FOLDER, exist_ok=True)

embeddings = OpenAIEmbeddings()
llm = ChatOpenAI(model=os.getenv("LLM_MODEL", "gpt-4o-mini"), temperature=0)


# =========================
# HELPERS
# =========================
def sanitize_folder_name(name: str) -> str:
    sanitized = re.sub(r'[<>:"/\\|?*]', "", name)
    sanitized = re.sub(r"\s+", "_", sanitized).strip("_")
    return sanitized or "unknown"


def save_json(path: str, data: dict):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# =========================
# PERSONA EXTRACTION
# =========================
def extract_persona_profile(transcript_text: str) -> dict:
    prompt = f"""
You are a podcast analyst. Given the transcript below, extract:

- Podcast name
- Host style
- Common themes
- Signature questions
- Guest archetypes

Return exact JSON:

{{
  "podcast_name": "...",
  "host_style": "...",
  "common_themes": [...],
  "signature_questions": [...],
  "guest_archetypes": [...]
}}

Transcript:
{transcript_text[:2000]}
"""
    response = llm.invoke([SystemMessage(content=prompt)])
    try:
        return json.loads(response.content)
    except Exception:
        return {"raw_output": response.content}


# =========================
# FAISS STORE HELPERS
# =========================
def faiss_path_for_podcast(safe_id: str) -> str:
    return f"{DB_BASE_PATH}_{safe_id}"


def build_and_save_faiss_for_pdf(pdf_path: str, safe_id: str) -> int:
    """Load a PDF, attach podcast_name metadata, embed & save a FAISS index."""
    loader = PyPDFLoader(pdf_path)
    docs = loader.load()
    for d in docs:
        d.metadata["podcast_name"] = safe_id
        d.metadata["source"] = pdf_path

    vectorstore = FAISS.from_documents(docs, embeddings)
    save_path = faiss_path_for_podcast(safe_id)
    vectorstore.save_local(save_path)
    return len(docs)


# =========================
# PIPELINE (LOAD + FAISS + PERSONA)
# =========================
def process_all_podcasts(pdf_folder: Optional[str] = None):
    folder = pdf_folder or PDF_FOLDER
    for filename in os.listdir(folder):
        if not filename.lower().endswith(".pdf"):
            continue

        pdf_path = os.path.join(folder, filename)
        default_id = os.path.splitext(filename)[0]

        # Load transcript
        docs = PyPDFLoader(pdf_path).load()
        full_text = "\n\n".join([d.page_content for d in docs])

        # Extract persona
        persona_profile = extract_persona_profile(full_text)
        podcast_name = persona_profile.get("podcast_name") or default_id
        safe_id = sanitize_folder_name(podcast_name)

        # Save persona JSON
        persona_json_path = os.path.join(PERSONA_PROFILE_FOLDER, f"{safe_id}.json")
        save_json(persona_json_path, persona_profile)
        print(f"[persona] {podcast_name} -> {persona_json_path}")

        # Build FAISS
        n_chunks = build_and_save_faiss_for_pdf(pdf_path, safe_id)
        print(f"[faiss] Built index for '{safe_id}' with {n_chunks} chunks")


if __name__ == "__main__":
    process_all_podcasts()
