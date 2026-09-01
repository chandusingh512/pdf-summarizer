# PDF Summarizer AI — Features

## Current Features (MVP)

### Core
- [x] Upload PDF via drag-and-drop or file picker
- [x] Extract text from PDF using PyMuPDF
- [x] AI-powered summarization using Google Gemini 3.6 Flash (free tier)
- [x] Four summary modes: Quick, Detailed, Bullet Points, Custom Question
- [x] Copy summary to clipboard
- [x] Download summary as .txt file
- [x] Start a new summary without page reload

### Usage & Limits
- [x] Free tier: 3 summaries per day (tracked by IP)
- [x] Max file size: 50 MB
- [x] Max pages (free): 20 pages per PDF
- [x] Live usage counter in navigation bar
- [x] Friendly limit-reached error message

### UI / UX
- [x] Full glassmorphism design with glass panels, blurred backgrounds, gradient blobs
- [x] Light / Dark mode toggle (persisted in localStorage, respects OS preference)
- [x] Fully responsive (mobile < 400px, mobile, tablet, desktop, wide desktop 1400px+)
- [x] Animated progress ring with percentage (0%–100%)
- [x] Stage-by-stage step checklist during processing
- [x] Toast notifications for success and errors
- [x] Markdown rendering in summary output (bold, bullets, lists)
- [x] PDF metadata display (filename, pages, tokens used)
- [x] Landing page with hero, how-it-works, and pricing sections

### Backend
- [x] Flask REST API
- [x] SQLite usage tracking database
- [x] Temporary file cleanup after processing
- [x] Input validation (file type, size)
- [x] Graceful error handling with user-friendly messages
- [x] 2-minute request timeout on frontend

### Security
- [x] API key stored in .env (not in code or frontend)
- [x] .gitignore excludes .env, uploads, database
- [x] Uploaded PDFs deleted immediately after processing
- [x] No credentials exposed to the browser

---

## Planned Features

### Phase 2 — Monetisation
- [ ] Stripe Checkout integration for Pro tier ($9/month)
- [ ] User authentication (magic link email login)
- [ ] Pro tier: unlimited summaries, 200 pages, summary history
- [ ] Stripe webhook for payment confirmation

### Phase 3 — Enhancements
- [ ] Summary history page (saved past summaries)
- [ ] Multi-language support (summarize in user's language)
- [ ] PDF table and image extraction
- [ ] Batch upload (summarize multiple PDFs)
- [ ] Email summary delivery
- [ ] API access for developers

### Phase 4 — Growth
- [ ] Custom domain + SSL
- [ ] SEO optimisation (meta tags, sitemap, structured data)
- [ ] Analytics (privacy-friendly, e.g. Plausible)
- [ ] Product Hunt launch
- [ ] Social sharing of summaries

---

## Tech Stack

| Layer       | Technology              |
|-------------|-------------------------|
| Frontend    | HTML5, CSS3, Vanilla JS |
| Backend     | Python 3.12 + Flask     |
| AI          | Google Gemini 3.6 Flash |
| PDF Parsing | PyMuPDF                 |
| Database    | SQLite                  |
| Config      | python-dotenv           |

---

## Changelog

### 2026-08-31 — v0.1.0 (MVP)
- Initial release
- PDF upload + AI summarization
- Four summary types (quick, detailed, bullets, custom)
- Free tier with usage tracking (3/day)
- Glassmorphism dark UI
- Landing page with pricing section
- Fixed: switched from deprecated google-generativeai to google-genai SDK
- Fixed: updated model from gemini-2.0-flash to gemini-3.6-flash
- Fixed: fetch timeout + proper loading state management in frontend
- Fixed: markdown rendering in summary output
- Fixed: SSL certificate verification on corporate networks (truststore integration)
- Fixed: disabled Flask auto-reloader to prevent mid-request server restarts
- Added: end-to-end test suite (test_api.py) — 11 tests, all passing
- Added: fixed footer with developer credit (Chandu Singh) on all pages
- Added: light/dark mode toggle with smooth CSS transitions
- Added: glassmorphism redesign — glass panels, gradient blobs, blurred nav/footer
- Added: 5 responsive breakpoints (< 400px, mobile, tablet, desktop, wide 1400px+)
- Added: theme.js — persists preference, respects OS prefers-color-scheme
