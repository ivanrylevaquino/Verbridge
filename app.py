"""Verbridge: Verbi (verb-first English tutor chatbot), a multilingual Cups workspace and a library, switched from the sidebar."""
import streamlit as st

from components.layout import current_page, render_chat_bubble, render_sidebar
from components.library_pages import (
    render_history_page,
    render_notes_page,
    render_saved_page,
    render_slang_page,
)
from components.translator import render_translator
from components.tutor_page import render_tutor_page

# CONFIGURATION: Change the browser tab title and layout here.
st.set_page_config(page_title="Verbridge", layout="wide", initial_sidebar_state="expanded")

ROUTES = {
    "translate": render_translator,
    "saved": render_saved_page,
    "history": render_history_page,
    "slang": render_slang_page,
    "notes": render_notes_page,
    "tutor": render_tutor_page,
}

render_sidebar()
ROUTES.get(current_page(), render_tutor_page)()
render_chat_bubble()
