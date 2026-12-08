
import os

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


# Project root directory
BASE_DIR = Path(__file__).resolve().parents[3]

# OAuth files
CREDENTIALS_FILE = BASE_DIR / "credentials.json"
TOKEN_FILE = BASE_DIR / "token.json"

# Gmail API permissions
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
]


def get_gmail_service():
    """Authenticate with Google and return Gmail API service."""

    creds = None

    # Check whether an existing token is available
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(
            str(TOKEN_FILE),
            SCOPES
        )

    # Authenticate if credentials are missing or invalid
    if not creds or not creds.valid:

        # Refresh expired credentials if possible
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        else:
            if not CREDENTIALS_FILE.exists():
                raise FileNotFoundError(
                    f"OAuth credentials not found: {CREDENTIALS_FILE}"
                )

            flow = InstalledAppFlow.from_client_secrets_file(
                str(CREDENTIALS_FILE),
                SCOPES
            )

            creds = flow.run_local_server(port=0)

        # Save credentials for future use
        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")

    # Build Gmail API service
    service = build(
        "gmail",
        "v1",
        credentials=creds
    )

    return service
