# LocalSwap — Skill Bartering Platform

A full-stack monorepo application for bartering skills and services.

## Tech Stack

- **Frontend**: React (Vite) + React Router + Vanilla CSS
- **Backend**: Python / Django + Django REST Framework
- **Database**: MongoDB (via PyMongo)

## Project Structure

```
Local Swap/
├── frontend/          # React app (Vite)
├── backend/           # Django REST API
│   ├── localswap/     # Django project settings
│   ├── users/         # User profiles & categories
│   ├── exchanges/     # Skill exchanges
│   ├── messages_app/  # Chat messaging
│   ├── skillloops/    # Circular skill exchanges
│   └── seed_data.py   # Database seed script
└── README.md
```

## Prerequisites

- Node.js 18+
- Python 3.10+
- MongoDB running on localhost:27017

## Quick Start

### 1. Backend Setup

```bash
cd backend
pip install -r requirements.txt
python seed_data.py        # Seed the database
python manage.py runserver  # Starts on http://localhost:8000
```

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev                # Starts on http://localhost:5173
```

### 3. Open the App

Visit **http://localhost:5173** in your browser.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/users/` | List all users |
| GET | `/api/users/me/` | Current user |
| GET | `/api/categories/` | Skill categories |
| GET | `/api/exchanges/` | User exchanges |
| GET | `/api/conversations/` | Chat conversations |
| GET | `/api/conversations/:id/messages/` | Chat messages |
| POST | `/api/conversations/:id/messages/` | Send message |
| GET | `/api/skillloops/` | Skill loops |
| GET | `/api/skillloops/stats/` | Loop statistics |
