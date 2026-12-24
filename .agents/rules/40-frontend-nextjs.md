---
trigger: glob
globs: frontend/**/*.{ts,tsx,css,js,jsx}
description: Next.js App Router + TypeScript + Tailwind + shadcn/ui rules for Motion-Node-Web (frontend/).
---

# Frontend Rules — Next.js + TypeScript (`Motion-Node-Web`)

## Stack Constraints
- Next.js App Router + TypeScript (`strict` mode) + Tailwind CSS + **shadcn/ui**.
- **Never** add Vite or a second UI component library.

## API & Types Boundary
- Keep all HTTP/network calls inside `lib/api/`. UI components call typed API client functions, never raw `fetch` directly.
- Derive/sync API TypeScript types from the backend OpenAPI `schema.yml` where available rather than duplicating response shapes by hand.
- Treat backend authorization as authoritative; frontend role checks are UX only.

## Domain & UX Standards
- Display device **online state**, **recording state**, and **upload/sync state** independently.
- Every async surface must have deliberate loading/skeleton, empty, and error states.
- Destructive actions (e.g. bulk session archive/delete) must require explicit confirmation.
- Accessible components and responsive layouts for both desktop and mobile.
