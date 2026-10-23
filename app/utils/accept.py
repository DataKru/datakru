"""HTTP Accept header helpers."""


def client_wants_html(accept: str | None) -> bool:
    """
    True when the client prefers HTML (typical browser navigation).

    Monitors and curl default to */* — we keep JSON for those.
    """
    if not accept:
        return False
    for part in accept.split(","):
        mime = part.split(";")[0].strip().lower()
        if mime in ("*/*", "application/json"):
            return False
        if mime == "text/html":
            return True
    return False
