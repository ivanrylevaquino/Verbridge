# WordCups — Multilingual Writing & Translation Workspace

WordCups is a multilingual writing and translation workspace. The central interface consists of multiple editable text windows called **Cups**, arranged side by side.

**Cups are language windows.** Each Cup represents a selected language (by default: English, Japanese, and Korean). The workspace lets learners and writers work with the same text across multiple languages simultaneously. Users can write in any Cup and translate that text into all other Cups, edit any Cup directly, and visually explore sentence structure through inline grammatical highlighting.

---

## Key Concepts

- **Cups are Language Windows**: Cups are NOT folders, categories (Statements/Questions), flashcards, or practice sessions. Each Cup is an active text window with its own language selector.
- **Multilingual Side-by-Side Workspace**: Displays at least three Cups by default (English, Japanese, Korean). Users can add more Cups using the **+ Add Cup** button, remove additional Cups, and select different languages.
- **Bi-Directional Translation Workflow**: Type or edit in any Cup and press Translate to translate into the other Cups. Source text remains intact.
- **Inline Grammatical Highlighting**: Visually highlights grammatical structure (Subject, Verb, Object, Complement, Connectors, Modifiers) inspired by Grammarly's inline presentation with a clear color legend.
- **Aiki Translation Provider**: External translation adapter boundary kept clean and isolated; if unconfigured, honestly indicates status without fabricating fake text.
- **Independent Chatbot Tab**: Separate AI tutor chat interface that remains secondary and does not dominate the translation workspace.

---

## What Works Today

| Feature | State |
| --- | --- |
| **Language Cups** | Three default language windows (English, Japanese, Korean) side by side, plus `+ Add Cup` and removal. |
| **Independent Language Selection** | Each Cup has its own language selector. Duplicate language selections are prevented across open Cups. |
| **Multilingual Translation** | Writing in any Cup can be translated into all other Cups. Isolated Aiki adapter reports honest configuration status. |
| **Grammatical Highlighting** | Inline colored highlights for Subject, Verb, Object, Complement, Connectors, and Modifiers with a role legend. |
| **Pronunciation / Romanization** | Non-Latin scripts (Japanese Romaji, Chinese Pinyin, Korean Revised Romanization, Cyrillic Latin, Arabic Buckwalter) show pronunciation guides. |
| **Separate Chatbot Tab** | Dedicated secondary tab with conversation history and isolated tutor integration. |

---

## Running the Application (Linux)

Requires Python 3.10 or newer.

From the project root:

```bash
python run.py
```

The launcher will verify dependencies, set up `.venv`, and start Streamlit at `http://localhost:8501`.

---

## Project Structure

```
wordcups/
├── run.py                      Linux launcher
├── app.py                      Streamlit entry point (tabs: Workspace & Chatbot)
├── components/
│   ├── translator.py           Multilingual Cups workspace, side-by-side windows, translation actions
│   └── chat_interface.py       Secondary AI tutor chat tab
├── services/
│   ├── grammar_service.py      Inline grammatical structural analysis and color legend
│   ├── translation_service.py  Aiki translation adapter boundary
│   ├── romanization_service.py Language romanization providers (Romaji, Pinyin, etc.)
│   └── chatbot_service.py      AI tutor chatbot service boundary
└── config/
    ├── languages.py            Extensible language definitions (codes, names, scripts)
    └── settings.py             Environment settings and fallback defaults
```
