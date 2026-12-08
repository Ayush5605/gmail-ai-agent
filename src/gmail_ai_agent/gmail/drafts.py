
def draft_exists_for_message(original_message_id: str) -> bool:
    """Check whether a draft already exists for this original email."""

    service = get_gmail_service()

    drafts = service.users().drafts().list(
        userId="me"
    ).execute()

    for draft in drafts.get("drafts", []):
        draft_data = service.users().drafts().get(
            userId="me",
            id=draft["id"],
            format="full"
        ).execute()

        headers = draft_data["message"]["payload"].get("headers", [])

        for header in headers:
            if (
                header["name"].lower() == "in-reply-to"
                and header["value"] == original_message_id
            ):
                return True

    return False
