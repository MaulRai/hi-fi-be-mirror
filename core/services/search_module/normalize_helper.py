from urllib.parse import urlparse

from core.services.neo4j_service import RetrievedNode


class SearchNormalizeHelper:
    @staticmethod
    def normalize_chunk_score(raw_score: float) -> float:
        if raw_score <= 0:
            return 0.0
        return raw_score / (raw_score + 1.0)

    @classmethod
    def normalize_chunk_candidates(
        cls, candidates: list[RetrievedNode]
    ) -> list[RetrievedNode]:
        normalized: list[RetrievedNode] = []
        for item in candidates:
            normalized.append(
                RetrievedNode(
                    title=item.title,
                    tautan=item.tautan,
                    snippet=item.snippet,
                    labels=item.labels,
                    score=cls.normalize_chunk_score(item.score),
                    matched_by=item.matched_by,
                )
            )
        return normalized

    @staticmethod
    def normalize_text(text: str) -> str:
        import re

        normalized = re.sub(r"[^\w\s]", " ", text.lower())
        return " ".join(normalized.split())

    @staticmethod
    def normalize_snippet(text: str, max_len: int = 240) -> str:
        compact = " ".join(text.split())
        if len(compact) <= max_len:
            return compact
        return f"{compact[:max_len].rstrip()}..."

    @staticmethod
    def normalize_labels_input(labels: list[str] | None) -> list[str] | None:
        if labels is None:
            return None

        cleaned_labels = []
        for label in labels:
            if not isinstance(label, str):
                continue
            trimmed = label.strip()
            if trimmed:
                cleaned_labels.append(trimmed)

        return cleaned_labels or None

    @staticmethod
    def normalize_matched_by_input(matched_by: str | None) -> str | None:
        normalized_matched_by = matched_by.strip().lower() if matched_by else None
        if normalized_matched_by == "keyword+vector":
            normalized_matched_by = "hybrid"
        return normalized_matched_by

    @staticmethod
    def normalize_source_input(source: str | None) -> str | None:
        if not source:
            return None

        source_candidate = source.strip().lower()
        if not source_candidate:
            return None

        parsed = urlparse(source_candidate)
        if parsed.scheme:
            return (parsed.hostname or "").lower() or None
        return source_candidate

    @classmethod
    def normalize_filter_values(
        cls,
        *,
        labels: list[str] | None,
        matched_by: str | None,
        min_score: float | None,
        has_tautan: bool | None,
        jenjang: str | None,
        source: str | None,
    ) -> dict:
        normalized_labels = cls.normalize_labels_input(labels)
        normalized_matched_by = cls.normalize_matched_by_input(matched_by)
        normalized_jenjang = jenjang.strip().lower() if jenjang else None
        normalized_source = cls.normalize_source_input(source)

        return {
            "labels": normalized_labels,
            "matched_by": normalized_matched_by,
            "min_score": min_score,
            "has_tautan": has_tautan,
            "jenjang": normalized_jenjang,
            "source": normalized_source,
        }
