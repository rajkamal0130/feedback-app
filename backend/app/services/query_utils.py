"""Small SQL helpers shared by the service modules."""

LIKE_ESCAPE_CHAR = "\\"


def escape_like(value: str, escape: str = LIKE_ESCAPE_CHAR) -> str:
    """
    Escape LIKE/ILIKE wildcards (``%``, ``_``) and the escape char itself.

    Use together with ``column.ilike(pattern, escape=LIKE_ESCAPE_CHAR)``.

    Args:
        value: Raw user search term
        escape: Escape character (must match the ``escape=`` passed to LIKE)

    Returns:
        The term with wildcards neutralised.
    """
    return value.replace(escape, escape * 2).replace("%", f"{escape}%").replace("_", f"{escape}_")
