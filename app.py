"""Lecture simple des sessions et des tours Andrew."""

import sys
from dataclasses import asdict
from pathlib import Path

import streamlit as st

# Permet d'importer llm_project sans installer le package.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from llm_project.traces import SessionTrace, TraceExtractor, TurnTrace


def show_turn(turn: TurnTrace) -> None:
    """Affiche un tour en entier."""
    st.subheader(f"Tour {turn.id}")
    st.write(
        {
            "session_id": turn.session_id,
            "status": turn.status,
            "lang": turn.lang,
            "new_prescription": turn.new_prescription,
            "feedback": turn.feedback,
            "feedback_comment": turn.feedback_comment,
            "prompt_hash": turn.prompt_hash,
            "input_tokens": turn.input_tokens,
            "output_tokens": turn.output_tokens,
            "latency_ms": turn.latency_ms,
            "created_at": turn.created_at,
        }
    )

    st.markdown("**Demande**")
    st.write(turn.user_message)

    st.markdown("**Retraits du praticien avant ce tour**")
    st.write(turn.removed_by_practitioner)
    st.write(
        [
            None if exercise is None else exercise.title_fr
            for exercise in turn.removed_exercises
        ]
    )

    st.markdown("**Garde-fou**")
    st.write(None if turn.guardrail is None else asdict(turn.guardrail))

    st.markdown("**Appels modèle**")
    st.write([asdict(call) for call in turn.model_calls])

    st.markdown("**Appels d'outils**")
    st.write([asdict(call) for call in turn.tool_calls])

    st.markdown("**Éléments écartés par le serveur**")
    st.write(turn.dropped_items)

    st.markdown("**Proposition**")
    st.write(turn.proposal)
    st.write(
        [
            None
            if exercise is None
            else {
                "video_id": exercise.video_id,
                "title": exercise.title_fr,
                "equipment": exercise.equipment,
                "body_region": exercise.body_region,
            }
            for exercise in turn.proposal_exercises
        ]
    )
    st.write(
        [
            None if content is None else content.title_fr
            for content in turn.proposal_contents
        ]
    )

    st.markdown("**Message envoyé au modèle**")
    st.write(turn.trace)


def show_session(session: SessionTrace) -> None:
    """Affiche une session et tous ses tours."""
    st.header(f"Session {session.id} — {session.title or 'sans titre'}")
    st.write(
        {
            "lang": session.lang,
            "mode": session.mode,
            "status": session.status,
            "practitioner_id": session.practitioner_id,
            "created_at": session.created_at,
            "updated_at": session.updated_at,
        }
    )

    st.markdown("**Messages**")
    st.write(session.messages)

    st.markdown("**Proposition courante**")
    st.write(session.current_proposal)
    st.write(
        [
            None if exercise is None else exercise.title_fr
            for exercise in session.current_exercises
        ]
    )

    st.markdown("**Outcome**")
    st.write(session.outcome)
    st.write(
        {
            "kept": [
                None if exercise is None else exercise.title_fr
                for exercise in session.kept_exercises
            ],
            "removed": [
                None if exercise is None else exercise.title_fr
                for exercise in session.removed_exercises
            ],
        }
    )

    st.markdown("**Éléments vus pendant la session**")
    st.write(session.seen_items)

    st.divider()
    for turn in session.turns:
        show_turn(turn)
        st.divider()


st.set_page_config(page_title="Andrew traces", layout="wide")
st.title("Andrew — sessions et tours")

# Connexion locale à chaque exécution : évite de partager SQLite entre threads.
extractor = TraceExtractor()
sessions = extractor.load_all_sessions()

labels = {
    session.id: f"{session.id} — {session.title or 'sans titre'} ({session.lang}, {session.status})"
    for session in sessions
}
session_id = st.sidebar.selectbox(
    "Session",
    options=list(labels),
    format_func=lambda sid: labels[sid],
)

session = extractor.load_session(session_id)
show_session(session)
extractor.close()
