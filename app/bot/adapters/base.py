from dataclasses import dataclass, field


@dataclass
class IncomingMessage:
    """Message entrant normalisé, quelle que soit la plateforme."""

    platform: str
    platform_user_id: str
    display_name: str | None = None
    text: str = ""
    raw: dict = field(default_factory=dict)


class BaseAdapter:
    """Contrat commun des adaptateurs de plateforme."""

    platform_name = "base"

    def send_text(self, platform_user_id: str, text: str) -> bool:
        raise NotImplementedError

    def send_file(self, platform_user_id: str, file_path: str, caption: str = "") -> bool:
        raise NotImplementedError
