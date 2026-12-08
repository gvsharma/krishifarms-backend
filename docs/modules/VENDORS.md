# Vendors — husk buyers and rice brokers

Org-scoped directory of parties who **buy husk** from KrishiFarms, **broker rice**, or both. Separate from procurement `buyers` (mill/trader sale tickets) and from any rice-miller finder.

## API

| Method | Path | Permission |
|--------|------|------------|
| GET | `/vendors` | `vendors:read` |
| POST | `/vendors` | `vendors:create` |
| PATCH | `/vendors/{id}` | `vendors:update` |
| DELETE | `/vendors/{id}` | `vendors:delete` (soft delete) |

`org_id` is taken from the JWT only. Responses use the `APIResponse` envelope.

### Fields

| Field | Notes |
|-------|--------|
| `buys` | `husk`, `brokered_rice`, or `both` |
| `objective` / `objective_te` | Why they deal with us |
| `reliability` | `high`, `medium`, `low`, `unknown` |
| `payment_mode_id` | Active org payment mode (cash, UPI, bank, …) |
| `typical_rate_inr` | Optional INR per quintal, `NUMERIC(14,2)` / `Decimal`. JSON is a decimal **string** (`"850.50"`), not a float |
| `requirements` / `requirements_te` | Quality, lot size, bagging, variety |
| Contact | `name` / `name_te`, phones (10-digit), email, contact person, address, `village_id`, GSTIN |

### Search

`GET /vendors` filters:

- `q` — name, Telugu name, phones, email, contact, address, objective, requirements
- `buys=husk` includes `both`; `buys=brokered_rice` includes `both`; `buys=both` is exact
- `reliability`, `payment_mode_id`, `objective`, `requirements`, `is_active`
- `page`, `page_size` (max 100)

## RBAC

| Code | OWNER | MANAGER | SUPERVISOR |
|------|:-----:|:-------:|:----------:|
| `vendors:read` | ✅ | ✅ | ✅ |
| `vendors:create` / `update` | ✅ | ✅ | — |
| `vendors:delete` | ✅ | — | — |

Migration `044` seeds the permissions and grants them on existing organisations. New orgs pick them up from `SYSTEM_PERMISSIONS` via `scripts/seed.py`.

## Web

`/vendors` — searchable directory (EN/TE labels, INR rate). Linked from Operations and Settings → Master data.

OpenAPI: `docs/api/paths/vendors.yaml`, `docs/api/schemas/vendors.yaml`.
