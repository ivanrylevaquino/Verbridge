"""
App-wide layout: side navigation between pages and the floating chat bubble.

The current page is kept in st.session_state["page"] so switching pages never
reloads the browser tab (which would clear the Cups).

WHERE TO MODIFY
  - Pages in the side navigation ... PAGES below (app.py maps each key to its page)
  - Chat bubble look ............... CHAT_BUBBLE_CSS below
"""
import streamlit as st

# CONFIGURATION: Side navigation entries, in order: (page key, icon, label).
PAGES = [
    ("tutor", "🤖", "Verbi tutor"),
    ("translate", "☕", "Translate"),
    ("saved", "📌", "Saved"),
    ("history", "🕘", "History"),
    ("slang", "💬", "Slang"),
    ("notes", "📝", "Notes"),
]
DEFAULT_PAGE = "tutor"

CHAT_BUBBLE_CSS = """
<style>
  .st-key-chat_bubble {
    position: fixed;
    right: 1.6rem;
    bottom: 1.6rem;
    width: auto !important;
    z-index: 1000;
  }
  .st-key-chat_bubble button {
    width: 3.6rem;
    height: 3.6rem;
    min-height: 3.6rem;
    border-radius: 50%;
    padding: 0;
    border: none;
    background: #2563eb;
    color: #ffffff;
    box-shadow: 0 6px 18px rgba(37, 99, 235, 0.35);
    transition: transform 0.15s ease, box-shadow 0.15s ease;
  }
  .st-key-chat_bubble button:hover,
  .st-key-chat_bubble button:focus:not(:active) {
    background: #1d4ed8;
    color: #ffffff;
    border: none;
    transform: translateY(-2px);
    box-shadow: 0 10px 22px rgba(37, 99, 235, 0.42);
  }
  .st-key-chat_bubble button p { font-size: 1.55rem; line-height: 1; }
</style>
"""


def current_page() -> str:
    return st.session_state.setdefault("page", DEFAULT_PAGE)


def _go(page: str) -> None:
    st.session_state["page"] = page


def render_sidebar() -> None:
    page = current_page()
    with st.sidebar:
        st.markdown("### ☕ Verbridge")
        for key, icon, label in PAGES:
            st.button(
                f"{icon}  {label}",
                key=f"nav_{key}",
                type="primary" if key == page else "secondary",
                on_click=_go,
                args=(key,),
                width="stretch",
            )


def render_chat_bubble() -> None:
    """Floating round button that opens the Verbi tutor (hidden on that page)."""
    if current_page() == "tutor":
        return
    st.markdown(CHAT_BUBBLE_CSS, unsafe_allow_html=True)
    st.button("💬", key="chat_bubble", on_click=_go, args=("tutor",), help="Open Verbi, the English tutor")
