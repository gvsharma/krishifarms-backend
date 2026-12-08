# Rice miller finder

Find mills that can take KrishiFarms paddy, and keep the terms we have actually seen.

Org-scoped. `org_id` comes from the JWT. Reads omit `deleted_at`. Money is `Decimal` / `NUMERIC(14,2)` and is returned as a decimal string (not a JSON float). Names and notes are bilingual EN/TE. Payment-term codes match procurement: `one_week`, `10_days`, `2_weeks`, `20_days`, `custom`.

## Tables (migration `044`)

| Table | What it stores |
|-------|----------------|
| `rice_millers` | Contact, GSTIN, village, payment terms, credibility rating (`unrated`–`excellent`) and score 0–100 |
| `rice_miller_paddy_acceptances` | Crop type and/or variety name (BPT 5204, Hamsa, …) |
| `rice_miller_moisture_bands` | Inclusive min/max moisture percent |
| `rice_miller_deduction_patterns` | Kind + basis. ₹ bases (`per_quintal`, `per_bag`, `flat`) use `amount_inr`. `percent` uses `rate_percent` only |
| `rice_miller_payments` | History. `received` = miller paid us. `paid` = we paid the miller. Amount must be > 0 |

Soft-deleting a miller also soft-deletes its child rows.

## API

| Method | Path | Permission |
|--------|------|------------|
| GET | `/rice-millers` | `rice_millers:read` |
| POST | `/rice-millers` | `rice_millers:create` |
| GET/PATCH | `/rice-millers/{miller_id}` | read / `rice_millers:update` |
| DELETE | `/rice-millers/{miller_id}` | `rice_millers:delete` |
| GET/POST | `…/paddy-types`, `…/moisture-bands`, `…/deduction-patterns`, `…/payments` | read / update |
| PATCH | child `/{row_id}` | `rice_millers:update` |
| DELETE | child `/{row_id}` | `rice_millers:delete` |

Search query params on the list:

| Param | Match |
|-------|--------|
| `q` | Name, Telugu name, phone, contact person |
| `paddy_type` | Variety name EN or TE |
| `crop_type_id` | Linked crop on an acceptance row |
| `moisture_pct` | A band where min ≤ value ≤ max. Millers with no band are excluded |
| `payment_terms` | Exact term code |
| `credibility_rating` | `unrated`, `low`, `fair`, `good`, `excellent` |
| `min_credibility_score` | Score greater than or equal |
| `village_id`, `is_active` | Exact |
| `sort` | `name`, `-name`, `credibility_score`, `-credibility_score` |

List rows include paddy labels, the overall moisture span, deduction count, and received/paid totals. Detail includes the child rows.

## RBAC

| Role | Access |
|------|--------|
| OWNER | read, create, update, delete |
| MANAGER | read, create, update |
| SUPERVISOR | read |

Mobile catalog maps read → `SETTINGS_VIEW` and create/update → `SETTINGS_MANAGE`.

## Web

`/rice-millers` search, and `/rice-millers/{id}` for contact, paddy, moisture, deductions, and payments. Linked from Operations nav, the dashboard admin cards, and Settings → Master data.
