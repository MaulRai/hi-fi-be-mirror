class SearchGetHelper:
    def __init__(
        self,
        *,
        common_aliases: dict,
        jenjang_order: list[str],
        contains_phrase_or_typo,
        normalize_text,
    ) -> None:
        self._common_aliases = common_aliases
        self._jenjang_order = jenjang_order
        self._contains_phrase_or_typo = contains_phrase_or_typo
        self._normalize_text = normalize_text

    def get_aliases_for_major(self, major: str) -> list[str]:
        aliases_raw = self._common_aliases.get(major, [])
        aliases = [major]
        if isinstance(aliases_raw, list):
            aliases.extend(a for a in aliases_raw if isinstance(a, str) and a.strip())
        elif isinstance(aliases_raw, str) and aliases_raw.strip():
            aliases.append(aliases_raw)
        return aliases

    def get_matched_jenjang(self, query_norm: str) -> list[str]:
        return [
            jenjang
            for jenjang in self._jenjang_order
            if self._contains_phrase_or_typo(query_norm, jenjang)
        ]

    def get_matched_majors(self, query_norm: str, jurusan: dict) -> list[str]:
        matched_majors: list[str] = []
        majors_seen: set[str] = set()

        for jenjang_map in jurusan.values():
            if not isinstance(jenjang_map, dict):
                continue
            for major in jenjang_map.keys():
                if not isinstance(major, str) or major in majors_seen:
                    continue
                aliases = self.get_aliases_for_major(major)
                aliases_norm = [self._normalize_text(alias) for alias in aliases]
                if any(
                    self._contains_phrase_or_typo(query_norm, alias_norm)
                    for alias_norm in aliases_norm
                ):
                    matched_majors.append(major)
                    majors_seen.add(major)

        return matched_majors
