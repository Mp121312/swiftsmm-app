# WhatsApp External Order ID sender (staging)

One verified recipient and one replaceable External Order ID:
**Please check order ID {{1}} and share its status.**

This public staging branch contains no credentials or live automation. Offline tests run locally; there is no send or deployment workflow.
Run `python3 -m unittest discover -s tests -v` and
`python3 order_status.py 1234567890` to preview using a fictitious ID.
Keep any live deployment configuration private. Never commit account details, tokens,
production IDs, or the send ledger.

Before production: verify the intended Meta WABA and the Phone Number ID in
WhatsApp Manager after release from the old provider. Register/authorize the
sender as needed and approve the English (US) template
`swiftsmm_external_order_check` with one body variable. Confirm the recipient
and messaging permission, applicable Meta fees, and do a separate approved
test to a controlled number. An approved template is not blanket permission
to send. The sample code neither creates the template nor configures billing.

For a future authorized live invocation, provision via private server
environment (not chat/source): WA_GRAPH_VERSION, WA_PHONE_NUMBER_ID,
WA_ACCESS_TOKEN, WA_VERIFIED_RECIPIENT (international digits), and
WA_PRIVATE_LEDGER (absolute SQLite file path in a private mode-0700 directory).
Explicitly set WA_ENABLE_LIVE=yes only after verification.
Use `python3 order_status.py --send VERIFIED_EXTERNAL_ID` once.
A timeout or failed response must be reconciled before any further action.
A Meta message ID means accepted, not delivered. This does not read replies,
configure webhooks, change order records, or deploy into SwiftSMM Admin.

Official API: https://developers.facebook.com/documentation/business-messaging/whatsapp/overview/
