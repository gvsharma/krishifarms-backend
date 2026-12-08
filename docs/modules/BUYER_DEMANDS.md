# Buyer demand directory

People and firms **seeking to buy** paddy, husk, broken rice, other paddy waste, or corn. Separate from procurement `buyers` (mills and traders KrishiFarms sells to).

Migration `046` (`202506210046`), branched from main head `202506210043`. It does not depend on revisions `044` / `045`.

## API

| Method | Path | Permission |
|--------|------|------------|
| GET | `/buyer-demands` | `buyer_demands:read` |
| POST | `/buyer-demands` | `buyer_demands:create` |
| PATCH | `/buyer-demands/{id}` | `buyer_demands:update` |
| DELETE | `/buyer-demands/{id}` | `buyer_demands:delete` (soft delete) |

`org_id` comes from the JWT. Responses use `APIResponse`.

Owner has full CRUD. Manager can read, create, and update. Supervisor can read. Other roles have no access.

## Fields

| Field | Notes |
|-------|--------|
| `name` / `name_te` | Who is seeking |
| `phone` | Optional 10-digit Indian mobile |
| `contact_person`, `address`, `village_id`, `gstin`, `notes` | Same contact shape as procurement buyers |
| `is_active` | Inactive rows stay searchable when the filter is off |
| `commodities[]` | One or more of `paddy`, `husk`, `broken_rice`, `paddy_waste`, `corn` |
| `corn_condition` | `wet`, `dry`, or `both` — required on corn lines only |
| `quantity_quintals` | Optional `NUMERIC(12,2)`, returned as a decimal string |
| `requirement` / `requirement_te` | Optional free-text need on each commodity line |

Procurement buyers have no reliability or credibility field, so this directory does not add one.

## Search

- `q` — name (EN/TE), phone, contact, address, GSTIN, notes, requirement (EN/TE)
- `commodity` — seekers who want that commodity
- `corn_condition` — only with `commodity=corn`. `wet` and `dry` also match `both`. `both` is exact.
- `is_active`

Web directory: `/buyer-demands` (Operations nav for owner, manager, and supervisor).
