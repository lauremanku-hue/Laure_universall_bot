"""Support des groupes : le bot ne repond que si on lui parle."""

GROUP_TYPES = ("group", "supergroup")


def group_command_text(text: str, chat_type: str, bot_username: str | None) -> str | None:
    """Texte a traiter, ou None pour ignorer le message.

    - En prive : tout passe.
    - En groupe : uniquement les commandes (`/...`) et les mentions
      (`@nomdubot comment ca marche ?`), afin de ne pas polluer le groupe.
    """
    if chat_type not in GROUP_TYPES:
        return text
    stripped = (text or "").strip()
    mentioned = bool(bot_username and f"@{bot_username}" in stripped)
    if mentioned:
        stripped = stripped.replace(f"@{bot_username}", " ").strip()
        return stripped or None
    if stripped.startswith("/"):
        return stripped
    return None
