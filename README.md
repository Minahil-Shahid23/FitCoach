# FitCoach

AI-based real-time fitness trainer: live form feedback from your webcam, joint-level corrections and progress tracking. Final Year Project.

## Features

- Exercise setup with rep targets
- Live workout screen with rep counting and form cues
- Session summary and progress dashboard
- Coach chat
- Light and dark mode

> The screens currently run on sample data (`src/lib/data.ts`). Connecting them to the FastAPI backend (`backend` branch) is in progress.

## Tech stack

Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS 4.

## Run locally

```bash
npm install
npm run dev
```

Open http://localhost:3000.

With Docker: `docker compose up --build`.

## Project structure

```
src/app          pages
src/components   shared UI
src/lib          sample data and API helper
public/film      screenshots used in the walkthrough
```
