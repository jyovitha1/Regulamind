# RegulaMind

AI-powered pharmaceutical regulatory intelligence platform.

## Milestone 1

The repository and runnable backend/frontend shells are initialized.

### Backend

```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

API documentation: http://localhost:8000/docs

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

## Milestone 2

The document library now separates upload from processing. After uploading a PDF,
use `POST /api/documents/{document_id}/process` or the **Process** action in the
document library to chunk, classify, and index it for retrieval.

## Running with Docker

```powershell
Copy-Item .env.example .env
docker compose up --build
```

The frontend is available on port 5173 and the backend API on port 8000. Populate
`.env` locally; never commit real API keys or credentials.

## Engineering status

- Backend and frontend unit/component suites are automated.
- Hybrid retrieval unit and API coverage is included.
- Playwright browser smoke/E2E tests are included.
- CI runs backend tests, frontend tests/lint/build, and Playwright.
- Claim verification, regulatory source lifecycle/workflows, production
  validation, and external-source synchronization remain separate domain/program
  work rather than features that can be safely inferred or marked complete.
