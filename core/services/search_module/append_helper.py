from core.schemas.search import RelatedPage


class SearchAppendHelper:
    def __init__(self, *, jenjang_order: list[str]) -> None:
        self._jenjang_order = jenjang_order

    @staticmethod
    def push_reserved_jurusan_result(
        results: list[RelatedPage],
        used_urls: set[str],
        jenjang_key: str,
        major_key: str,
        url: str,
        score: float,
    ) -> None:
        if not url or url in used_urls:
            return

        used_urls.add(url)
        results.append(
            RelatedPage(
                title=f"{jenjang_key.title()} {major_key.title()}",
                tautan=url,
                score=min(round(score, 4), 1.0),
                labels=["ReservedIntent", "Jurusan", jenjang_key.title()],
                snippet=f"Halaman resmi program studi {jenjang_key.title()} {major_key.title()}.",
                matched_by="reserved",
            )
        )

    def append_major_reserved_results(
        self,
        *,
        jurusan: dict,
        matched_majors: list[str],
        matched_jenjang: list[str],
        results: list[RelatedPage],
        used_urls: set[str],
    ) -> None:
        jenjang_targets = matched_jenjang or self._jenjang_order
        for major in matched_majors:
            for idx, jenjang in enumerate(jenjang_targets):
                major_map = jurusan.get(jenjang, {})
                if not isinstance(major_map, dict):
                    continue
                url = major_map.get(major, "")
                self.push_reserved_jurusan_result(
                    results=results,
                    used_urls=used_urls,
                    jenjang_key=jenjang,
                    major_key=major,
                    url=url,
                    score=2.0 - (idx * 0.01),
                )

    def append_jenjang_reserved_results(
        self,
        *,
        jurusan: dict,
        matched_jenjang: list[str],
        results: list[RelatedPage],
        used_urls: set[str],
    ) -> None:
        for jenjang in matched_jenjang:
            major_map = jurusan.get(jenjang, {})
            if not isinstance(major_map, dict):
                continue
            score = 1.98
            for major, url in major_map.items():
                if isinstance(major, str) and isinstance(url, str):
                    self.push_reserved_jurusan_result(
                        results=results,
                        used_urls=used_urls,
                        jenjang_key=jenjang,
                        major_key=major,
                        url=url,
                        score=score,
                    )
                    score -= 0.001
