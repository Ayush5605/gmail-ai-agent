
from __future__ import annotations

import logging
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import Resource, build

logger = logging.getLogger(__name__)

# src/gmail_ai_agent/gmail/auth.py -> parents[3] is the project root.
BASE_DIR = Path(__file__).resolve().parents[3]
CREDENTIALS_DIR = BASE_DIR / "credentials"
CREDENTIALS_FILE = CREDENTIALS_DIR / "credentials.json"
TOKEN_FILE = CREDENTIALS_DIR / "token.json"

# Minimum permissions the agent needs.
# If you change these, delete token.json and log in again.
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",  # search and read mail
    "https://www.googleapis.com/auth/gmail.send",      # send replies
    "https://www.googleapis.com/auth/gmail.modify",    # add labels / mark processed
]


def _load_saved_credentials() -> Credentials | None:
    """Load credentials from token.json, or None if missing or unreadable."""
    if not TOKEN_FILE.exists():
        return None
    try:
        return Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    except (ValueError, KeyError) as exc:
        logger.warning("Could not read %s (%s); a new login is required.", TOKEN_FILE, exc)
        return None


def _run_login_flow() -> Credentials:
    """Open the browser for the one-time Google OAuth consent flow."""
    if not CREDENTIALS_FILE.exists():
        raise FileNotFoundError(
            f"OAuth client file not found: {CREDENTIALS_FILE}\n"
            "Download it from Google Cloud Console (APIs & Services > Credentials) "
            "and save it there."
        )
    flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
    return flow.run_local_server(port=0)


def _save_credentials(creds: Credentials) -> None:
    CREDENTIALS_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")


def get_credentials() -> Credentials:
    """Return valid Google credentials, refreshing or re-authenticating if needed."""
    creds = _load_saved_credentials()

    if creds and creds.valid:
        return creds

    try:
        if creds and creds.expired and creds.refresh_token:
            logger.info("Refreshing expired Gmail token.")
            creds.refresh(Request())
        else:
            creds = _run_login_flow()
    except RefreshError:
        # Token revoked, expired (e.g. app in Testing mode) or scopes changed.
        logger.warning("Token refresh failed; starting a new login.")
        creds = _run_login_flow()

    _save_credentials(creds)
    return creds


def get_gmail_service() -> Resource:
    """Authenticate and return the Gmail API service."""
    creds = get_credentials()
    # cache_discovery=False avoids a noisy file_cache warning from the client library.
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    service = get_gmail_service()
    profile = service.users().getProfile(userId="me").execute()
    print(f"Authenticated as: {profile['emailAddress']}")
