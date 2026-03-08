import os

import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-3.1-flash-lite-preview")

if not GEMINI_API_KEY:
    print("WARNING: GEMINI_API_KEY tidak ditemukan di environment!")
else:
    genai.configure(api_key=GEMINI_API_KEY)
