# Small Business Ops — MCP Server

An [MCP (Model Context Protocol)](https://modelcontextprotocol.io) server that gives AI agents the tools to run a small business's sales flow: browse the catalog, check stock, place orders, and charge via Pix. Built as the shared backend for a WhatsApp sales agent (Twilio + Claude API) — build once, reuse across every client business.

**The demo flow, in one chat:**

> "What pizzas do you have?" → `list_products`
> "I'll take 2 margheritas and a soda" → `check_availability` → `create_order`
> "How do I pay?" → `generate_payment_link` → Pix "copia e cola" code for the exact total

<!-- TODO: demo GIF of Claude Desktop chaining the tools -->

## Why MCP instead of a plain REST API?

The consumer of this API is a language model, not a frontend developer. That changes the design:

- **Discovery is the interface.** An MCP client (Claude Desktop, a Claude API agent) reads the tool list and descriptions at connect time and decides *on its own* when to call what. There is no client code to write per integration — the tool descriptions *are* the integration.
- **One server, many surfaces.** The same five tools serve Claude Desktop today and the WhatsApp agent later, with zero changes. A REST API would need a bespoke function-calling adapter for each.
- **Guardrails live server-side.** Prices come from the database, never from the model. Stock is checked and decremented atomically. The model literally cannot invent a discount.

## Architecture

```
┌─────────────────┐     MCP (stdio today,          ┌──────────────────────┐
│   MCP client    │      HTTP/SSE later)           │  smallbiz-mcp server │
│                 │ ─────────────────────────────▶ │                      │
│ Claude Desktop  │   get_business_info            │  FastMCP (Python)    │
│ WhatsApp agent  │   list_products                │  app/server.py       │
│ (Twilio+Claude) │   check_availability           │  app/tools/*         │
└─────────────────┘   create_order                 └──────────┬───────────┘
                      generate_payment_link                   │ SQLAlchemy
                                                              ▼
                     ┌──────────────────┐          ┌──────────────────────┐
                     │ Pix BR Code      │ ◀──────  │  PostgreSQL          │
                     │ (static, no PSP) │  totals  │  businesses/products │
                     │ or Mercado Pago  │          │  /orders             │
                     └──────────────────┘          └──────────────────────┘
```

Multi-tenant from day one: every tool takes a `business_id`, so one running server can back any number of client businesses.

## The five tools

| Tool | Purpose |
| --- | --- |
| `get_business_info(business_id)` | Hours, address, timezone — for "when are you open?" questions |
| `list_products(business_id, category=None)` | Active catalog, optionally filtered by category |
| `check_availability(business_id, product_id)` | Real-time stock check before ordering (`stock_qty = NULL` means untracked → always available) |
| `create_order(business_id, customer_phone, items)` | Validates items, reads prices server-side, locks rows and decrements stock atomically, snapshots name/price into the order |
| `generate_payment_link(order_id)` | Payment instructions for an order — idempotent, re-calls return the same code |

Deliberately capped at five for v1. Tool descriptions in [`app/server.py`](app/server.py) are written for the model, not for humans — MCP clients decide when to call a tool almost entirely from that text.

### Payments: static Pix for the demo

With `PIX_KEY` set, `generate_payment_link` hand-builds a **static Pix BR Code** (EMV Merchant Presented Mode + CRC16, ~40 lines, no PSP, no fees). The returned string is a "Pix copia e cola" — paste it into any Brazilian bank app, or render it as a QR code; it encodes the exact order total and an `ORDER<id>` reference.

Trade-off, accepted for the demo: a raw Pix key has no webhook, so the server never learns the payment happened — orders stay `pending` until confirmed manually. The production path (Mercado Pago Checkout Pro) is already implemented as the fallback when `PIX_KEY` is unset and `MERCADOPAGO_ACCESS_TOKEN` is set; switching to Mercado Pago's Pix API later adds automatic confirmation via webhook.

## Data model

```
Business   id, name, hours, address, timezone, payment_provider_keys (encrypted, future)
Product    id, business_id, name, description, price, category, stock_qty (NULL = untracked), active
Order      id, business_id, customer_phone, items (JSON snapshot), total, status, payment_link, created_at
```

## Getting started

Requires Python 3.11+, Docker, and Node (for the `mcpb` packer).

```bash
# 1. Postgres
cp .env.example .env        # fill in PIX_KEY if you want payment links
docker compose up -d

# 2. Dependencies + schema + demo data
pip install -r requirements.txt
alembic upgrade head
python scripts/seed_db.py   # seeds "Bella Napoli Pizzeria" (business_id 1) + 5 products

# 3. Run the MCP server (stdio)
python app/server.py
```

### Connecting to Claude Desktop / Claude app

The server ships as an [`.mcpb` bundle](https://github.com/anthropics/mcpb). Pack and install:

```bash
npx --yes @anthropic-ai/mcpb pack . small_business_ops.mcpb
```

Then install `small_business_ops.mcpb` through the Claude app's extensions/connectors settings. Repack + reinstall after any code change. Note: the installed bundle runs outside this folder and does not read `.env` — runtime config for the packaged server lives in the `env` block of [`manifest.json`](manifest.json).

Try it in chat (the demo business is id 1):

> "Using business_id 1 — what's on the menu, and is the soda in stock?"

## Project layout

```
app/
  server.py          # FastMCP wiring + tool registrations (descriptions live here)
  tools/             # one module per domain: business, products, orders, payments
  models/            # SQLAlchemy models: Business, Product, Order
  db.py              # engine + session factory
migrations/          # Alembic
scripts/seed_db.py   # demo pizzeria + 5 products
```

## Roadmap

- [x] Read-only tools (`get_business_info`, `list_products`)
- [x] Ordering (`check_availability`, `create_order`)
- [x] Payments (`generate_payment_link` — static Pix, Mercado Pago fallback)
- [ ] Full 5-tool conversation test loop in Claude Desktop
- [ ] Deploy to AWS ECS Fargate, switch transport stdio → HTTP/SSE (Flask)
- [ ] WhatsApp agent: Twilio webhook → Claude API with this server as tool source
- [ ] Per-business payment credentials (encrypted `payment_provider_keys`), webhook payment confirmation
