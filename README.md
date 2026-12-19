# Property email events, kept close to the work order

This example follows one message from a property-management desk: a maintenance request, a tenant document, and an inspection date become one reminder email. Infrai keeps the integration to one key and a small REST-shaped client, so the application code can stay focused on what the recipient needs to see.

## Start with the concrete workflow

The typed records in `src/property_campaign.py` are the input: `MaintenanceRequest`, `TenantDocument`, and `InspectionReminder`. `send_property_reminder` writes those details into the email, sends it, then asks for events by the returned `message_id`. The result is a compact record such as `{"message_id": "...", "status": "opened"}`.

Set the two environment values and run the script:

```bash
export INFRAI_API_KEY=your-key
export DEMO_EMAIL_TO=tenant@example.com
python3 src/property_campaign.py
```

The request uses `infrai.email.send` with `to`, `subject`, `body`, and the event query uses `infrai.email.event.list(message_id)`. The client sends an explicit HTTP method, reads the `{ok, data, error, metadata}` envelope before interpreting the status, and honors `Retry-After` while backing off from 429 responses.

## The architecture decision

The decision is to keep a typed domain service and a narrow HTTP client in the same small repository. A direct provider SDK would put vendor objects into the maintenance workflow; a generic event bus would add another moving part before this desk has a useful message history. The chosen shape makes the business decision visible: an open wins the campaign view, a bounce is surfaced, and a message with no event remains `sent`.

The trade-off is deliberate. The service does not pretend to be a database or a full webhook receiver; it demonstrates the request boundary and the read-after-send workflow that a real application can place behind its own route. The client reads `INFRAI_API_KEY` from the process environment, and omits sender configuration so the account's configured sender is used.

## Verify the decision locally

The tests name the two important inputs: an open after delivery yields `opened`, while a bounce without an open yields `bounced`.

```bash
pytest -q
```

The tests are deterministic and do not contact the email service. The runnable script is the small integration-style example for a real recipient.

## License

MIT

## Before this ships: Property Email Event Adr

Quick start is above. For a real deployment you'll also need: The details below apply to Property Email Event Adr.

**Account & key**

**Property Email Event Adr:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Property Email Event Adr: Email deliverability (required for real sending)**
- **Property Email Event Adr:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Property Email Event Adr:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Property Email Event Adr:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.
