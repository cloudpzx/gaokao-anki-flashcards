"""Minimal zero-dependency HTTP client for AnkiConnect (default http://127.0.0.1:8765)."""

import base64
import json
import os
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional


DEFAULT_URL = os.environ.get('ANKICONNECT_URL', 'http://127.0.0.1:8765')


class AnkiConnectError(RuntimeError):
    """Raised when AnkiConnect returns an API error or is unreachable."""


class AnkiConnectClient:
    """Thin wrapper over AnkiConnect JSON-RPC v6 HTTP API."""

    def __init__(self, url: str = DEFAULT_URL, timeout: int = 15):
        self.url = url.rstrip('/')
        self.timeout = timeout

    def invoke(self, action: str, **params: Any) -> Any:
        payload = json.dumps({'action': action, 'version': 6, 'params': params}).encode('utf-8')
        req = urllib.request.Request(
            self.url,
            data=payload,
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode('utf-8'))
        except urllib.error.URLError as exc:
            raise AnkiConnectError(
                f"Cannot reach AnkiConnect at {self.url}. Ensure Desktop Anki is running "
                f"with AnkiConnect add-on (2055492159) enabled. Details: {exc}"
            ) from exc

        if not isinstance(data, dict) or 'error' not in data or 'result' not in data:
            raise AnkiConnectError(f"Unexpected AnkiConnect response for {action}: {data}")
        if data['error'] is not None:
            raise AnkiConnectError(f"AnkiConnect {action} error: {data['error']}")
        return data['result']

    def ping(self) -> int:
        return int(self.invoke('version'))

    def deck_names(self) -> List[str]:
        return self.invoke('deckNames')

    def create_deck(self, deck: str) -> int:
        return self.invoke('createDeck', deck=deck)

    def model_names(self) -> List[str]:
        return self.invoke('modelNames')

    def create_model(
        self,
        model_name: str,
        fields: List[str],
        css: str,
        templates: List[Dict[str, str]],
        is_cloze: bool = False,
    ) -> dict:
        return self.invoke(
            'createModel',
            modelName=model_name,
            inOrderFields=fields,
            css=css,
            isCloze=is_cloze,
            cardTemplates=templates,
        )

    def find_cards(self, query: str) -> List[int]:
        return self.invoke('findCards', query=query)

    def cards_info(self, card_ids: List[int]) -> List[dict]:
        if not card_ids:
            return []
        results: List[dict] = []
        for i in range(0, len(card_ids), 200):
            results.extend(self.invoke('cardsInfo', cards=card_ids[i:i + 200]))
        return results

    def find_notes(self, query: str) -> List[int]:
        return self.invoke('findNotes', query=query)

    def notes_info(self, note_ids: List[int]) -> List[dict]:
        if not note_ids:
            return []
        results: List[dict] = []
        for i in range(0, len(note_ids), 200):
            results.extend(self.invoke('notesInfo', notes=note_ids[i:i + 200]))
        return results

    def store_media_file(self, filename: str, file_path: str) -> str:
        with open(file_path, 'rb') as f:
            b64 = base64.b64encode(f.read()).decode('ascii')
        return self.invoke('storeMediaFile', filename=filename, data=b64)

    def add_notes(self, notes: List[dict]) -> List[Optional[int]]:
        if not notes:
            return []
        return self.invoke('addNotes', notes=notes)

    def suspend(self, card_ids: List[int]) -> bool:
        if not card_ids:
            return True
        return bool(self.invoke('suspend', cards=card_ids))

    def unsuspend(self, card_ids: List[int]) -> bool:
        if not card_ids:
            return True
        return bool(self.invoke('unsuspend', cards=card_ids))

    def add_tags(self, note_ids: List[int], tags: str) -> None:
        if not note_ids:
            return
        self.invoke('addTags', notes=note_ids, tags=tags)

    def update_note_fields(self, note_id: int, fields: Dict[str, str]) -> None:
        self.invoke('updateNoteFields', note={'id': note_id, 'fields': fields})

    def gui_browse(self, query: str) -> List[int]:
        return self.invoke('guiBrowse', query=query)
