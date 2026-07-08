# Shopee Resi Manager — Phase 1 scaffold

This folder contains a minimal scaffold for Phase 1 (backend + frontend skeleton).

To set up (Windows):

1. Create a virtual environment and activate it:

   python -m venv venv
   .\venv\Scripts\activate

2. Install dependencies:

   pip install -r requirements.txt

3. Initialize the database:

   python -m backend.init_db

4. Run the app (this starts FastAPI + opens a pywebview window):

   python -m backend.main

Frontend scaffold is in `frontend/` — run `npm install` and `npm run dev` after navigating there, or build and place build output in `frontend/dist` for the desktop app to serve.
