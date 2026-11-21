"""WordCups translation workspace with a separate chatbot tab."""
import streamlit as st

from components.chat_interface import render_chat
from components.translator import render_translator

# CONFIGURATION: Change the browser tab title and layout here.
st.set_page_config(page_title="WordCups", layout="wide", initial_sidebar_state="collapsed")


translate_tab, chatbot_tab = st.tabs(["Translate", "Chatbot"])
with translate_tab:
    render_translator()
with chatbot_tab:
    render_chat()
