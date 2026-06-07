# Looplink Campaigns

A campaign management system with a robust REST API, a server-rendered internal builder dashboard (HTMX + Alpine + Tailwind), and mobile-friendly public shopper enrollment pages.

---

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) - System diagram and technical trade-off decisions
- [TECH_NOTES.md](TECH_NOTES.md) - Core design constraints, state machine logic, identity dedup, and cut scope

---

## Quick Start with Docker

```sh
docker compose -p looplink up --build -d && \
docker compose -p looplink exec web python manage.py migrate && \
docker compose -p looplink --profile dev up -d webpack
```

Visit [http://localhost:8000/builder/](http://localhost:8000/builder/).

To shut down:
```sh
docker compose -p looplink down
```

---

## Quick Tour

| Path/Endpoint | Description |
|---|---|
| `/builder/` | Internal campaign manager UI (Create, Edit, Launch, End) |
| `/c/<token>/` | Public shopper enrollment page |
| `/api/internal/campaigns/` | Internal REST API (Write-heavy, State updates) |
| `/api/public/enroll/` | Public enrollment API (Catches IntegrityErrors for Dedup) |
| `/api/internal/offer-schemas/`| Dynamic UI schema injection for offer definitions |

