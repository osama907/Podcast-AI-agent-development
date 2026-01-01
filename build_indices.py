# build_indices.py
from utils import process_all_podcasts, PERSONA_PROFILE_FOLDER, PDF_FOLDER

if __name__ == "__main__":
    print(f">>> Building from PDFs in: {PDF_FOLDER}")
    print(f">>> Saving personas to:   {PERSONA_PROFILE_FOLDER}")
    _ = process_all_podcasts()
    print(">>> Done building personas and FAISS indices.")
