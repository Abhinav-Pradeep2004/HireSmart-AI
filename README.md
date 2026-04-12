# HireSmart AI — XYZ Tech Hiring Platform

AI-powered hiring platform. Two portals:
- **Candidate portal** (`/app`) — browse XYZ Tech jobs, get ATS scores, tailor resume, apply
- **HR Admin portal** (`/admin`) — post jobs, manage pipeline, view analytics

## Stack
- **Frontend**: Next.js 14 (App Router), Tailwind CSS, shadcn/ui, Zustand, TanStack Query
- **Backend**: FastAPI (Python 3.11), Claude API, spaCy, Celery
- **Database**: Supabase (PostgreSQL + Storage)
- **Cache/Queue**: Upstash Redis
- **Hosting**: Vercel (frontend) + Railway (backend)

## Getting started
See `docs/setup.md` for full local dev setup.
