# AI Code Review Assistant — Backend (FastAPI)

Upload or paste Python code and get back a full review: Pylint (code
quality), Bandit (security), Radon (complexity/maintainability), and an
optional AI-generated review (bugs, refactoring advice, naming
suggestions) — all combined into one quality score and a findings list.

## Scope note

This MVP covers **file upload / paste-code** review for Python files. The
doc's optional "GitHub repository URL" import and multi-language support
(JS, Java, C++) are intentionally left out of this pass — they're real
features but each is its own project (cloning + sandboxing a repo,
per-language linters), and bolting them on half-built would cost more
reliability than it's worth. The architecture (one `analysis.py`
orchestrator calling swappable `*_service.py` modules) is built so both
are straightforward to add later without a rewrite.

## What's implemented

- **Auth**: register / login (JWT)
- **Submit code**: paste a snippet (`POST /api/reviews/paste`) or upload
  one or more `.py` files (`POST /api/reviews/upload`)
- **Static analysis** (always runs, no API key needed):
  - Pylint — code quality issues, scored 0–10
  - Bandit — security vulnerabilities
  - Radon — cyclomatic complexity, maintainability index, function/class/line counts
- **AI review** (optional — needs `OPENAI_API_KEY`): bugs, security
  issues, code smells, performance improvements, best practices,
  refactoring suggestions, naming suggestions, and its own quality score
- **Overall quality score (0–100)**: blends the Pylint score, a Bandit
  issue penalty, and the AI's score when available
- **Review history**: list past reviews, view full detail, delete

If `OPENAI_API_KEY` is left blank, the app runs perfectly well without
it — you just get static-analysis results and no AI section. This is a
deliberate design choice, not a missing feature: it means the whole app
works out of the box with zero paid API keys, and AI review is a clean
add-on when you're ready.

## API summary

```
POST   /api/auth/register
POST   /api/auth/login
GET    /api/auth/me

POST   /api/reviews/paste     { "title": "...", "code": "..." }
POST   /api/reviews/upload    multipart form, field name "files" (repeatable)
GET    /api/reviews
GET    /api/reviews/{id}
DELETE /api/reviews/{id}
```

Full interactive docs at `/docs`.

---

## 1. Run it locally

```bash
cd codereview-backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env            # edit SECRET_KEY; add OPENAI_API_KEY if you want AI review

uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000/docs**.

## 2. Example flow (curl)

```bash
BASE=http://127.0.0.1:8000

curl -s -X POST $BASE/api/auth/register -H "Content-Type: application/json" -d '{
  "email": "dev@example.com", "password": "Passw0rd!", "full_name": "Dev User"
}'
TOKEN=$(curl -s -X POST $BASE/api/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=dev@example.com&password=Passw0rd!" | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
AUTH="Authorization: Bearer $TOKEN"

# Paste a snippet
curl -s -X POST $BASE/api/reviews/paste -H "$AUTH" -H "Content-Type: application/json" -d '{
  "title": "quicksort.py",
  "code": "def qs(l):\n    if len(l)<=1: return l\n    p=l[0]\n    return qs([x for x in l[1:] if x<p])+[p]+qs([x for x in l[1:] if x>=p])\n"
}'

# Or upload actual files
curl -s -X POST $BASE/api/reviews/upload -H "$AUTH" -F "files=@my_script.py"

# List your review history
curl -s $BASE/api/reviews -H "$AUTH"
```

Every response includes `quality_score`, the Pylint/Radon/Bandit numbers,
and a `findings` array mixing Pylint, Bandit, and (if configured) AI
findings — each tagged with `source` so the frontend can group them.

---

## 3. Deploy (Docker — recommended)

Same reasoning as before: pure-Python static-analysis tools (Pylint,
Bandit, Radon are all pure Python, no compiled extensions) make this
project much lower-risk to deploy than one with C-extension dependencies
— but the Docker setup is included anyway so the Python version is never
left to a host's auto-detection.

1. Push to GitHub.
2. Render → **New +** → **Blueprint** → connect the repo. It reads
   `render.yaml` automatically.
3. **If you want AI review**, add `OPENAI_API_KEY` in the Render
   dashboard's Environment tab (it's deliberately left as `sync: false`
   in `render.yaml` so it's never committed to your repo).

### ⚠️ Storage note

Same as the other backends in this series: Render's **free** plan wipes
the filesystem (and this SQLite DB) on every restart. Point
`DATABASE_URL` at a real Postgres instance (Render has a free tier) if
you want review history to actually persist.

---

## 4. Project structure

```
codereview-backend/
├── Dockerfile
├── render.yaml
├── requirements.txt
├── app/
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models/            # User, Review, ReviewFinding
│   ├── schemas/
│   ├── auth/
│   ├── routers/            # auth, reviews
│   └── services/
│       ├── pylint_service.py    # runs pylint, parses JSON output
│       ├── bandit_service.py    # runs bandit, parses JSON output
│       ├── radon_service.py     # uses radon's Python API directly
│       ├── ai_service.py        # optional OpenAI structured review
│       └── analysis.py          # orchestrates all four into one result
```

## 5. Note on this environment

Same honest caveat as the other projects in this series: no internet
access in this sandbox means I couldn't `pip install` or run this
end-to-end myself. What I *did* do differently this time: I verified via
web search that Pylint 4.0.6's `--output-format=json` still returns the
classic message shape my parser expects (Pylint deprecated but hasn't
yet removed this reporter), and that the OpenAI Python SDK's
`client.chat.completions.create(...)` call shape is unchanged in the
pinned v2.44.0. Every file passed `py_compile`. Your first
`uvicorn app.main:app --reload` — paste a snippet through `/docs` — is
the real test; send me any error and I'll fix it fast.
