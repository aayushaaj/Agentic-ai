"""chat_id -> {owner, session_id}, kept on disk so chats survive an app reload."""
import json
import threading
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / ".sessions.json"
_lock = threading.Lock()


def _load() -> dict:
    try:
        return json.loads(PATH.read_text())
    except (FileNotFoundError, ValueError):
        return {}


def owner_ok(chat_id: str, user: str) -> bool:
    """A new chat belongs to whoever asks first; after that only its owner may continue it."""
    chat = _load().get(chat_id)
    return chat is None or chat.get("owner") == user


def claim(chat_id: str, user: str) -> bool:
    """Make user the owner of a new chat; return False if the chat already belongs to someone else."""
    with _lock:
        data = _load()
        chat = data.get(chat_id)
        if chat is None:
            data[chat_id] = {"owner": user, "session_id": None}
            PATH.write_text(json.dumps(data, indent=1))
            return True
        return chat.get("owner") == user


def get_session(chat_id: str) -> str | None:
    return (_load().get(chat_id) or {}).get("session_id")


def save(chat_id: str, user: str, session_id: str) -> None:
    with _lock:
        data = _load()
        owner = (data.get(chat_id) or {}).get("owner", user)
        data[chat_id] = {"owner": owner, "session_id": session_id}
        PATH.write_text(json.dumps(data, indent=1))
