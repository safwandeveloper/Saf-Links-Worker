# Saf-Links-Worker

Private web app for managing, cleaning, and health-checking Gemini activation links.

## Features

- **Auto-Clean on Paste** — Strips usernames, dates, and labels (e.g. `gemini 18m 0.6$, [May 5, 2026 at 10:09 AM]`) from pasted text automatically, even for 1000+ links.
- **Duplicate Detection** — Identifies and removes duplicate links instantly.
- **24/7 Link Health Check** — Background scheduler checks all saved links every 30 minutes. Manual "Check All Now" button available.
- **One-Click Download** — Export cleaned links as a `.txt` file with 3-line spacing between each link.
- **Link Persistence** — Save links to a SQLite database. View status, search, and manage individually.
- **Dashboard** — Live stats showing total, active, and inactive link counts.

## Quick Start

```bash
# Install dependencies
pip install -e .

# Run the app
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Open http://localhost:8000 in your browser.

## Docker

```bash
docker build -t saf-links-worker .
docker run -p 8000:8000 -v saf-data:/app saf-links-worker
```

## API Endpoints

| Method   | Endpoint            | Description                                   |
|----------|---------------------|-----------------------------------------------|
| `GET`    | `/`                 | Web UI                                        |
| `POST`   | `/api/clean`        | Clean & de-duplicate pasted text              |
| `POST`   | `/api/save`         | Clean, de-duplicate & save links to DB        |
| `GET`    | `/api/links`        | List all saved links with status              |
| `GET`    | `/api/stats`        | Get total/active/inactive counts              |
| `POST`   | `/api/check-now`    | Trigger immediate health check on all links   |
| `GET`    | `/api/download`     | Download all saved links as clean `.txt`      |
| `DELETE` | `/api/links/{id}`   | Delete a single link                          |
| `DELETE` | `/api/links`        | Delete all links                              |

## Tech Stack

- **Backend**: FastAPI + SQLAlchemy (async) + SQLite
- **Health Checker**: APScheduler + httpx
- **Frontend**: Vanilla HTML/CSS/JS (dark theme)
