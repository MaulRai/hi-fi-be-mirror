import logging

import google.generativeai as genai

from core.config import GEMINI_MODEL_NAME

logger = logging.getLogger(__name__)


class TranslationService:
    """
    Service to handle language detection and translation (Standardization).
    Addresses SCRUM-194 with TDD, SOLID, and Security (Fallback mechanism).
    """

    def __init__(self):
        # Use a deterministic config for consistent translation/detection
        self.model = genai.GenerativeModel(
            model_name=GEMINI_MODEL_NAME,
            generation_config={
                "temperature": 0.0,
                "max_output_tokens": 1024,
            },
        )

    async def detect_and_translate(self, text: str) -> tuple[str, str]:
        """
        Detects original language and translates to Indonesian.
        Returns: (translated_text, language_name)

        Security (A04: Insecure Design): Implements a robust fallback to Indonesian
        if translation fails or is not required.
        """
        stripped_text = text.strip()
        if not stripped_text:
            return "", "Indonesian"

        # Prompt engineering to get structured output
        prompt = (
            "You are a translation assistant. "
            "Identify the language of the provided text and translate it to Indonesian. "
            "Respond ONLY with the following format:\n"
            "Language: [Detected Language Name]\n"
            "Translation: [Translated Text]\n\n"
            f"Text: {stripped_text}"
        )

        try:
            # We use the fast Gemini model
            response = await self.model.generate_content_async(prompt)
            content = response.text.strip()

            lang = "Indonesian"
            translation = stripped_text

            for line in content.split("\n"):
                if line.startswith("Language:"):
                    lang = line.replace("Language:", "").strip()
                elif line.startswith("Translation:"):
                    translation = line.replace("Translation:", "").strip()

            # If AI identifies it as Indonesian but returns nothing for translation, fallback
            if not translation:
                translation = stripped_text

            return translation, lang

        except Exception as e:
            # A09: Security Logging - Log the failure for monitoring
            logger.error(
                f"Translation/Detection failed for '{stripped_text[:50]}...': {e}"
            )
            # AC (6): Fallback Mechanism - Graceful return to original text/Indo
            return stripped_text, "Indonesian"
