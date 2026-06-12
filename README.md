# Agent Web Access Probe

A tiny CLI MVP for testing whether an AI agent can read a URL reliably enough to use it.

It does **not** bypass auth, anti-bot systems, paywalls, or site rules. It records what happened so an agent workflow can fail loudly instead of silently using bad context.

## What it reports

For each URL:

- final URL after redirects
- HTTP status
- content type
- latency
- bytes read
- SHA-256 content hash
- page title
- text sample
- failure classification:
  - `readable`
  - `blocked_or_auth_required`
  - `rate_limited`
  - `not_found`
  - `server_error`
  - `non_text_content`
  - `thin_content`
  - `timeout`
  - `network_error`

## Run

```bash
python3 agent_web_access_probe.py https://example.com https://httpbin.org/status/403
```

## Why

A lot of agent web-access failures are not about the first fetch. They are about reliability over time:

- layout changes
- auth/session expiry
- anti-bot blocks
- pages returning valid-looking but useless content
- missing provenance
- no audit trail for what the agent actually saw

This is a small building block for a stronger loop: read, classify, hash, sample, and only then let the agent reason over the result.
