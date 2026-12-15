# CourseMind

Before exams I always end up jumping between slide PDFs, 2 hour lecture videos and old question papers.
So I made CourseMind. You put all your course stuff in one place and it turns it into notes,
flashcards, quizzes and a practice viva.

The main thing: every note shows where it came from. Click the small tag next to a point and it
opens that exact page of the PDF (with the line highlighted), or plays the lecture video from that exact second.
So you can always check it yourself.

## What it does

- **Sources** - add a YouTube lecture link or upload PDFs (slides, notes, even scanned handwritten pages)
- **Notes** - your course gets split into topics and you get short notes for each one, with a source tag on every point
- **Flashcards** - made along with the notes. Easy cards come back less often, hard ones come back sooner
- **Ask** - ask anything about the course. It only answers from your own material and shows where each line came from
- **Past papers** - upload old exam papers. It pulls out every question and shows which topics get asked the most
- **Quiz** - a fresh quiz in the style of your past papers. Short answers get checked with feedback
- **Viva** - 5 questions on a topic, like an oral exam. It goes deeper when you answer well. You can type or speak

## How it works

- When you add something, it goes into a job queue. Background workers pick up the jobs one by one.
- PDFs get read page by page and cut into small pieces. Each piece remembers its page and where on the page it was.
- For videos it uses the YouTube captions. If a video has none, Gemini watches it and writes them.
- Every piece gets saved in Postgres along with an embedding, so it can be searched by meaning and by keywords.
- For notes, Gemini first groups the pieces into topics, then writes notes for each topic and says which
  pieces every point came from. Anything that doesn't point to a real piece gets thrown away.
- When you click a source tag, the backend draws a box around that piece on the PDF page (with PyMuPDF)
  and sends the page back as an image. For videos it just opens the video at the right second.

The job queue is just a table in Postgres. Workers grab jobs with `FOR UPDATE SKIP LOCKED`, so two workers
never get the same job. Jobs send a heartbeat while running, so if a server dies in the middle, another worker
picks the job up again.

Gemini's free plan only gives around 20 requests a day per model. So the app keeps a list of models and
switches to the next one when one runs out or is too busy. If all of them are out, jobs just wait for the
limit to reset and carry on by themselves.

## Built with

- Python, FastAPI
- Streamlit for the frontend
- Supabase (Postgres + pgvector, login, file storage)
- Google Gemini
- Docker, hosted on Render

## Running it yourself

You need Python 3.12+, [uv](https://docs.astral.sh/uv/), a Supabase account and a Gemini API key.
All of these are free.

**1. Supabase setup**

- Make a new project
- Project Settings > Database > reset the database password (letters and numbers only is easiest)
- Click **Connect** at the top, choose **Session pooler** and copy the connection string
- Project Settings > API Keys, copy the publishable key and the secret key
- Authentication > Sign In / Providers, turn off **Confirm email**

**2. Gemini key**

Go to aistudio.google.com, click **Get API key** and make one. Don't add billing and it stays free.

**3. Backend**

```bash
cd api
cp .env.example .env
```

Put your keys in `api/.env`, then:

```bash
uv sync
uv run python -m app.setup_db
uv run uvicorn app.main:app --port 8000
```

`setup_db` makes the tables and the storage bucket. You only run it once.

**4. Frontend**

Open a second terminal and keep the backend running in the first one.

```bash
cd ui
cp .env.example .env
```

Put your Supabase URL and publishable key in `ui/.env`, then:

```bash
uv sync
uv run streamlit run app.py
```

Now open http://localhost:8501, make an account and add your first course.

**Putting the backend online (optional)**

So you don't have to keep the backend running on your laptop, it can run for free on [Render](https://render.com).
The repo already has a `Dockerfile` (in `api/`) and a `render.yaml` that tell Render how to run it.

- Sign in to Render with your GitHub account
- **New > Blueprint**, pick this repo, and Render reads `render.yaml`
- It asks for `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY` and `GEMINI_API_KEY`.
  Paste the same values as in `api/.env`
- Wait for the first deploy to finish, then copy the service URL (like `https://coursemind-api.onrender.com`)
- Put that URL as `API_URL` in `ui/.env`

Every push to GitHub deploys the new version by itself. The free plan sleeps after 15 minutes with no visits,
so the first click after a break takes about a minute. Jobs that were halfway done carry on when it wakes up,
because they are saved in the job queue.

Once it's online anyone could make an account and use up your Gemini requests. If you don't want that,
make your own account first, then in Supabase go to Authentication > Sign In / Providers and turn off
**Allow new users to sign up**.

**Tests**

```bash
cd api
uv run pytest
```

## Good to know

- Everything here runs on free plans. Nothing can charge you unless you add a card yourself.
- On Gemini's free plan, Google can use what you send to improve their models. Slides are fine, just don't upload anything private.

## Folders

```
api/              backend
  app/ingest/     reading PDFs and YouTube videos
  app/routes/     API endpoints
  app/jobs.py     the job queue
  app/llm.py      Gemini calls and model switching
  app/notes.py    topics, notes and flashcards
  app/search.py   search by meaning + keywords
  app/quiz.py     quizzes
  app/viva.py     the viva
ui/               frontend (Streamlit)
  app.py          login, course list and the section switcher
  api.py          talks to the backend and to Supabase login
  citations.py    source tags and the PDF page / video viewer
  views/          one file per section: sources, notes, ask, flashcards, papers, quiz, viva
```

## Things I want to add

- Coding practice questions that run against hidden test cases
- Sharing a course with friends
- The examiner talking back in the viva
