"""Создаёт личные API-ключи пользователя nikolay (как кнопка Create new credentials в UI),
чтобы в списке задач был автор, а не Unknown User."""
import os
from pathlib import Path

import requests

API = "http://apiserver:8008"
state = Path("/state/user_keys")


def valid():
    if not state.exists():
        return False
    keys = dict(line.split("=", 1) for line in state.read_text().split())
    r = requests.post(f"{API}/auth.login", auth=(keys["USER_ACCESS_KEY"], keys["USER_SECRET_KEY"]))
    return r.ok


if not valid():
    r = requests.post(f"{API}/auth.login", auth=("nikolay", os.environ["NIKOLAY_PASSWORD"]))
    r.raise_for_status()
    r = requests.post(f"{API}/auth.create_credentials", json={"label": "hw-lab"},
                      headers={"Authorization": f"Bearer {r.json()['data']['token']}"})
    r.raise_for_status()
    c = r.json()["data"]["credentials"]
    state.write_text(f"USER_ACCESS_KEY={c['access_key']}\nUSER_SECRET_KEY={c['secret_key']}\n")
    state.chmod(0o600)
