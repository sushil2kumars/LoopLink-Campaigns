# Tech Notes — LoopLink Campaigns

## The Six Decisions

### 1. Validation — both, server authoritative
Shared `validators.py` + `OFFER_SCHEMAS` consumed by serializers (server) and exposed to drive client form rendering. Client gives instant feedback; server re-validates every write. To prevent schema drift, the server injects the client UI schema dynamically via `build_client_schemas()`. Additionally, HTML form submissions (strings) are correctly coerced to their Python types (e.g., `float`, `int`) via `coerce_offer_params()` before hitting the database.

### 2. Lifecycle in code
Pure state machine (`LEGAL_TRANSITIONS` dict in `lifecycle.py`) with no DB coupling; `allowed_actions(status)` is serialized into every detail response so the UI offers exactly what the server permits. Transitions only happen in `services.transition_campaign` inside a transaction. Note: A `draft → ended` transition is implemented and explicitly allowed, which supports aborting campaigns before launch.

### 3. Stale state
Optimistic concurrency via `version` + `select_for_update`. Editor sends `expected_version`; if someone launched/ended meanwhile, the version mismatches and the save returns `409`. The transition wins; the stale edit is rejected with a reload prompt. To eliminate TOCTOU (time-of-check to time-of-use) race conditions, all field updates go through `services.update_campaign_fields` so the version check happens *inside* the database lock.

### 4. Distribution link / QR
Encodes only an opaque `public_token`; deliberately hides PK, status, offer internals, and counts. Public page resolves by token: invalid → 404; resolves-but-not-live → non-live state renderer (no offers). No independent TTL.

### 5. Identity without auth
Accept email or phone, unverified. Normalize (trim+lowercase email; strip non-digits/+ for phone). Dedup enforced by a DB unique constraint on `(campaign, identity_norm)`; service catches `IntegrityError` and returns the existing enrollment as "recognized."

### 6. One model, two audiences
Internal serializer exposes everything (version, status, params, counts, allowed_actions); public serializer exposes a shopper-safe projection keyed on liveness and never leaks internal/identity data. Boundary drawn in `serializers/` + `public_views.py`.

## What Was Cut for Time

- **Offer reordering UI** — position field exists but no drag-and-drop in builder
- **Audit log of transitions** — no `CampaignEvent` model
- **Rate-limiting** on the public enroll endpoint
- **i18n** — all text is hardcoded English
- **Full a11y pass** — basic semantics but no comprehensive audit
- **Live enrollment count polling** in the builder detail view

## How to Exercise the Flows

### Prerequisites

Run the full stack via Docker Compose:

```sh
docker compose -p looplink up --build -d && \
docker compose -p looplink exec web python manage.py migrate && \
docker compose -p looplink --profile dev up -d webpack
```

Open **http://localhost:8000/builder/** in your browser.

---

### Flow 1 — Happy path: draft → live → shopper enrolls

1. Click **New Campaign**. Fill in a name, set `starts_at` to now and `ends_at` to
   next week. Click **Create**.
2. On the detail page, select offer type `Product % Discount`, enter `percent=10`
   and `applies_to=Coffee`. Click **Add Offer**.
3. Click **Launch** in the Actions panel. Status changes to **Live**.
4. Click **Distribute**. Copy the link or scan the QR code.
5. Open the link in a browser or phone. Enter an email address. Click **Enroll**.
   You see *"You're in!"* and the offer values rendered.
6. Reload and submit the **same email** again. You see
   *"Welcome back — you're already enrolled"*. No duplicate is created
   (the Enrollments count on the list page stays at 1).

---

### Flow 2 — Blocked action: launching an invalid campaign

1. Create a new campaign with **no window set** (leave both date fields blank).
2. Do **not** add any offers.
3. Click **Launch**.
4. The server rejects it — you stay on the detail page with errors:
   - *"starts\_at: Required."*
   - *"ends\_at: Required."*
   - *"offers: At least one offer required."*
5. Campaign status is still **Draft** — no transition occurred.

Second blocked-action example: set `ends_at` to yesterday, add one offer, click
**Launch**. Server rejects with *"Window already in the past."*

Third blocked example: set `ends_at` before `starts_at` and click **Save Changes**
(not even Launch). Server rejects immediately with *"Must be after starts\_at."*

---

### Flow 3 — Non-live scan: draft or ended campaign link

A campaign's public link always resolves (it 404s only for unknown tokens). What
the shopper page shows depends entirely on status:

1. Create a campaign but leave it in **Draft**. Visit `/c/<public_token>/` directly
   (find the token in the Django admin at `/admin/campaigns/campaign/`).
   You see: *"This campaign is not available yet."* — no offers, no enroll form.
2. Launch a campaign, open its public link and enroll. Then back in the builder,
   click **End**. Revisit the same public URL.
   You see: *"This campaign has ended."* — no offers, no form.
3. Visit `/c/00000000-0000-0000-0000-000000000000/`.
   You get a **404** — unknown token.

---

### Flow 4 — Stale-state detection

1. Open a draft campaign detail in **two browser tabs**.
2. Tab A → click **End** → campaign is now Ended (version bumped).
3. Tab B → click **Launch** (form still embeds the old version number).
4. Server responds with **HTTP 409 Conflict** and JSON body
   `{"_": "Campaign changed since you loaded it. Reload."}`
5. In the builder UI, the page renders an error banner: *"Campaign changed since
   you loaded it. Reload."* — no transition occurred. The user must refresh to
   get the latest version.

Same protection applies to edits: if Tab A saves the campaign (PUT
`/api/internal/campaigns/<pk>/` with `expected_version=T1`) while Tab B already
launched the campaign (bumping it to T2), Tab B's save fails with the same 409
and reload prompt. The transition always wins; the stale edit is always rejected.

The version check happens **inside** the `select_for_update` lock in
`services.update_campaign_fields`, eliminating any TOCTOU race window between
reading the version and writing the update.

---

## AI Tool Usage

This implementation was built by an AI pair-programmer (Kilo) working from the implementation plan document. The AI created the campaigns app structure, serializers, API views, builder/shopper views/templates, and test suite. Human review of AI output focused on:
- URL pattern ordering to avoid slug vs literal conflicts
- Import hygiene (removing unused/redundant imports)
- Ensuring the test settings used SQLite for environments without PostgreSQL

## Next Steps

1. Add authentication middleware for the builder routes
2. Add rate-limiting on the public `/enroll/` endpoints
3. Evaluate encryption for stored PII (`identity_raw`)
