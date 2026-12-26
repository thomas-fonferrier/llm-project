"""Extraction des sessions et des tours depuis andrew_traces.db.

Deux entités :
- TurnTrace    : un message du praticien et tout ce que l'agent a fait pour y répondre.
- SessionTrace : une conversation complète, qui contient ses tours dans l'ordre.

Les ids d'exercices et de contenus éducatifs sont joints aux catalogues
`exercises` et `educational_contents`. Un id absent du catalogue donne None :
il n'existe pas dans la bibliothèque.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

# Chemin par défaut : racine du projet / data / andrew_traces.db
DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "andrew_traces.db"


def parse_json(value):
    """Lit un champ JSON stocké en texte. Retourne None si le champ est vide."""
    if value is None or value == "":
        return None
    if isinstance(value, (dict, list)):
        return value
    return json.loads(value)


def as_bool(value) -> bool:
    """Convertit un booléen SQLite (0/1) en bool Python."""
    return bool(value)


# ---------------------------------------------------------------------------
# Catalogues : exercices et contenus éducatifs
# ---------------------------------------------------------------------------


@dataclass
class Exercise:
    """Une ligne de la bibliothèque d'exercices."""

    video_id: int
    group_id: int
    title_fr: str | None
    title_en: str | None
    body_region: str | None
    category: str | None
    equipment: str | None
    is_asymmetrical: bool
    default_duration: int | None
    modes: str | None


@dataclass
class EducationalContent:
    """Une ligne du catalogue des contenus éducatifs."""

    content_id: int
    title_fr: str | None
    title_en: str | None
    zones_fr: str | None
    zones_en: str | None
    groups_fr: str | None
    groups_en: str | None


# ---------------------------------------------------------------------------
# Briques internes d'un tour : garde-fou, appel modèle, appel d'outil.
# Ce ne sont pas les deux entités demandées, seulement le détail d'un tour.
# ---------------------------------------------------------------------------


@dataclass
class GuardrailCall:
    id: int
    action: str | None  # "pass" ou "refuse"
    status: str | None
    verdict: dict | None
    input_tokens: int | None
    output_tokens: int | None
    duration_ms: int | None
    error: str | None


@dataclass
class ModelCall:
    id: int
    purpose: str | None  # "agent" ou "title"
    step: int | None
    finish_reason: str | None
    after_nudge: bool
    input_tokens: int | None
    output_tokens: int | None
    reasoning: str | None
    text: str | None
    error: str | None
    duration_ms: int | None


@dataclass
class ToolCall:
    id: int
    step: int | None
    name: str | None
    origin: str | None  # "model", "injected" ou "recovered"
    status: str | None
    args: dict | list | None
    args_hash: str | None
    result: str | None
    artifact: dict | list | None
    metadata: dict | None
    duration_ms: int | None
    model_call_id: int | None


# ---------------------------------------------------------------------------
# Les deux entités
# ---------------------------------------------------------------------------


@dataclass
class TurnTrace:
    """Un tour : la trace d'une réponse de l'agent à un message du praticien."""

    id: int
    session_id: int
    user_message: str | None
    new_prescription: bool
    status: str | None
    lang: str | None
    mode: str | None
    proposal: dict | None
    dropped_items: list | None
    removed_by_practitioner: dict | None
    feedback: str | None
    feedback_comment: str | None
    failure: dict | None
    stop_reason: str | None
    tool_names: list | None
    prompt_hash: str | None
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int | None
    created_at: str | None
    trace: list | None
    guardrail: GuardrailCall | None = None
    model_calls: list[ModelCall] = field(default_factory=list)
    tool_calls: list[ToolCall] = field(default_factory=list)
    # Jointures catalogue, dans le même ordre que les ids d'origine.
    # None à une position = id absent de la bibliothèque.
    proposal_exercises: list[Exercise | None] = field(default_factory=list)
    proposal_contents: list[EducationalContent | None] = field(default_factory=list)
    removed_exercises: list[Exercise | None] = field(default_factory=list)
    removed_contents: list[EducationalContent | None] = field(default_factory=list)
    dropped_exercises: list[Exercise | None] = field(default_factory=list)
    dropped_contents: list[EducationalContent | None] = field(default_factory=list)


@dataclass
class SessionTrace:
    """Une session : la conversation complète, avec ses tours dans l'ordre."""

    id: int
    lang: str | None
    mode: str | None
    title: str | None
    status: str | None
    messages: list | None
    current_proposal: dict | None
    outcome: dict | None
    seen_items: dict | None
    created_at: str | None
    updated_at: str | None
    practitioner_id: int | None
    turns: list[TurnTrace] = field(default_factory=list)
    current_exercises: list[Exercise | None] = field(default_factory=list)
    current_contents: list[EducationalContent | None] = field(default_factory=list)
    kept_exercises: list[Exercise | None] = field(default_factory=list)
    removed_exercises: list[Exercise | None] = field(default_factory=list)
    kept_contents: list[EducationalContent | None] = field(default_factory=list)
    removed_contents: list[EducationalContent | None] = field(default_factory=list)
    seen_exercises: list[Exercise | None] = field(default_factory=list)
    seen_contents: list[EducationalContent | None] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Lecture de la base
# ---------------------------------------------------------------------------


class TraceExtractor:
    """Charge les sessions et les tours depuis le fichier SQLite."""

    def __init__(self, db_path: str | Path = DEFAULT_DB):
        self.db_path = Path(db_path)
        # Streamlit peut relancer le script dans un autre thread.
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        # Catalogues chargés une seule fois, puis réutilisés pour chaque tour.
        self.exercises = self._load_exercises()
        self.contents = self._load_contents()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def get_exercise(self, video_id: int | None) -> Exercise | None:
        """Retourne l'exercice, ou None si l'id n'est pas dans la bibliothèque."""
        if video_id is None:
            return None
        return self.exercises.get(int(video_id))

    def get_content(self, content_id: int | None) -> EducationalContent | None:
        """Retourne le contenu éducatif, ou None si l'id est inconnu."""
        if content_id is None:
            return None
        return self.contents.get(int(content_id))

    def load_session(self, session_id: int) -> SessionTrace:
        """Reconstruit une conversation à partir de son identifiant."""
        row = self.conn.execute(
            "SELECT * FROM ai_agent_sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"Session introuvable : {session_id}")

        practitioner_id = self._practitioner_id(session_id)
        turns = [
            self.load_turn(turn_id)
            for turn_id in self._turn_ids(session_id)
        ]
        session = self._session_from_row(row, practitioner_id, turns)
        self._attach_session_library(session)
        return session

    def load_turn(self, turn_id: int) -> TurnTrace:
        """Reconstruit un tour, avec garde-fou, appels modèle et outils."""
        row = self.conn.execute(
            "SELECT * FROM v_turns WHERE id = ?",
            (turn_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"Tour introuvable : {turn_id}")

        turn = self._turn_from_row(row)
        turn.guardrail = self._load_guardrail(turn_id)
        turn.model_calls = self._load_model_calls(turn_id)
        turn.tool_calls = self._load_tool_calls(turn_id)
        self._attach_turn_library(turn)
        return turn

    def load_all_sessions(self) -> list[SessionTrace]:
        """Charge toutes les conversations du fichier."""
        ids = [
            row["id"]
            for row in self.conn.execute(
                "SELECT id FROM ai_agent_sessions ORDER BY id"
            )
        ]
        return [self.load_session(session_id) for session_id in ids]

    def load_all_turns(self) -> list[TurnTrace]:
        """Charge tous les tours, sans regrouper par session."""
        ids = [
            row["id"]
            for row in self.conn.execute("SELECT id FROM v_turns ORDER BY id")
        ]
        return [self.load_turn(turn_id) for turn_id in ids]

    # -- catalogues --------------------------------------------------------

    def _load_exercises(self) -> dict[int, Exercise]:
        rows = self.conn.execute("SELECT * FROM exercises")
        return {
            row["video_id"]: Exercise(
                video_id=row["video_id"],
                group_id=row["group_id"],
                title_fr=row["title_fr"],
                title_en=row["title_en"],
                body_region=row["body_region"],
                category=row["category"],
                equipment=row["equipment"],
                is_asymmetrical=as_bool(row["is_asymmetrical"]),
                default_duration=row["default_duration"],
                modes=row["modes"],
            )
            for row in rows
        }

    def _load_contents(self) -> dict[int, EducationalContent]:
        rows = self.conn.execute("SELECT * FROM educational_contents")
        return {
            row["content_id"]: EducationalContent(
                content_id=row["content_id"],
                title_fr=row["title_fr"],
                title_en=row["title_en"],
                zones_fr=row["zones_fr"],
                zones_en=row["zones_en"],
                groups_fr=row["groups_fr"],
                groups_en=row["groups_en"],
            )
            for row in rows
        }

    def _resolve_exercises(self, video_ids: list | None) -> list[Exercise | None]:
        return [self.get_exercise(video_id) for video_id in (video_ids or [])]

    def _resolve_contents(
        self, content_ids: list | None
    ) -> list[EducationalContent | None]:
        return [self.get_content(content_id) for content_id in (content_ids or [])]

    def _proposal_video_ids(self, proposal: dict | None) -> list[int]:
        if not proposal:
            return []
        return [
            item.get("videoId")
            for item in (proposal.get("exercises") or [])
            if item.get("videoId") is not None
        ]

    def _proposal_content_ids(self, proposal: dict | None) -> list[int]:
        if not proposal:
            return []
        return [
            item.get("id")
            for item in (proposal.get("educationalContents") or [])
            if item.get("id") is not None
        ]

    def _attach_turn_library(self, turn: TurnTrace) -> None:
        """Joint la proposition, les retraits et les éléments écartés au catalogue."""
        turn.proposal_exercises = self._resolve_exercises(
            self._proposal_video_ids(turn.proposal)
        )
        turn.proposal_contents = self._resolve_contents(
            self._proposal_content_ids(turn.proposal)
        )

        removed = turn.removed_by_practitioner or {}
        turn.removed_exercises = self._resolve_exercises(removed.get("videoIds"))
        turn.removed_contents = self._resolve_contents(
            removed.get("educationalContentIds")
        )

        dropped_exercise_ids = []
        dropped_content_ids = []
        for item in turn.dropped_items or []:
            kind = item.get("kind")
            item_id = item.get("id")
            if kind == "exercise":
                dropped_exercise_ids.append(item_id)
            elif kind == "educational":
                dropped_content_ids.append(item_id)
        turn.dropped_exercises = self._resolve_exercises(dropped_exercise_ids)
        turn.dropped_contents = self._resolve_contents(dropped_content_ids)

    def _attach_session_library(self, session: SessionTrace) -> None:
        """Joint la proposition courante, l'outcome et les éléments déjà vus."""
        session.current_exercises = self._resolve_exercises(
            self._proposal_video_ids(session.current_proposal)
        )
        session.current_contents = self._resolve_contents(
            self._proposal_content_ids(session.current_proposal)
        )

        outcome = session.outcome or {}
        session.kept_exercises = self._resolve_exercises(outcome.get("keptVideoIds"))
        session.removed_exercises = self._resolve_exercises(
            outcome.get("removedVideoIds")
        )
        session.kept_contents = self._resolve_contents(
            outcome.get("keptEducationalContentIds")
        )
        session.removed_contents = self._resolve_contents(
            outcome.get("removedEducationalContentIds")
        )

        seen = session.seen_items or {}
        seen_video_ids = [
            item.get("videoId")
            for item in (seen.get("exercises") or [])
            if item.get("videoId") is not None
        ]
        session.seen_exercises = self._resolve_exercises(seen_video_ids)
        session.seen_contents = self._resolve_contents(
            seen.get("educationalContentIds")
        )

    # -- helpers -----------------------------------------------------------

    def _practitioner_id(self, session_id: int) -> int | None:
        row = self.conn.execute(
            """
            SELECT osteo_id
            FROM ai_agent_sessions_osteo_links
            WHERE ai_agent_session_id = ?
            """,
            (session_id,),
        ).fetchone()
        return None if row is None else row["osteo_id"]

    def _turn_ids(self, session_id: int) -> list[int]:
        # Les ids de tours croissent avec le temps : l'ordre des ids suffit.
        rows = self.conn.execute(
            """
            SELECT ai_agent_turn_id
            FROM ai_agent_turns_session_links
            WHERE ai_agent_session_id = ?
            ORDER BY ai_agent_turn_id
            """,
            (session_id,),
        )
        return [row["ai_agent_turn_id"] for row in rows]

    def _load_guardrail(self, turn_id: int) -> GuardrailCall | None:
        row = self.conn.execute(
            "SELECT * FROM v_guardrail_calls WHERE turn_id = ? ORDER BY id",
            (turn_id,),
        ).fetchone()
        if row is None:
            return None
        return GuardrailCall(
            id=row["id"],
            action=row["action"],
            status=row["status"],
            verdict=parse_json(row["verdict"]),
            input_tokens=row["input_tokens"],
            output_tokens=row["output_tokens"],
            duration_ms=row["duration_ms"],
            error=row["error"],
        )

    def _load_model_calls(self, turn_id: int) -> list[ModelCall]:
        rows = self.conn.execute(
            """
            SELECT *
            FROM v_model_calls
            WHERE turn_id = ?
            ORDER BY COALESCE(step, 999), id
            """,
            (turn_id,),
        )
        return [
            ModelCall(
                id=row["id"],
                purpose=row["purpose"],
                step=row["step"],
                finish_reason=row["finish_reason"],
                after_nudge=as_bool(row["after_nudge"]),
                input_tokens=row["input_tokens"],
                output_tokens=row["output_tokens"],
                reasoning=row["reasoning"],
                text=row["text"],
                error=row["error"],
                duration_ms=row["duration_ms"],
            )
            for row in rows
        ]

    def _load_tool_calls(self, turn_id: int) -> list[ToolCall]:
        rows = self.conn.execute(
            """
            SELECT *
            FROM v_tool_calls
            WHERE turn_id = ?
            ORDER BY COALESCE(step, 999), id
            """,
            (turn_id,),
        )
        return [
            ToolCall(
                id=row["id"],
                step=row["step"],
                name=row["name"],
                origin=row["origin"],
                status=row["status"],
                args=parse_json(row["args"]),
                args_hash=row["args_hash"],
                result=row["result"],
                artifact=parse_json(row["artifact"]),
                metadata=parse_json(row["metadata"]),
                duration_ms=row["duration_ms"],
                model_call_id=row["model_call_id"],
            )
            for row in rows
        ]

    def _turn_from_row(self, row: sqlite3.Row) -> TurnTrace:
        return TurnTrace(
            id=row["id"],
            session_id=row["session_id"],
            user_message=row["user_message"],
            new_prescription=as_bool(row["new_prescription"]),
            status=row["status"],
            lang=row["lang"],
            mode=row["mode"],
            proposal=parse_json(row["proposal"]),
            dropped_items=parse_json(row["dropped_items"]),
            removed_by_practitioner=parse_json(row["removed_by_practitioner"]),
            feedback=row["feedback"],
            feedback_comment=row["feedback_comment"],
            failure=parse_json(row["failure"]),
            stop_reason=row["stop_reason"],
            tool_names=parse_json(row["tool_calls"]),
            prompt_hash=row["prompt_hash"],
            input_tokens=row["input_tokens"],
            output_tokens=row["output_tokens"],
            latency_ms=row["latency_ms"],
            created_at=row["created_at"],
            trace=parse_json(row["trace"]),
        )

    def _session_from_row(
        self,
        row: sqlite3.Row,
        practitioner_id: int | None,
        turns: list[TurnTrace],
    ) -> SessionTrace:
        return SessionTrace(
            id=row["id"],
            lang=row["lang"],
            mode=row["mode"],
            title=row["title"],
            status=row["status"],
            messages=parse_json(row["messages"]),
            current_proposal=parse_json(row["current_proposal"]),
            outcome=parse_json(row["outcome"]),
            seen_items=parse_json(row["seen_items"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            practitioner_id=practitioner_id,
            turns=turns,
        )


def _title(item: Exercise | EducationalContent | None, lang: str | None) -> str:
    """Titre lisible, ou mention d'id inconnu."""
    if item is None:
        return "<absent de la bibliothèque>"
    if lang == "en":
        return item.title_en or item.title_fr or "?"
    return item.title_fr or item.title_en or "?"


if __name__ == "__main__":
    # Exemple : reconstruire la session 1004 et afficher ses tours.
    with TraceExtractor() as extractor:
        session = extractor.load_session(1004)
        print(f"Session {session.id} — {session.title}")
        print(f"  statut={session.status}  langue={session.lang}  tours={len(session.turns)}")
        if session.outcome:
            removed = [
                _title(exercise, session.lang) for exercise in session.removed_exercises
            ]
            print(f"  exercices retirés à la clôture : {removed}")

        for turn in session.turns:
            tools = [call.name for call in turn.tool_calls]
            guardrail = None if turn.guardrail is None else turn.guardrail.action
            print(
                f"  tour {turn.id}  status={turn.status}  "
                f"garde-fou={guardrail}  outils={tools}  feedback={turn.feedback}"
            )
            print(f"    demande : {turn.user_message}")
            titles = [
                _title(exercise, turn.lang) for exercise in turn.proposal_exercises
            ]
            if titles:
                print(f"    exercices : {titles}")
            if turn.removed_exercises:
                removed = [
                    _title(exercise, turn.lang) for exercise in turn.removed_exercises
                ]
                print(f"    retirés avant ce tour : {removed}")
