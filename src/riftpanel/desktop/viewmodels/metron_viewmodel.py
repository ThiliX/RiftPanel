"""Metron: the user's token, looking a comic up, and suggestions the user approves."""

from __future__ import annotations

import logging
import threading
from dataclasses import replace

from PySide6.QtCore import Property, QObject, Signal, Slot

from ...core.application.services.library_service import LibraryService
from ...core.application.services.metron_service import MetronService
from ...core.domain.credits import from_text, to_text
from ...core.domain.exceptions import RiftPanelError
from ...core.domain.metadata import suggest_details
from ...core.domain.metron import ATTRIBUTION, Candidate, IssueFacts
from ...core.domain.network import InternetOffError, RequestCancelledError
from ...core.infrastructure.cache.credits_store import CreditsStore
from ...core.infrastructure.secrets.secret_store import SecretStore
from .library_viewmodel import LibraryViewModel
from .settings_viewmodel import SettingsViewModel

log = logging.getLogger(__name__)
TOKEN = "metron"


class MetronViewModel(QObject):
    changed = Signal()
    _done = Signal(int, object, object)  # job, result, error: worker thread -> UI thread

    def __init__(self, service: MetronService, secrets: SecretStore, settings: SettingsViewModel,
                 library: LibraryService, shelf: LibraryViewModel, credits: CreditsStore, links: CreditsStore,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._service, self._secrets, self._settings = service, secrets, settings
        self._library, self._shelf, self._credits, self._links = library, shelf, credits, links
        self._has_token = secrets.has(TOKEN)
        self._token_note = ""
        self._state = "idle"  # idle, searching, results, loading, suggest
        self._error = ""
        self._job = 0
        self._comic_id = 0
        self._found: list[Candidate] = []
        self._facts: IssueFacts | None = None
        self._rows: list[dict] = []
        self._form = {"series": "", "number": "", "year": ""}
        self._stop = threading.Event()
        self._done.connect(self._on_done)

    # -- background work ----------------------------------------------------------
    def _run(self, kind: str, work) -> None:
        self._job += 1
        job, self._error = self._job, ""
        self.changed.emit()

        def body() -> None:
            result, error = None, None
            try:
                result = work()
            except (InternetOffError, RequestCancelledError) as problem:
                error = problem if isinstance(problem, InternetOffError) else None
                if error is None:
                    return
            except Exception as problem:
                if not isinstance(problem, RiftPanelError):
                    log.exception("Metron failed")
                error = problem
            try:
                if not self._stop.is_set():
                    self._done.emit(job, (kind, result), error)
            except RuntimeError:
                pass

        threading.Thread(target=body, name="metron", daemon=True).start()

    @Slot(int, object, object)
    def _on_done(self, job: int, outcome, error) -> None:
        if job != self._job:
            return
        kind, result = outcome
        if error is not None:
            self._error = str(error) if isinstance(error, RiftPanelError) else "Something went wrong. Please try again."
            if kind == "token":
                self._token_note = self._error
            self._state = {"search": "idle", "issue": "results"}.get(kind, self._state)
        elif kind == "token":
            self._token_note = "Metron accepted your token."
        elif kind == "search":
            self._found = result
            self._state = "results"
            if not result:
                self._error = "Metron found nothing. Try a shorter series name, or leave out the year."
        elif kind == "issue":
            self._facts = result
            self._rows = self._compare(result)
            self._state = "suggest"
        self.changed.emit()

    # -- the token ----------------------------------------------------------------
    @Slot(str)
    def saveToken(self, token: str) -> None:  # noqa: N802
        token = token.strip()
        if not token or len(token) > 400 or any(c.isspace() for c in token):
            self._token_note = "That doesn't look like a Metron token."
            self.changed.emit()
            return
        try:
            self._secrets.put(TOKEN, token)
        except RiftPanelError as error:
            self._token_note = str(error)
            self.changed.emit()
            return
        self._has_token = True
        self._token_note = "Saved. Checking it with Metron…" if self._settings.value("internet_enabled") else "Saved."
        self.changed.emit()
        if self._settings.value("internet_enabled"):
            self._run("token", lambda: self._service.check(token, self._stop.is_set))

    @Slot()
    def testToken(self) -> None:  # noqa: N802
        token = self._secrets.get(TOKEN)
        if token:
            self._token_note = "Checking…"
            self._run("token", lambda: self._service.check(token, self._stop.is_set))

    @Slot()
    def removeToken(self) -> None:  # noqa: N802
        try:
            self._secrets.remove(TOKEN)
        except RiftPanelError as error:
            self._token_note = str(error)
        else:
            self._has_token, self._token_note = False, "Removed from this PC."
        self.changed.emit()

    # -- looking a comic up ----------------------------------------------------------
    @Slot(int)
    def begin(self, comic_id: int) -> None:
        """Get ready to look up a comic: fill the search with what is known."""
        self._job += 1
        self._comic_id, self._found, self._facts, self._rows, self._error = comic_id, [], None, [], ""
        self._state = "idle"
        try:
            details = self._library.get(comic_id).details
        except RiftPanelError:
            details = None
        if details is not None:
            guess = suggest_details(details.title)
            self._form = {"series": details.series or guess.series or details.title,
                          "number": details.issue_number or guess.issue_number, "year": ""}
        self.changed.emit()

    @Slot(str, str, str)
    def search(self, series: str, number: str, year: str) -> None:
        self._form = {"series": series, "number": number, "year": year}
        self._state = "searching"
        self._run("search", lambda: self._service.search(series, number, year, self._stop.is_set))

    @Slot(int)
    def pick(self, issue_id: int) -> None:
        self._state = "loading"
        self._run("issue", lambda: self._service.issue(issue_id, self._stop.is_set))

    @Slot()
    def back(self) -> None:
        self._job += 1
        self._state = "results" if self._found else "idle"
        self._error = ""
        self.changed.emit()

    def _compare(self, facts: IssueFacts) -> list[dict]:
        comic = self._library.get(self._comic_id)
        d = comic.details
        own_credits = self._credits.get(comic) or ""
        new_credits = to_text(facts.credits)
        proposed = [
            ("title", "Title", d.title, facts.title),
            ("series", "Series", d.series, facts.series),
            ("issue", "Issue", d.issue_number, facts.number),
            ("volume", "Volume", d.volume, str(facts.volume) if facts.volume else ""),
            ("description", "Description", d.description, facts.description),
            ("credits", "Credits", own_credits, new_credits),
        ]
        return [
            # Fill what is empty; changing what the user has needs their tick.
            {"key": key, "label": label, "current": now, "proposed": new, "chosen": not now.strip()}
            for key, label, now, new in proposed if new and new.strip() != now.strip()
        ]

    @Slot(str)
    def toggle(self, key: str) -> None:
        for row in self._rows:
            if row["key"] == key:
                row["chosen"] = not row["chosen"]
        self.changed.emit()

    @Slot()
    def apply(self) -> None:
        facts, chosen = self._facts, {r["key"]: r["proposed"] for r in self._rows if r["chosen"]}
        if facts is None:
            return
        try:
            comic = self._library.get(self._comic_id)
            fields = {"title": "title", "series": "series", "issue": "issue_number", "volume": "volume",
                      "description": "description"}
            details = replace(comic.details, **{fields[k]: v for k, v in chosen.items() if k in fields})
            if details != comic.details:
                self._library.update(self._comic_id, replace(comic, details=details))
            if "credits" in chosen:
                self._credits.put(comic, to_text(from_text(chosen["credits"])))
            self._links.put(comic, str(facts.id))
        except RiftPanelError as error:
            self._error = str(error)
            self.changed.emit()
            return
        self._state = "applied"
        self.changed.emit()
        self._shelf.refresh()

    def shutdown(self) -> None:
        self._stop.set()

    def _results(self) -> list[dict]:
        return [{"id": c.id, "label": c.label, "date": c.cover_date} for c in self._found]

    def _suggestion(self) -> dict:
        f = self._facts
        if f is None:
            return {}
        return {"label": f.title, "publisher": f.publisher, "date": f.cover_date, "link": f.link,
                "stories": ", ".join(f.stories[:3])}

    hasToken = Property(bool, lambda self: self._has_token, notify=changed)
    tokenNote = Property(str, lambda self: self._token_note, notify=changed)
    state = Property(str, lambda self: self._state, notify=changed)
    error = Property(str, lambda self: self._error, notify=changed)
    form = Property("QVariantMap", lambda self: dict(self._form), notify=changed)
    results = Property("QVariantList", _results, notify=changed)
    suggestion = Property("QVariantMap", _suggestion, notify=changed)
    rows = Property("QVariantList", lambda self: [dict(r) for r in self._rows], notify=changed)
    attribution = Property(str, lambda self: ATTRIBUTION, constant=True)
