import os

import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-3.1-flash-lite-preview")
RAG_CHAT_MIN_SCORE = float(os.getenv("RAG_CHAT_MIN_SCORE", "0.7"))
RAG_CHAT_MAX_CONTEXT_CHARS = int(os.getenv("RAG_CHAT_MAX_CONTEXT_CHARS", "4000"))

if not GEMINI_API_KEY:
    print("WARNING: GEMINI_API_KEY tidak ditemukan di environment!")
else:
    genai.configure(api_key=GEMINI_API_KEY)
