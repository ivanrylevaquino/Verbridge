"""
Chat screen (placeholder). Shows a basic conversation interface whose history
lives only in the current browser session.

No AI model is connected. Replies come from services/chatbot_service.py, which
currently answers with a clearly labeled system notice. Connect a real model there.

WHERE TO MODIFY THE INTERFACE
  - Heading and intro text ... render_chat() below
  - Message layout ........... _render_history() below
  - Real answers ............. services/chatbot_service.py (_request_completion)
"""
import streamlit as st

from services.chatbot_service import get_chatbot_service


def _on_send() -> None:
    """Runs when Send is pressed: stores the message and asks the chatbot service for a reply."""
    text = st.session_state["chat_input"].strip()
    if not text:
        return

    history = st.session_state["chat_history"]
    history.append({"role": "user", "content": text})

    service = get_chatbot_service()
    # System notices are labeled "system" and are not sent to a real model.
    conversation = [message for message in history if message["role"] != "system"]
    reply = service.reply(conversation)
    history.append({"role": "assistant" if reply.ok else "system", "content": reply.text})

    # FUTURE INTEGRATION: Save the conversation to chat_conversations / chat_messages here
    # (see database/schema.sql and database/connection.py).

    st.session_state["chat_input"] = ""


def _on_clear_chat() -> None:
    st.session_state["chat_history"] = []


def _render_history() -> None:
    for message in st.session_state["chat_history"]:
        if message["role"] == "user":
            with st.chat_message("user", avatar=":material/person:"):
                st.write(message["content"])
        elif message["role"] == "assistant":
            with st.chat_message("assistant", avatar=":material/forum:"):
                st.write(message["content"])
        else:
            # System notices, such as "chatbot not connected".
            with st.chat_message("assistant", avatar=":material/info:"):
                st.caption("System notice")
                st.write(message["content"])


def render_chat() -> None:
    st.session_state.setdefault("chat_history", [])
    st.session_state.setdefault("chat_input", "")
    service = get_chatbot_service()

    # CONFIGURATION: Change the page heading text here.
    st.markdown("### WordCups Chatbot")

    if not service.is_connected:
        st.info(
            "Placeholder only. No language model is connected, so the chatbot cannot answer yet. "
            "You can try the interface; replies will be system notices, not AI answers."
        )

    _render_history()

    with st.form("chat_form", clear_on_submit=False, border=False):
        st.text_input("Message", key="chat_input", placeholder="Type a message", label_visibility="collapsed")
        send_column, clear_column, _spacer = st.columns([1, 1, 4])
        send_column.form_submit_button("Send", type="primary", on_click=_on_send, use_container_width=True)
        clear_column.form_submit_button("Clear chat", on_click=_on_clear_chat, use_container_width=True)
