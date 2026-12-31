# LocalSwap — Skill Bartering Platform

A full-stack community skill-bartering web application where neighbours discover each other's skills, propose and manage skill exchanges, chat in real time, and share updates in a local community hub.

---

## Features

- **Authentication & Route Protection**
  - Email & password registration and login with PBKDF2 password hashing and 7-day Bearer token sessions stored in MongoDB (`auth_tokens`).
  - Protected app routes with automatic redirect to `/login` when unauthenticated or when a session expires.
- **Explore & Discovery (`/`)**
  - Browse community members with real-time search by name, skill, bio, or location.
  - Filter by skill category, experience level, or saved bookmarks, and sort by rating, distance, swap count, or name.
  - Bookmark users, open their public profile, start a chat, or propose a skill swap.
- **My Exchanges (`/exchanges`)**
  - Full exchange lifecycle: `pending`, `in_progress`, `scheduled`, `completed`, `rejected`, and `cancelled`.
  - Accept or decline incoming requests, cancel active/pending exchanges, schedule and confirm sessions, mark swaps completed, and submit star ratings & reviews.
  - Integrated exchange chat with file/image attachments and meetup area lookup.
- **Messages (`/messages`)**
  - Participant-scoped 1-on-1 conversations with unread counts, read-status tracking, message search, attachment sharing, message deletion, and periodic polling for new messages.
- **Community Hub (`/community`)**
  - Create, edit, and delete posts (Discussions, Events, Showcase) with image uploads.
  - Like/unlike posts, add/delete comments, search and sort posts (`Most Recent`, `Most Popular`), RSVP to upcoming community events, and view top contributors.
- **Profile & Public Profiles (`/profile`, `/user/:id`)**
  - Edit public details, location & barter radius, offered/wanted skills, privacy & notification toggles, and crop/upload profile photos (`react-easy-crop`) or pick from predefined avatars.
  - View live exchange statistics, completed barters, posts, photos, and reviews on public profiles.
- **Notifications & Global Actions**
  - Top bar notifications dropdown with unread badge and mark-as-read actions for exchange requests, acceptances, messages, post likes, comments, and reviews.
  - Global `+ New Exchange Request` modal and instant search bar.
- **Skill Loops (`/skill-loops`)**
  - Circular 2-to-5-person skill exchange matching powered by `sentence-transformers/all-MiniLM-L6-v2` (384-d cached embeddings), deterministic alias/compatibility rules, Tarjan's SCC pruning, bounded DFS cycle discovery, and bottleneck-weighted scoring.
  - Full proposal lifecycle (`proposed`, `pending`, `accepted`, `rejected`, `expired`, `invalidated`) with atomic participant commitment locking and crash recovery.
  - Full exchange lifecycle (`ACTIVE`, `IN_PROGRESS`, `AWAITING_CONFIRMATION`, `COMPLETED`, `DISPUTED`, `CANCELLED`), per-participant progress tracking, completion confirmations, dispute reporting, exchange history, and deduplicated notifications.
- **Responsive Design & Transitions**
  - Responsive across desktop, tablet, and mobile (collapsible sidebar drawer, mobile chat navigation, slide-over detail panels) with smooth page transitions powered by Motion (`motion/react`).

---

## Tech Stack

- **Frontend:** React 19, Vite 8, React Router v7, Motion (`motion/react`), Axios, `react-easy-crop`, `react-icons`, Vanilla CSS
- **Backend:** Python, Django, Django REST Framework, `django-cors-headers`, `python-dotenv`, `sentence-transformers` (`all-MiniLM-L6-v2`), `numpy`
- **Database:** MongoDB (via PyMongo)

---

## Project Structure

```text
Local Swap/
├── backend/
│   ├── localswap/          # Django settings, root URLs, MongoDB connection (db.py)
│   ├── users/              # Auth (register/login/logout), profiles, bookmarks, notifications, categories
│   ├── exchanges/          # Skill exchange lifecycle, scheduling, reviews
│   ├── messages_app/       # Conversations, messages, read status, attachments
│   ├── community/          # Posts, likes, comments, events, contributors, image uploads
│   ├── skillloops/         # Circular skill exchange matching, proposals, exchanges, recovery, and tests
│   ├── media/              # Uploaded images (community & avatars)
│   ├── seed_data.py        # MongoDB seed script
│   └── requirements.txt    # Python dependencies
├── frontend/
│   ├── public/             # Static assets (category illustrations, predefined avatars)
│   └── src/
│       ├── animations/     # Shared Motion page transition variants
│       ├── components/     # Layout (AppLayout, Sidebar, TopBar), PageTransition, Modals
│       ├── context/        # AuthContext & ToastContext
│       ├── pages/          # Explore, MyExchanges, Messages, Community, SkillLoops, Profile, PublicProfile, Login, Register
│       ├── services/       # Centralized Axios API client (api.js)
│       └── utils/          # Image cropping utility
└── README.md
```

---

## Prerequisites

- **Node.js** 18+
- **Python** 3.10+
- **MongoDB** running locally on `mongodb://localhost:27017` (or a custom `MONGO_URI`)

---

## Environment Variables

Optional `.env` configuration in `backend/`:

```env
MONGO_URI=mongodb://localhost:27017
MONGO_DB_NAME=localswap_db
SECRET_KEY=your-django-secret-key
DEBUG=True
```

Optional `.env` configuration in `frontend/`:

```env
VITE_API_BASE=/api
```

*(By default, Vite proxies `/api` and `/media` to `http://localhost:8000` in `frontend/vite.config.js`.)*

---

## Quick Start

### 1. Backend Setup

```bash
cd backend
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS / Linux:
# source venv/bin/activate

pip install -r requirements.txt
python seed_data.py        # Populate MongoDB with initial demo data
python manage.py runserver  # Starts API on http://localhost:8000
```

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev                # Starts app on http://localhost:5173
```

### 3. Production Build (Frontend)

```bash
cd frontend
npm run build
```

### 4. Testing (Backend)

```bash
cd backend
.\venv\Scripts\python.exe manage.py check
.\venv\Scripts\python.exe manage.py test skillloops
```

### 5. Open the App

Visit **http://localhost:5173** in your browser.

---

## Demo Login Credentials

If you seeded the database (or are using the seeded users), you can sign in with any of the following accounts or register a new one at `/register`:

| Name | Email | Password |
|---|---|---|
| Maria Garcia / soham chavan | `maria@example.com` | `password123` |
| James Miller | `james@example.com` | `password123` |
| Priya Patel | `priya@example.com` | `password123` |
| Robert Johnson | `robert@example.com` | `password123` |
| Sarah Lee | `sarah@example.com` | `password123` |
| Amir Hassan | `amir@example.com` | `password123` |
| Marcus Johnson | `marcus@example.com` | `password123` |
| Sarah Chen | `sarahchen@example.com` | `password123` |
| Li Wei | `li@example.com` | `password123` |
| Elena Rossi | `elena@example.com` | `password123` |

*(Tip: Sign in with two different accounts in normal and incognito browser windows to test live 2-user swaps, notifications, and messaging.)*

---

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/register/` | Register a new user account |
| `POST` | `/api/auth/login/` | Authenticate and receive a Bearer token |
| `POST` | `/api/auth/logout/` | Revoke the current Bearer token |

### Users, Categories & Notifications
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/users/` | List/search/filter/sort users (`q`, `category`, `skill`, `level`, `location`, `bookmarked`, `sort`) |
| `GET` | `/api/users/<id>/` | Get public profile, stats, and reviews |
| `GET` / `PATCH` | `/api/users/me/` | Get or update the authenticated user's profile |
| `POST` | `/api/users/<id>/bookmark/` | Toggle bookmark on a user |
| `GET` | `/api/categories/` | List all skill categories |
| `GET` | `/api/notifications/` | List notifications and unread count |
| `PATCH` | `/api/notifications/<id>/read/` | Mark a notification as read |
| `POST` | `/api/notifications/read-all/` | Mark all notifications as read |

### Exchanges & Reviews
| Method | Endpoint | Description |
|---|---|---|
| `GET` / `POST` | `/api/exchanges/` | List user exchanges or create a new swap request |
| `GET` / `PATCH` | `/api/exchanges/<id>/` | Get details or perform lifecycle actions (`accept`, `reject`, `cancel`, `schedule`, `confirm_appointment`, `complete`) |
| `POST` | `/api/exchanges/<id>/review/` | Submit a rating (1–5) and review for a completed exchange |

### Conversations & Messages
| Method | Endpoint | Description |
|---|---|---|
| `GET` / `POST` | `/api/conversations/` | List user conversations or start/fetch a 1-on-1 conversation |
| `GET` / `POST` | `/api/conversations/<id>/messages/` | List messages (marks incoming as read) or send a message |
| `DELETE` | `/api/conversations/<id>/messages/<msg_id>/` | Delete own message |

### Community Hub
| Method | Endpoint | Description |
|---|---|---|
| `GET` / `POST` | `/api/community/posts/` | List/search/sort posts or create a post |
| `PATCH` / `DELETE` | `/api/community/posts/<id>/` | Edit or delete own post |
| `POST` | `/api/community/posts/<id>/like/` | Toggle like on a post |
| `GET` / `POST` | `/api/community/posts/<id>/comments/` | List or add comments on a post |
| `DELETE` | `/api/community/comments/<comment_id>/` | Delete own comment |
| `GET` | `/api/community/events/` | List upcoming community events |
| `POST` | `/api/community/events/<id>/rsvp/` | Toggle RSVP on an event |
| `GET` | `/api/community/contributors/` | List top community contributors |
| `POST` | `/api/community/upload/` | Upload an image file to `media/community/` |

### Skill Loops
| Method | Endpoint | Description |
|---|---|---|
| `GET` / `POST` / `PATCH` | `/api/skillloops/profile/` | Retrieve, initialize, or update Skill Loop profile |
| `PUT` | `/api/skillloops/profile/teach-skills/` | Update teaching skills |
| `PUT` | `/api/skillloops/profile/learn-skills/` | Update learning skills |
| `PUT` | `/api/skillloops/profile/availability/` | Update weekly availability slots |
| `PATCH` | `/api/skillloops/profile/status/` | Activate or pause Skill Loop participation |
| `POST` | `/api/skillloops/discover/` | Discover 2-to-5-person Skill Loop candidates |
| `GET` | `/api/skillloops/candidates/` | List discovered candidates |
| `GET` | `/api/skillloops/candidates/<loop_id>/` | Get candidate details |
| `GET` | `/api/skillloops/proposals/` | List Skill Loop proposals for the current user |
| `GET` | `/api/skillloops/proposals/<proposal_id>/` | Get proposal details |
| `POST` | `/api/skillloops/proposals/<proposal_id>/accept/` | Accept a proposal |
| `POST` | `/api/skillloops/proposals/<proposal_id>/reject/` | Reject a proposal |
| `GET` | `/api/skillloops/exchanges/` | List active or historical exchanges (`scope=all\|active\|history`) |
| `GET` | `/api/skillloops/exchanges/<exchange_id>/` | Get exchange details |
| `POST` | `/api/skillloops/exchanges/<exchange_id>/start/` | Mark participant contribution as started |
| `POST` | `/api/skillloops/exchanges/<exchange_id>/complete/` | Mark participant contribution as completed |
| `POST` | `/api/skillloops/exchanges/<exchange_id>/confirm/` | Confirm exchange completion |
| `POST` | `/api/skillloops/exchanges/<exchange_id>/dispute/` | Report an incomplete exchange (`DISPUTED`) |
| `POST` | `/api/skillloops/exchanges/<exchange_id>/cancel/` | Cancel an active/in-progress exchange |
| `GET` | `/api/skillloops/stats/` | Get completed loop statistics |

---

## MongoDB Collections

`users`, `auth_tokens`, `categories`, `exchanges`, `conversations`, `messages`, `reviews`, `notifications`, `community_posts`, `community_comments`, `community_events`, `community_contributors`, `swap_profiles`, `skill_embeddings`, `loop_proposals`, `loop_exchanges`, `loop_disputes`, `swap_events`.
