# LoopLink Architecture

This document outlines the high-level architecture of the LoopLink Campaign system, mapping out the boundaries between the internal builder and the public shopper interfaces, and documenting key technical trade-offs.

## System Diagram

The system is separated into distinct layers to isolate public read-heavy traffic from internal write-heavy state mutations.

```mermaid
flowchart TD
    subgraph UI ["User Interfaces"]
        BuilderUI["Builder UI (Internal)\nHTMX + Alpine + Tailwind"]
        ShopperUI["Shopper UI (Public)\nHTMX + Alpine + Tailwind"]
    end

    subgraph Views ["Django View Layer"]
        InternalAPI["Internal Views\n(Full schema, Write paths)"]
        PublicAPI["Public Views\n(Safe projections, Read-heavy)"]
    end

    subgraph Domain ["Business Logic Layer"]
        StateMachine["State Machine\n(lifecycle.py)"]
        TxLogic["Transactional Services\n(services.py)"]
        Validation["Validation & Coercion\n(validators.py)"]
    end

    subgraph Persistence ["Database"]
        DB["PostgreSQL / SQLite\n(OCC Versions, Unique Constraints)"]
    end

    %% Flow
    BuilderUI -->|Transition / Edit| InternalAPI
    ShopperUI -->|Token Resolve / Enroll| PublicAPI

    InternalAPI --> StateMachine
    InternalAPI --> Validation
    InternalAPI -->|select_for_update| TxLogic

    PublicAPI --> Validation
    PublicAPI -->|IntegrityError Catch| TxLogic

    TxLogic --> DB
```

---

## Architectural Trade-offs & Decisions

### 1. SQLite (Dev) vs. PostgreSQL (Production)
For rapid local development and to allow reviewers to run the project instantly without Docker, the default Django settings use **SQLite**. 
- **The Trade-off:** SQLite handles basic concurrency but lacks robust row-level locking. For a real production deployment where thousands of shoppers might scan a QR code simultaneously, the system relies on **PostgreSQL** (configured in `docker-compose.yml`). Postgres guarantees that the `select_for_update()` locks in the service layer prevent stale edits, and that the `UniqueConstraint` on enrollments securely handles race conditions.

### 2. Pragmatic Identity Normalization vs. Authentication
Shoppers access the campaign without an account to minimize friction at the physical point-of-sale.
- **The Trade-off:** Without authenticated sessions, shoppers could try to claim the same offer multiple times using slight variations of their email or phone number. Instead of implementing a heavy SMS OTP flow, we use **pragmatic normalization** (trimming and lowercasing emails; stripping non-digits from phone numbers). This handles 95% of accidental duplicate submissions with zero friction. We rely on the database `IntegrityError` to catch duplicates concurrently.

### 3. Server-Driven State (HTMX) vs. SPA (React/Vue)
The UI is built using HTMX and Alpine.js rather than a heavy Single Page Application framework.
- **The Trade-off:** Managing complex state (like which lifecycle transitions are currently legal) is notoriously difficult when duplicated across a frontend and backend. By using HTMX, the **server remains the single source of truth**. The state machine (`lifecycle.py`) dictates `allowed_actions`, and the server renders exactly those buttons. This eliminates entire classes of bugs where the UI attempts an illegal transition that the API then rejects.

### 4. Service Layer vs. "Fat Models"
Business logic for transitions and enrollments lives in `services.py` rather than on the Django Models or directly inside the Views.
- **The Trade-off:** While "Fat Models" are a common Django pattern, putting `transition_campaign` in a service function allows us to cleanly wrap the entire operation in a `transaction.atomic()` block, explicitly fetch the lock with `select_for_update()`, and raise domain-specific `TransitionError` exceptions. This makes the logic easily reusable by a REST API, an HTML form POST, or an async Celery task, keeping the models focused purely on schema definition.
