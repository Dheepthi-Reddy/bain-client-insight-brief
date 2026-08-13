# Client Insight Brief

## Live URLs hosted on Render

- **Frontend:** https://client-insight-brief-web.onrender.com/
- **Backend API:** https://client-insight-brief-api.onrender.com

## Running locally

### Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

uvicorn app.main:app --reload
```

Backend runs at `http://localhost:8000`. Interactive API docs at `/docs`.

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Frontend runs at `http://localhost:5173`.

### With Docker (backend)

```bash
cp backend/.env.example backend/.env   # add the keys first
docker compose up --build
```

## Document export

Each brief can be exported directly from the app in three formats, for different sharing needs:

- **PDF** — for sending as-is
- **PPTX** — for presenting directly in a client meeting
- **DOCX** — for adding additional notes before sending

## Future scope

- Direct email sending of the exported document from within the app, rather than requiring a manual download-then-send step.