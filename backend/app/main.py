"""
Entry point for the NorthMedFlow backend API.

Run it with (from the backend/ folder, after activating the venv):
    uvicorn app.main:app --reload

--reload restarts the server automatically whenever you save a file - handy
while developing, never used in production.

FastAPI in one paragraph: you write plain Python functions and decorate them
with @app.get(...) / @app.post(...) etc. FastAPI turns each one into an HTTP
endpoint, validates incoming data against the type hints you give it (using
pydantic), and auto-generates interactive API docs for free at /docs.
"""

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.auth import get_current_admin
from app.routers import (
    auth,
    communities,
    supplies,
    inventory,
    live,
    ml,
    optimization,
    transport_conditions,
    priorities,
)
app = FastAPI(
    title="NorthMedFlow API",
    description="Decision-support API for prioritizing medical supply shipments "
    "to remote Northern communities.",
    version="0.1.0",
)

# Without this, the browser blocks every request from the frontend dev
# server (localhost:5173) to this API (localhost:8000) - different ports
# count as a different origin, and FastAPI doesn't allow cross-origin
# requests by default. Dev-only origins for now; a real deployed frontend
# URL gets added here once this goes beyond local development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/auth", tags=["Auth"])

# Every other router requires a valid admin token (see app/auth.py) - added
# as a router-level dependency here rather than on each endpoint function,
# so protecting a whole resource is a one-line change.
admin_only = [Depends(get_current_admin)]

app.include_router(
    communities.router,
    prefix="/communities",
    tags=["Communities"],
    dependencies=admin_only,
)

app.include_router(
    supplies.router,
    prefix="/supplies",
    tags=["Supplies"],
    dependencies=admin_only,
)

app.include_router(
    inventory.router,
    prefix="/inventory",
    tags=["Inventory"],
    dependencies=admin_only,
)

app.include_router(
    transport_conditions.router,
    prefix="/transport-conditions",
    tags=["Transport Conditions"],
    dependencies=admin_only,
)

app.include_router(
    priorities.router,
    prefix="/priorities",
    tags=["Priorities"],
    dependencies=admin_only,
)

app.include_router(
    ml.router,
    prefix="/ml",
    tags=["ML"],
    dependencies=admin_only,
)

app.include_router(
    optimization.router,
    prefix="/optimize",
    tags=["Optimization"],
    dependencies=admin_only,
)

app.include_router(
    live.router,
    prefix="/live",
    tags=["Live data"],
    dependencies=admin_only,
)

@app.get("/health")
def health_check() -> dict:
    """
    Simple liveness check: if this returns 200, the server is up.
    Every real backend has an endpoint like this - used by monitoring tools,
    load balancers, and (for us) a quick sanity check while developing.
    """
    return {"status": "ok", "service": "northmedflow-backend"}


# Routers for real resources (communities, supplies, inventory, transportation)
# get added here from Week 4 onward, e.g.:
#   from app.routers import communities
#   app.include_router(communities.router, prefix="/communities", tags=["communities"])
