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
## Evaluation

Tested on one guideline, ICH Q9(R1), using AI-drafted questions (`questions.csv`).

- Correct page in the top 5: 26 of 27 answerable questions
- Unanswerable questions refused: 5 of 5
- 3 questions failed to run and are not counted

To run it, start the backend, then run `python evaluate.py`.

## Known limitations

- Claim checks match words, numbers, modal words and product names, not meaning.
- Some answers are incomplete or wrong. In one test, the app said resource limits can justify less formality; the guideline says they should not.
- Tables get no special handling.
- Tested on only one document so far.