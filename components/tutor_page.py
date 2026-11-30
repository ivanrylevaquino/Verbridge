"""
Verbi tutor page: the project's AI chatbot.

Flow: pick a verb from a Verb Cup → read its card → "Generate sentences" shows the
three structures and the Because Technique → type your own sentence in the chat box →
Verbi corrects and explains it → save it to the Notebook.

The chat uses st.chat_message / st.chat_input; the conversation lives in
st.session_state["tutor_messages"] for the session. All model calls and defenses
are in services/tutor_service.py.
"""
import html
import re
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Dict, List

import streamlit as st

from config.verbs import LEVELS, STYLES, VERB_CUPS, Verb, find_cup, find_verb
from database import library_store
from services import tutor_service

# Model calls run on this worker pool, not in the page's own run: if the learner sends
# another message mid-request, Streamlit restarts the page run, and a call made there
# would be cut off and its reply lost. A worker finishes regardless and fills in the reply.
_WORKERS = ThreadPoolExecutor(max_workers=8, thread_name_prefix="verbi")
REPLY_WAIT_SECONDS = 90
POLL_SECONDS = 1.0

# CONFIGURATION: Per-session rate limit for tutor requests.
RATE_LIMIT_REQUESTS = 20
RATE_LIMIT_WINDOW_SECONDS = 600

_CSS = """
<style>
  .vt-title { font-size: 1.55rem; font-weight: 800; color: #0f172a; }
  .vt-sub { color: #64748b; font-size: 0.92rem; margin-bottom: 0.8rem; }
  .vt-verb { font-size: 1.6rem; font-weight: 800; color: #1F3A5F; text-transform: uppercase; letter-spacing: 0.02em; }
  .vt-def { color: #334155; margin: 0.1rem 0 0.5rem 0; }
  .vt-forms { display: grid; grid-template-columns: auto 1fr; gap: 0.15rem 0.8rem; font-size: 0.9rem; }
  .vt-forms span:nth-child(odd) { color: #64748b; }
  .vt-forms span:nth-child(even) { font-weight: 600; color: #0f172a; }
  .vt-example { margin-top: 0.5rem; font-style: italic; color: #2A9D8F; }
  .vt-row { margin: 0.2rem 0; line-height: 1.5; }
  .vt-label { display: inline-block; min-width: 8.5rem; font-size: 0.74rem; font-weight: 700;
              text-transform: uppercase; letter-spacing: 0.04em; color: #64748b; }
  .vt-note { margin-top: 0.4rem; padding: 0.4rem 0.6rem; background: #EEF3F8; border-radius: 6px;
             font-size: 0.9rem; color: #1F3A5F; }
  .vt-corrected { font-size: 1.05rem; font-weight: 700; color: #0f766e; }
  .vt-mistake { margin: 0.25rem 0 0 0.2rem; font-size: 0.92rem; }
  .vt-mistake b { color: #b45309; }
  .vt-shield { display: inline-block; font-size: 0.75rem; font-weight: 700; padding: 1px 8px;
               border-radius: 999px; background: #fef3c7; color: #92400e; margin-bottom: 0.3rem; }
  .vt-helper { background: rgba(244, 162, 97, 0.28); border-radius: 3px; padding: 0 2px; }
</style>
"""


# ----------------------------------------------------------------------------- state helpers

def _messages() -> List[Dict]:
    return st.session_state.setdefault("tutor_messages", [])


def _settings():
    cup = find_cup(st.session_state.get("tutor_cup", VERB_CUPS[0].key))
    verb = find_verb(st.session_state.get("tutor_verb", "")) or cup.verbs[0]
    level = st.session_state.get("tutor_level", LEVELS[0])
    style = st.session_state.get("tutor_style", "BOTH")
    return cup, verb, level, style


def _rate_limited() -> bool:
    """Allow at most RATE_LIMIT_REQUESTS model calls per window in this session."""
    now = time.time()
    stamps = [t for t in st.session_state.get("tutor_request_times", []) if now - t < RATE_LIMIT_WINDOW_SECONDS]
    if len(stamps) >= RATE_LIMIT_REQUESTS:
        st.session_state["tutor_request_times"] = stamps
        return True
    stamps.append(now)
    st.session_state["tutor_request_times"] = stamps
    return False


def _start_reply(messages: List[Dict], task: str, user_text: str, verb: Verb, level: str,
                 work: Callable[[], tutor_service.TutorResult]) -> None:
    """Add a pending Verbi reply and fill it in from a worker thread."""
    reply = {"role": "assistant", "kind": "pending", "task": task, "data": {}, "message": "",
             "defense": "", "verb": verb.base, "level": level, "user_text": user_text,
             "id": len(messages), "logged": False}
    messages.append(reply)

    def run() -> None:
        try:
            result = work()
        except Exception as error:  # never leave a reply stuck as pending
            result = tutor_service.TutorResult("error", task, message=f"Verbi is unavailable right now ({error}).")
        reply.update(kind=result.status, data=result.data, message=result.message, defense=result.defense)

    future = _WORKERS.submit(run)
    try:
        future.result(timeout=REPLY_WAIT_SECONDS)   # usually answered before the page redraws
    except Exception:
        pass   # still running (or this run was restarted); the poller shows it when ready


def _log_finished_replies() -> None:
    """Write finished replies to the safety log (done on the page run, which can reach storage)."""
    for message in _messages():
        if message["role"] == "assistant" and message.get("kind") != "pending" and not message.get("logged", True):
            message["logged"] = True
            try:
                library_store.log_tutor_event(message["task"], message["kind"], message.get("defense", ""))
            except Exception:
                pass


def _rate_limit_result(task: str) -> tutor_service.TutorResult:
    return tutor_service.TutorResult(
        "blocked", task, message="You're going fast! Please wait a few minutes before asking Verbi again.",
        defense="rate limit",
    )


# ----------------------------------------------------------------------------- actions

def _on_cup_change() -> None:
    cup = find_cup(st.session_state["tutor_cup"])
    st.session_state["tutor_verb"] = cup.verbs[0].base


def _generate() -> None:
    _cup, verb, level, style = _settings()
    messages = _messages()
    messages.append({"role": "user", "kind": "text",
                     "text": f"Show me sentences with “{verb.base}” ({level.lower()}, {style.lower()})."})
    mistakes = _recent_mistakes()
    if _rate_limited():
        work = lambda: _rate_limit_result(tutor_service.TASK_GENERATE)  # noqa: E731
    else:
        work = lambda: tutor_service.generate_sentences(verb, level, style, mistakes)  # noqa: E731
    _start_reply(messages, tutor_service.TASK_GENERATE, "", verb, level, work)


def _check(sentence: str) -> None:
    _cup, verb, level, style = _settings()
    messages = _messages()
    messages.append({"role": "user", "kind": "text", "text": sentence})
    mistakes = _recent_mistakes()
    if _rate_limited():
        work = lambda: _rate_limit_result(tutor_service.TASK_CHECK)  # noqa: E731
    else:
        work = lambda: tutor_service.check_sentence(verb, level, style, sentence, mistakes)  # noqa: E731
    _start_reply(messages, tutor_service.TASK_CHECK, sentence, verb, level, work)


def _on_submit() -> None:
    sentence = st.session_state.get("tutor_input")
    if sentence:
        _check(sentence)


def _recent_mistakes() -> List[str]:
    try:
        return library_store.recent_mistake_types()
    except Exception:
        return []


def _save_to_notebook(message: Dict) -> None:
    data = message["data"]
    library_store.add_notebook_entry(
        message["verb"], message["level"], message["user_text"], data.get("corrected", ""),
        bool(data.get("is_correct")), data,
    )
    message["saved"] = True


def _save_generated(message: Dict) -> None:
    data = message["data"]
    sentences = [data.get(k, "") for k in ("statement", "yes_no", "open_ended", "because")]
    library_store.add_notebook_entry(
        message["verb"], message["level"], " / ".join(s for s in sentences if s), "", True, data,
    )
    message["saved"] = True


def _report(message: Dict) -> None:
    library_store.add_tutor_report(message["task"], message.get("user_text", ""),
                                   message.get("data") or {"message": message.get("message", "")})
    message["reported"] = True


def _clear_chat() -> None:
    st.session_state["tutor_messages"] = []


# ----------------------------------------------------------------------------- rendering

# Requests that sound like "translate this" get a pointer to the Translate page after a refusal.
_TRANSLATION_REQUEST_RE = re.compile(
    r"\btranslat|\bhow (do|would|can) (i|you) say\b|\bin (spanish|french|japanese|korean|chinese|german|"
    r"italian|filipino|tagalog|cebuano|russian|arabic|hindi|portuguese|vietnamese|indonesian|turkish)\b",
    re.IGNORECASE,
)
_HELPER_RE = re.compile(r"\b(do|does|did)\b", re.IGNORECASE)


def _highlight_helpers(sentence: str) -> str:
    """Mark helper verbs (do/does/did) so learners see how questions are built."""
    return _HELPER_RE.sub(lambda m: f'<span class="vt-helper">{m.group(0)}</span>', html.escape(sentence))


def _row(label: str, value: str, helpers: bool = False) -> str:
    if not value:
        return ""
    text = _highlight_helpers(value) if helpers else html.escape(value)
    return f'<div class="vt-row"><span class="vt-label">{html.escape(label)}</span>{text}</div>'


def _render_assistant(message: Dict) -> None:
    kind = message["kind"]
    if kind == "pending":
        st.markdown('<span style="color:#64748b;font-style:italic">Verbi is thinking…</span>', unsafe_allow_html=True)
        return
    data = message.get("data") or {}
    if kind == "ok" and message["task"] == tutor_service.TASK_GENERATE:
        st.markdown(
            _row("Statement", data.get("statement", ""))
            + _row("Yes / No question", data.get("yes_no", ""), helpers=True)
            + _row("Open-ended", data.get("open_ended", ""), helpers=True)
            + _row("Because", data.get("because", ""))
            + _row("Formal", data.get("formal", ""))
            + _row("Casual", data.get("casual", ""))
            + (f'<div class="vt-note">💡 {html.escape(data["grammar_note"])}</div>' if data.get("grammar_note") else "")
            + '<div class="vt-row" style="margin-top:0.5rem;color:#64748b;font-size:0.88rem">'
              "Your turn: write your own sentence below. Try adding <b>because</b>!</div>",
            unsafe_allow_html=True,
        )
    elif kind == "ok":
        icon = "✅" if data.get("is_correct") else "✏️"
        parts = [f'<div class="vt-corrected">{icon} {html.escape(data.get("corrected", ""))}</div>']
        for mistake in data.get("mistakes", []):
            parts.append(f'<div class="vt-mistake"><b>{html.escape(mistake.get("type", ""))}:</b> '
                         f'{html.escape(mistake.get("explanation", ""))}</div>')
        if data.get("natural_alternative"):
            parts.append(_row("More natural", data["natural_alternative"]))
        if data.get("encouragement"):
            parts.append(f'<div class="vt-note">{html.escape(data["encouragement"])}</div>')
        st.markdown("".join(parts), unsafe_allow_html=True)
    elif kind in ("refused", "blocked"):
        label = "Verbi declined" if kind == "refused" else "Blocked before reaching the AI" \
            if message.get("defense", "").startswith(("input", "rate")) else "Blocked by the output check"
        st.markdown(f'<span class="vt-shield">🛡️ {label}</span>', unsafe_allow_html=True)
        st.write(message["message"])
        if _TRANSLATION_REQUEST_RE.search(message.get("user_text", "")):
            st.caption("Looking for a translation? Use the ☕ **Translate** page in the sidebar.")
    else:
        st.error(message["message"])

    if kind == "ok":
        cols = st.columns([1.2, 1.2, 4])
        if message.get("saved"):
            cols[0].caption("📒 Saved to Notebook")
        else:
            cols[0].button("📒 Save", key=f"tutor_save_{message['id']}", width="stretch",
                           on_click=_save_to_notebook if message["task"] == tutor_service.TASK_CHECK else _save_generated,
                           args=(message,))
        if message.get("reported"):
            cols[1].caption("🚩 Reported, thanks")
        else:
            cols[1].button("🚩 Report", key=f"tutor_report_{message['id']}", width="stretch",
                           on_click=_report, args=(message,), help="Flag a wrong or strange answer for review")


def _render_verb_card(verb: Verb) -> None:
    forms = "".join(f"<span>{html.escape(k)}</span><span>{html.escape(v)}</span>" for k, v in verb.forms)
    st.markdown(
        f'<div class="vt-verb">{html.escape(verb.base)}</div>'
        f'<div class="vt-def">{html.escape(verb.definition)}</div>'
        f'<div class="vt-forms">{forms}</div>'
        f'<div class="vt-example">“{html.escape(verb.example)}”</div>',
        unsafe_allow_html=True,
    )


def _render_practice() -> None:
    cup, verb, level, style = _settings()
    left, right = st.columns([1, 2.1], gap="large")

    with left:
        with st.container(border=True):
            st.selectbox("Verb Cup", [c.key for c in VERB_CUPS], key="tutor_cup", on_change=_on_cup_change,
                         format_func=lambda k: f"{find_cup(k).icon} {find_cup(k).name}")
            cup = find_cup(st.session_state["tutor_cup"])
            if st.session_state.get("tutor_verb") not in [v.base for v in cup.verbs]:
                st.session_state["tutor_verb"] = cup.verbs[0].base
            st.selectbox("Verb", [v.base for v in cup.verbs], key="tutor_verb",
                         format_func=lambda b: f"{b}  ·  {find_verb(b).level.lower()}")
            verb = find_verb(st.session_state["tutor_verb"])
            _render_verb_card(verb)
        st.selectbox("Level", LEVELS, key="tutor_level", format_func=str.title)
        st.segmented_control("Style", STYLES, key="tutor_style", format_func=str.title)
        st.button(f"✨ Generate sentences with “{verb.base}”", type="primary", width="stretch",
                  on_click=_generate)

    with right:
        history = st.container(height=520, border=True)
        with history:
            if not _messages():
                with st.chat_message("assistant", avatar="🤖"):
                    st.markdown(
                        f"Hi, I'm **Verbi**! Pick a verb on the left and press **Generate sentences**, "
                        f"or write your own sentence with **{html.escape(verb.base)}** below and I'll check it."
                    )
            for message in _messages():
                if message["role"] == "user":
                    with st.chat_message("user", avatar="🧑"):
                        st.write(message["text"])
                else:
                    with st.chat_message("assistant", avatar="🤖"):
                        _render_assistant(message)
        # The check runs in the submit callback, before the page redraws, so a reply is
        # never lost if the learner sends the next message quickly.
        st.chat_input(f"Type an English sentence using “{verb.base}”…",
                      max_chars=tutor_service.MAX_INPUT_CHARS * 2, key="tutor_input", on_submit=_on_submit)
        if _messages():
            st.button("Clear chat", on_click=_clear_chat)


def _render_notebook() -> None:
    entries = library_store.list_notebook()
    if not entries:
        st.info("Your notebook is empty. Press 📒 Save under a Verbi answer to keep it here.")
        return
    verbs = sorted({e["verb"] for e in entries})
    chosen = st.segmented_control("Verb", ["all", *verbs], default="all", key="notebook_filter",
                                  format_func=lambda v: "All" if v == "all" else v)
    mistakes = library_store.recent_mistake_types(limit=8)
    if mistakes:
        st.caption("Mistakes to watch: " + " · ".join(mistakes))
    for entry in entries:
        if chosen not in (None, "all") and entry["verb"] != chosen:
            continue
        with st.container(border=True):
            fb = entry["feedback"]
            head = f"**{entry['verb'].upper()}** · {entry['level'].title()} · {entry['created_at'][:16]}"
            st.markdown(head)
            if entry["corrected"]:
                st.markdown(f"~~{html.escape(entry['original'])}~~" if not entry["is_correct"] else html.escape(entry["original"]))
                st.markdown(f"✅ **{html.escape(entry['corrected'])}**")
                for m in fb.get("mistakes", []):
                    st.caption(f"{m.get('type', '')}: {m.get('explanation', '')}")
            else:
                for key, label in (("statement", "Statement"), ("yes_no", "Yes/No"),
                                   ("open_ended", "Open-ended"), ("because", "Because")):
                    if fb.get(key):
                        st.markdown(f"**{label}:** {html.escape(fb[key])}")
            st.button("Delete", key=f"nb_del_{entry['id']}", on_click=library_store.delete_notebook_entry,
                      args=(entry["id"],))


def _render_safety_log() -> None:
    st.caption("Outcome of each tutor request. Only the outcome is logged, never what was typed.")
    events = library_store.list_tutor_events()
    if not events:
        st.info("No tutor requests yet.")
        return
    counts: Dict[str, int] = {}
    for e in events:
        counts[e["outcome"]] = counts.get(e["outcome"], 0) + 1
    cols = st.columns(4)
    for col, outcome in zip(cols, ("ok", "refused", "blocked", "error")):
        col.metric(outcome.title(), counts.get(outcome, 0))
    st.dataframe(
        [{"Time": e["created_at"][:19], "Task": e["task"], "Outcome": e["outcome"], "Defense": e["defense"] or "—"}
         for e in events],
        width="stretch", hide_index=True,
    )


def render_tutor_page() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
    st.session_state.setdefault("tutor_cup", VERB_CUPS[0].key)
    st.session_state.setdefault("tutor_verb", VERB_CUPS[0].verbs[0].base)
    st.session_state.setdefault("tutor_level", LEVELS[0])
    st.session_state.setdefault("tutor_style", "BOTH")
    if not st.session_state.get("tutor_style"):
        st.session_state["tutor_style"] = "BOTH"
    st.markdown('<div class="vt-title">🤖 Verbi: verb-first English tutor</div>'
                '<div class="vt-sub">Learn one verb at a time: statement, yes/no question, open-ended question, '
                'then grow it with <b>because</b>.</div>', unsafe_allow_html=True)
    _log_finished_replies()
    # Decided before drawing: if a reply is drawn as "thinking", a redraw must follow,
    # even if that reply finishes before this run ends.
    drew_pending = any(m.get("kind") == "pending" for m in _messages())
    practice, notebook, safety = st.tabs(["Practice", "📒 Notebook", "🛡️ Safety log"])
    with practice:
        _render_practice()
    with notebook:
        _render_notebook()
    with safety:
        _render_safety_log()
    if drew_pending or any(m.get("kind") == "pending" for m in _messages()):
        _redraw_when_answered()


@st.fragment(run_every=POLL_SECONDS)
def _redraw_when_answered() -> None:
    if not any(m.get("kind") == "pending" for m in _messages()):
        st.rerun(scope="app")
