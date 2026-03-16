from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.services.translation_service import TranslationService


class TestTranslationService:
    @pytest.fixture
    def service(self):
        return TranslationService()

    @pytest.mark.asyncio
    async def test_detect_and_translate_english_success(self, service):
        # Mock response dari Gemini
        mock_response = MagicMock()
        mock_response.text = (
            "Language: English\nTranslation: Dimana letak perpustakaan?"
        )

        with patch.object(
            service.model, "generate_content_async", new_callable=AsyncMock
        ) as mock_gen:
            mock_gen.return_value = mock_response

            translated, lang = await service.detect_and_translate(
                "Where is the library?"
            )

            assert lang == "English"
            assert translated == "Dimana letak perpustakaan?"
            mock_gen.assert_called_once()

    @pytest.mark.asyncio
    async def test_detect_and_translate_indonesian_stays_same(self, service):
        mock_response = MagicMock()
        mock_response.text = "Language: Indonesian\nTranslation: Apa kabar?"

        with patch.object(
            service.model, "generate_content_async", new_callable=AsyncMock
        ) as mock_gen:
            mock_gen.return_value = mock_response

            translated, lang = await service.detect_and_translate("Apa kabar?")

            # Jika sudah Indo, kita ingin dia tetap konsisten atau mengembalikan teks asli
            assert lang == "Indonesian"
            assert translated == "Apa kabar?"

    @pytest.mark.asyncio
    async def test_detect_and_translate_empty_input(self, service):
        translated, lang = await service.detect_and_translate("   ")
        assert translated == ""
        assert lang == "Indonesian"

    @pytest.mark.asyncio
    async def test_detect_and_translate_fallback_on_failure(self, service):
        # Skenario A04: Insecure Design - Fallback mechanism must be robust
        with patch.object(
            service.model, "generate_content_async", side_effect=Exception("API Error")
        ):
            translated, lang = await service.detect_and_translate("English query")

            # Harus fallback ke original teks dan default language
            assert translated == "English query"
            assert lang == "Indonesian"

    @pytest.mark.asyncio
    async def test_detect_and_translate_empty_translation_response(self, service):
        # Skenario: Model mengembalikan label tapi isi translasinya kosong
        mock_response = MagicMock()
        mock_response.text = "Language: French\nTranslation: "

        with patch.object(
            service.model, "generate_content_async", new_callable=AsyncMock
        ) as mock_gen:
            mock_gen.return_value = mock_response

            translated, lang = await service.detect_and_translate("Bonjour")

            assert lang == "French"
            assert translated == "Bonjour"  # Fallback ke original
