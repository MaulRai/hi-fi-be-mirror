# ruff: noqa: E501


def safe_join(items):
    return "; ".join(str(x) for x in items if x)


def pick_tautan(*sources):
    for source in sources:
        if isinstance(source, dict):
            value = source.get("tautan")
            if value:
                return value
    return ""
