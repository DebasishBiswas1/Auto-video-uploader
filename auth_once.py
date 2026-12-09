"""Run ONCE on your own computer to get the YouTube refresh token.

1. Put your OAuth client file (Desktop app) next to this script as client_secret.json
2. pip install google-auth-oauthlib
3. python auth_once.py   -> a browser opens, pick your channel, allow access
4. Copy the 3 printed values into GitHub -> Settings -> Secrets and variables -> Actions
"""
import json
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.force-ssl"]  # force-ssl = post the pinned comment

flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
info = json.loads(Path("client_secret.json").read_text())
info = info.get("installed") or info.get("web")
print("\nYT_CLIENT_ID     =", info["client_id"])
print("YT_CLIENT_SECRET =", info["client_secret"])
print("YT_REFRESH_TOKEN =", creds.refresh_token)
