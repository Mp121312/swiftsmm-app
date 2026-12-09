"""Fixed-recipient, single-message WhatsApp template sender; preview is the default."""

import argparse
import json
import os
import re
import sqlite3
import urllib.error
import urllib.request
from pathlib import Path

TEMPLATE = "swiftsmm_external_order_check"
EXTERNAL_ID = re.compile(r"[1-9][0-9]{0,19}\Z")
GRAPH_VERSION = re.compile(r"v[0-9]{1,3}\.[0-9]{1,2}\Z")
PHONE_ID = re.compile(r"[1-9][0-9]{4,23}\Z")
PHONE = re.compile(r"[1-9][0-9]{7,14}\Z")
TOKEN = re.compile(r"[A-Za-z0-9_.|~+/-]+={0,2}\Z")


def build_payload(external_id, recipient):
    if not isinstance(external_id, str) or not EXTERNAL_ID.fullmatch(external_id):
        raise ValueError("Enter one positive numeric External Order ID (max 20 digits).")
    if not isinstance(recipient, str) or not PHONE.fullmatch(recipient):
        raise ValueError("The configured recipient must be an international number, digits only.")
    return {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient,
        "type": "template",
        "template": {
            "name": TEMPLATE,
            "language": {"code": "en_US"},
            "components": [
                {"type": "body", "parameters": [{"type": "text", "text": external_id}]}
            ],
        },
    }


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def post_once(req):
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=12) as response:
        return json.loads(response.read(524288))


def send_once(external_id, env, post=post_once):
    payload = build_payload(external_id, env.get("WA_VERIFIED_RECIPIENT", ""))
    phone_id = env.get("WA_PHONE_NUMBER_ID", "")
    version = env.get("WA_GRAPH_VERSION", "")
    token = env.get("WA_ACCESS_TOKEN", "")
    ledger_text = env.get("WA_PRIVATE_LEDGER", "")
    if env.get("WA_ENABLE_LIVE") != "yes" or not (
        PHONE_ID.fullmatch(phone_id) and GRAPH_VERSION.fullmatch(version)
        and TOKEN.fullmatch(token) and ledger_text
    ):
        raise ValueError("Live sending is disabled or the private configuration is incomplete.")
    ledger = Path(ledger_text)
    if not ledger.is_absolute() or not ledger.parent.is_dir():
        raise ValueError("Set an absolute ledger path in an existing private directory.")
    if ledger.parent.stat().st_mode & 0o077:
        raise ValueError("The ledger directory must be accessible only to its owner.")
    req = urllib.request.Request(
        f"https://graph.facebook.com/{version}/{phone_id}/messages",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    with sqlite3.connect(ledger) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS send_attempts (
            sender TEXT NOT NULL, recipient TEXT NOT NULL, external_id TEXT NOT NULL,
            state TEXT NOT NULL, message_id TEXT,
            PRIMARY KEY (sender, recipient, external_id))""")
        key = (phone_id, payload["to"], external_id)
        claimed = db.execute(
            "INSERT OR IGNORE INTO send_attempts VALUES (?, ?, ?, 'attempted', NULL)", key
        ).rowcount
        db.commit()
        if claimed != 1:
            raise ValueError("This order already has a send attempt. Check its result before doing anything.")
        try:
            result = post(req)
            mid = result["messages"][0]["id"]
            if not isinstance(mid, str) or not mid.startswith("wamid."):
                raise ValueError("Missing Meta WhatsApp message ID.")
        except (OSError, ValueError, TypeError, IndexError, KeyError):
            # Do not reset the claim or retry: a response failure is not proof
            # the remote request was never accepted.
            raise RuntimeError("Acceptance not verified. Check Meta status; do not retry.") from None
        db.execute(
            "UPDATE send_attempts SET state='accepted', message_id=? WHERE sender=? AND recipient=? AND external_id=?",
            (mid, *key),
        )
        return "Accepted by Meta; delivery is not yet verified."


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("external_id")
    p.add_argument("--send", action="store_true", help="Send one real message after checking the recipient and ID.")
    args = p.parse_args()
    try:
        if args.send:
            print(send_once(args.external_id, os.environ))
        else:
            build_payload(args.external_id, "12025550100")
            print(f"Preview only: Please check order ID {args.external_id} and share its status.")
    except (ValueError, RuntimeError, sqlite3.Error) as exc:
        p.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
