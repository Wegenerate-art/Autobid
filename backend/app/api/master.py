import json
import os

from fastapi import APIRouter

router = APIRouter()


@router.get("/master/clients")
def master_clients():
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
