import re


class SearchNumericHelper:
    @staticmethod
    def extract_numeric_tokens(text_norm: str) -> set[str]:
        return set(re.findall(r"\b\d+\b", text_norm))

    @staticmethod
    def extract_numeric_phrases(
        text_norm: str, numeric_context_terms: set[str]
    ) -> set[str]:
        patterns = [rf"\b{term}\s+(\d+)\b" for term in numeric_context_terms]
        phrases: set[str] = set()
        for pattern in patterns:
            for match in re.finditer(pattern, text_norm):
                phrases.add(match.group(0))
        return phrases
