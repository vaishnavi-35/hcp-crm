# Aethera CRM - AI-First HCP Interaction Log Screen

This is an AI-first Customer Relationship Management (CRM) system for the Healthcare Professional (HCP) module, specifically focusing on the **Log Interaction Screen**. The system offers field representatives the flexibility to log and manage interactions with HCPs via either a structured form or an AI-powered conversational assistant.

## Tech Stack

*   **Frontend**: React (Vite) with Redux Toolkit for state management, styled with customized modern glassmorphic Vanilla CSS.
*   **Backend**: Python with FastAPI.
*   **AI Agent Framework**: LangGraph.
*   **LLM Integration**: Groq API (`gemma2-9b-it` or `llama-3.3-70b-versatile`) with a high-fidelity rule-based simulation fallback when no API key is present.
*   **Database**: SQLAlchemy-backed SQLite (creates `hcp_crm.db` locally) with PostgreSQL/MySQL compatibility.
*   **Typography**: Google Inter font.

---

## Project Structure

```
hcp-crm/
├── backend/
│   ├── .env.example        # Environment variables configuration template
│   ├── agent.py            # LangGraph agent setup & 5 tools definition
│   ├── database.py         # SQLAlchemy engine & DB connection setup
│   ├── main.py             # FastAPI server routing, seeding, & transcription mock
│   ├── models.py           # SQLAlchemy tables (HCP, Interaction, Materials, etc.)
│   ├── requirements.txt    # Python packages
│   ├── schemas.py          # Pydantic schemas for payload validation
│   └── test_agent.py       # Local agent integration test suite
└── frontend/
    ├── index.html          # Entry HTML page
    ├── package.json        # Frontend scripts and NPM dependencies
    ├── vite.config.js      # Vite build configuration
    └── src/
        ├── App.css         # Reset stylesheet
        ├── App.jsx         # Dashboard UI component layout
        ├── index.css       # Premium custom CSS system (glassmorphism, Inter font)
        ├── main.jsx        # App entry point rendering Providers
        └── store.js        # Redux Toolkit store, slices, and async thunk middleware
```

---

## LangGraph AI Agent & Tools

The backend features a **LangGraph** state machine agent. When the sales representative describes a meeting in natural language in the chat assistant, the agent coordinates the flow of information by calling appropriate tools, syncing the state, and populating the form fields automatically.

### The 5 Agent Tools

1.  **Search HCP (`search_hcp_tool`)**: Queries the database to find HCP records matching a name or specialty query.
2.  **Log Interaction (`log_interaction_tool`)**: Takes the parsed entities from the conversational dialogue and creates a new interaction record in the database.
3.  **Edit Interaction (`edit_interaction_tool`)**: Modifies an existing logged interaction's fields in the database by parsing updates in natural language.
4.  **Get HCP History (`get_hcp_history_tool`)**: Retrieves historical interaction records and sentiment trends for a specific HCP.
5.  **Suggest Actions (`suggest_follow_ups_tool`)**: Recommends clinical or sales follow-up tasks (e.g. sending a specific product brochure or scheduling a meeting) based on topics discussed and sentiment.

---

## Getting Started

### 1. Prerequisites
Make sure you have **Node.js** (v18+) and **Python** (3.10+) installed.

### 2. Backend Setup
1. Open a terminal and navigate to the `backend` folder:
   ```bash
   cd backend
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # On Windows (PowerShell):
   .\venv\Scripts\Activate.ps1
   # On macOS/Linux:
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. (Optional) Configure environment variables:
   * Copy `.env.example` to `.env`.
   * Add your `GROQ_API_KEY` to run the real LangGraph LLM agent.
   * *Note: If no API key is provided, the backend automatically runs in **Simulation Mode** using a regex/heuristic-based NLP state model, so it is 100% interactive and functional out-of-the-box.*
5. Run the local backend test suite:
   ```bash
   python test_agent.py
   ```
6. Start the FastAPI development server:
   ```bash
   uvicorn main:app --reload
   ```
   The backend will be running on `http://localhost:8000`.

### 3. Frontend Setup
1. Open a new terminal and navigate to the `frontend` folder:
   ```bash
   cd frontend
   ```
2. Install NPM dependencies:
   ```bash
   npm install
   ```
3. Start the Vite React development server:
   ```bash
   npm run dev
   ```
   Open your browser and navigate to the URL shown (usually `http://localhost:5173`).

---

## Interactive Features to Test

1.  **AI Form Autocomplete**: Start typing "Sarah" or "Rajesh" in the **HCP Name** search field on the form. It will query the backend database and show autocomplete suggestions.
2.  **Conversational Logging**: In the **AI Assistant** chat on the right, type:
    > "I met with Dr. Sarah Connor today at 3 PM, discussed OncoBoost trials, she was positive, shared a brochure, and we agreed to follow up next week."
    *   Click the **Send/Log** button.
    *   The assistant will respond, showing the tools it called (e.g., `log_interaction_tool`).
    *   Watch the **Log HCP Interaction** form on the left fill out automatically!
3.  **Conversational Editing**: After logging, type in the chat:
    > "Actually, change the sentiment of my meeting with Dr. Connor to neutral."
    *   The assistant will update the database using the `edit_interaction_tool` and reflect it in the form.
4.  **Voice Note Simulation**: Click the **Summarize from Voice Note** button under Topics Discussed:
    *   Accept the consent prompt (regulatory requirement).
    *   A recording animation will pulse, simulating a voice note capture.
    *   It will automatically transcribe and summarize a realistic life sciences rep audio log, seeding the form fields.
5.  **AI suggested follow-ups**: If you log an interaction with a positive sentiment discussing trials, click "+ Add to Actions" under the AI Suggested Follow-ups at the bottom to append it to the follow-up text area.
6.  **Recent History**: Click **View History** at the top of the form panel to see a listing of all logged interactions. You can click **Edit** on any past record to load it back into the form.
