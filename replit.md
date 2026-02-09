# Replit Agent Guide

## Overview

This is an anonymous messaging Telegram bot built with Python. Users can generate unique links, share them, and receive anonymous messages from other users through the bot. The bot uses FSM (Finite State Machine) for managing conversation states and SQLite for persistent data storage.

**Core functionality:**
- Users get a unique link ID to share with others
- Anyone with the link can send anonymous messages to the link owner
- Anti-spam protection with a 30-second cooldown between messages
- A secret word mechanism (currently set to "схэбби") likely used for some access control
- Message history stored in SQLite

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Tech Stack
- **Language:** Python 3 with asyncio
- **Bot Framework:** aiogram v3 (async Telegram Bot API framework)
- **Database:** SQLite via aiosqlite (async SQLite driver)
- **State Management:** aiogram FSM with in-memory storage

### Bot Architecture
- **Dispatcher pattern:** Uses aiogram's `Dispatcher` with `MemoryStorage` for FSM state tracking. This means FSM states are lost on restart — acceptable for a simple bot but worth noting.
- **FSM States:** `SendAnon` state group with `waiting_text` state handles the flow of collecting anonymous message text from senders.
- **Anti-spam:** A simple in-memory dictionary (`last_send`) tracks the last send time per user with a 30-second cooldown (`SPAM_LIMIT`).

### Database Schema (SQLite)
- **`users` table:** Maps each `user_id` (Telegram user ID, primary key) to a `link_id` (unique text string, likely UUID) used for generating shareable anonymous message links.
- **`messages` table:** Stores anonymous messages with auto-incrementing `id`, `owner_id` (recipient), `sender_id` (anonymous sender), `text` content, and `time` (Unix timestamp).

### Key Design Decisions
1. **SQLite over Postgres:** Chosen for simplicity — no external database server needed. The bot is lightweight and single-instance. If scaling is needed, migration to Postgres would be straightforward since queries are simple.
2. **aiosqlite:** Async SQLite wrapper chosen to stay compatible with aiogram's async architecture without blocking the event loop.
3. **In-memory FSM storage:** Simple but not persistent across restarts. For a small bot this is fine; for production scale, Redis-backed storage would be better.
4. **UUID-based link IDs:** Each user gets a unique `link_id` (generated via `uuid`) that serves as their anonymous inbox identifier.

### Entry Point
- `main.py` — Contains all bot logic: database initialization, FSM states, bot handlers, and startup. This is a single-file application. As features grow, consider splitting into modules (handlers, database, models).

## External Dependencies

### Environment Variables
- `TOKEN` — Telegram Bot API token (required, obtained from @BotFather)

### Python Packages
- `aiogram` — Telegram Bot framework (v3)
- `aiosqlite` — Async SQLite database driver
- Standard library: `asyncio`, `uuid`, `time`, `os`

### Services
- **Telegram Bot API** — The bot communicates with Telegram's servers using the bot token
- **SQLite** — Local file-based database stored as `anon.db` in the project root

### No External APIs or Third-Party Services
The bot is self-contained with no external API calls beyond Telegram's Bot API.