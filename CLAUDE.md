# Small Business Ops — MCP Server

MCP (Model Context Protocol) server that exposes tools for managing small business operations: catalog, orders, availability, and payment links. Designed to be the shared backend layer for a WhatsApp sales agent (Twilio + Claude API) — build once, reuse across every client.

## Stack

- **Language:** Python 3.11+
- **Framework:** Flask (HTTP transport for MCP, using SSE or streamable HTTP)
- **MCP SDK:** [Python MCP SDK](https://github.com/modelcontextprotocol/python-sdk) — check current version/docs before starting, this evolves fast
- **Database:** PostgreSQL (local via Docker for dev, managed Postgres — e.g. RDS — in production)
- **Payments:** Stripe or Mercado Pago (pick one to start; Mercado Pago if targeting Brazilian small businesses)
- **Deployment target:** AWS ECS Fargate (reuse existing Terraform pattern from `aws-landing-page`)

## Data Model (multi-tenant from day one)

```
Business
  id, name, hours, address, timezone, payment_provider_keys (encrypted)

Product
  id, business_id, name, description, price, category, stock_qty (nullable), active

Order
  id, business_id, customer_phone, items (json), total, status, payment_link, created_at
```

## MCP Tools (v1 — keep to 5, no more)

| Tool                                               | Purpose                         | Notes                         |
| -------------------------------------------------- | ------------------------------- | ----------------------------- |
| `get_business_info(business_id)`                   | Returns hours, address, contact | Read-only                     |
| `list_products(business_id, category=None)`        | Returns catalog                 | Filterable                    |
| `check_availability(business_id, product_id)`      | Stock/slot status               | Real-time check before order  |
| `create_order(business_id, customer_phone, items)` | Creates an order record         | Returns `order_id`, `total`   |
| `generate_payment_link(order_id)`                  | Generates payment URL           | Calls Stripe/Mercado Pago API |

**Critical:** tool descriptions must be explicit and unambiguous — MCP clients (like Claude) decide when to call a tool almost entirely based on its description text. Vague descriptions = tools that never get called or get called wrong.

## Project Structure

```
smallbiz-mcp/
├── app/
│   ├── __init__.py
│   ├── server.py              # Flask app + MCP server wiring
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── business.py        # get_business_info
│   │   ├── products.py        # list_products, check_availability
│   │   ├── orders.py          # create_order
│   │   └── payments.py        # generate_payment_link
│   ├── models/
│   │   ├── __init__.py
│   │   ├── business.py
│   │   ├── product.py
│   │   └── order.py
│   ├── db.py                  # Postgres connection setup
│   └── config.py              # env vars, API keys
├── tests/
│   └── test_tools.py
├── scripts/
│   └── seed_db.py             # seed sample business + products for local testing
├── .env.example
├── requirements.txt
├── README.md
└── PROJECT_PLAN.md            # this file
```

## Build Order (steps)

- [ ] **Step 0** — Set up Flask project skeleton, install MCP Python SDK, confirm transport choice (stdio for local testing, HTTP/SSE for deployed version)
- [ ] **Step 1** — Define data models + Postgres schema, write `seed_db.py` with 1 fake business (e.g. a pizzeria) and 5 sample products
- [ ] **Step 2** — Implement `get_business_info` and `list_products` (read-only tools first — easiest to test)
- [ ] **Step 3** — Implement `check_availability` and `create_order`
- [ ] **Step 4** — Implement `generate_payment_link` (start with Stripe/Mercado Pago sandbox/test mode)
- [ ] **Step 5** — Local testing loop: connect server to Claude Desktop's MCP config, manually test each tool via chat
- [ ] **Step 6** — Write proper README (architecture diagram, why MCP over plain REST, GIF of Claude Desktop using it)
- [ ] **Step 7** — Deploy to ECS Fargate, wire up HTTP/SSE transport, test remotely
- [ ] **Step 8** — Connect to actual WhatsApp agent (Twilio webhook → Claude API with this MCP server as tool source)

## Testing Checklist (Step 5)

- [ ] `get_business_info` returns correct hours/address for seeded business
- [ ] `list_products` filters correctly by category
- [ ] `check_availability` correctly reflects stock changes
- [ ] `create_order` persists order and returns valid `order_id`
- [ ] `generate_payment_link` returns a working sandbox payment URL
- [ ] Claude Desktop can chain tools naturally (e.g. "what pizzas do you have?" → `list_products` → "I want 2 margheritas" → `create_order` → `generate_payment_link`)

## Notes / Decisions Log

- Multi-tenancy handled via `business_id` param on every tool call (not per-server-instance) — keeps one server instance serving all clients.
- Resources vs Tools: starting with everything as tools for v1. Consider exposing `list_products` as an MCP _resource_ later for passive browsing use cases.
- Payment provider keys should be encrypted at rest, never logged, never passed as plain params through tool calls beyond what's needed.
- All code, comments, docs, and seed/demo data must be written in English — even though the target market is Brazil (Mercado Pago, WhatsApp), keep the codebase itself English-only for consistency.
- Transport: stdio for local testing via Claude Desktop (launched as a subprocess, registered in `claude_desktop_config.json`). The Flask/SSE HTTP transport is only needed later, at Step 7 (ECS Fargate deploy).
