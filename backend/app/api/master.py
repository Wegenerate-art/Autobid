import json
import os

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import AuthContext, require_user
from app.services.tenancy import require_any_role

router = APIRouter()


@router.get("/master/clients")
def master_clients(db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    require_any_role(db, auth, min_role="admin")
    raw = os.getenv("MASTER_CLIENTS_JSON", "[]")
    try:
        clients = json.loads(raw)
        if not isinstance(clients, list):
            clients = []
    except json.JSONDecodeError:
        clients = []
    return {
        "clients": [
            {
                "name": client.get("name"),
                "host": client.get("host"),
                "app_url": client.get("app_url"),
                "health_url": client.get("health_url"),
                "uptime_url": client.get("uptime_url"),
                "last_update_status": client.get("last_update_status", "unknown"),
            }
            for client in clients
            if isinstance(client, dict)
        ]
    }
