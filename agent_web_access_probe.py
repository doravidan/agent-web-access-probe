#!/usr/bin/env python3
"""Agent web access probe: small reliability harness for agent-visible web reads.

It does not bypass auth, anti-bot, or paywalls. It gives an agent/runtime a structured
record of what happened: status, final URL, content type, title, text sample, hash,
latency, and failure classification.
"""
from __future__ import annotations
import argparse, hashlib, html.parser, json, re, time, urllib.error, urllib.request
from dataclasses import dataclass, asdict

class TitleParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(); self.in_title=False; self.parts=[]
    def handle_starttag(self, tag, attrs):
        if tag.lower()=='title': self.in_title=True
    def handle_endtag(self, tag):
        if tag.lower()=='title': self.in_title=False
    def handle_data(self, data):
        if self.in_title: self.parts.append(data)
    @property
    def title(self):
        return re.sub(r'\s+', ' ', ''.join(self.parts)).strip()

@dataclass
class ProbeResult:
    url: str
    ok: bool
    classification: str
    status: int | None = None
    final_url: str | None = None
    content_type: str | None = None
    latency_ms: int | None = None
    sha256: str | None = None
    bytes_read: int | None = None
    title: str | None = None
    text_sample: str | None = None
    error: str | None = None

def classify(status: int | None, content_type: str | None, body: bytes | None, err: str | None) -> str:
    if err:
        if 'timed out' in err.lower(): return 'timeout'
        if 'ssl' in err.lower(): return 'tls_error'
        return 'network_error'
    if status is None: return 'unknown'
    if status in (401,403): return 'blocked_or_auth_required'
    if status == 404: return 'not_found'
    if status == 429: return 'rate_limited'
    if status >= 500: return 'server_error'
    if status >= 400: return 'http_error'
    if content_type and 'text/html' not in content_type and 'json' not in content_type and 'text/' not in content_type:
        return 'non_text_content'
    if body is not None and len(body) < 200:
        return 'thin_content'
    return 'readable'

def strip_text(raw: bytes, ctype: str | None) -> tuple[str | None, str | None]:
    try: text = raw.decode('utf-8', 'replace')
    except Exception: return None, None
    title = None
    if ctype and 'html' in ctype:
        p=TitleParser(); p.feed(text[:200000]); title=p.title or None
        text = re.sub(r'<script[\s\S]*?</script>', ' ', text, flags=re.I)
        text = re.sub(r'<style[\s\S]*?</style>', ' ', text, flags=re.I)
        text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return title, text[:500] if text else None

def probe(url: str, timeout: float, max_bytes: int) -> ProbeResult:
    start=time.time(); headers={'User-Agent':'agent-web-access-probe/0.1 (+https://github.com/doravidan/agent-web-access-probe)'}
    req=urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw=r.read(max_bytes+1)[:max_bytes]
            latency=int((time.time()-start)*1000)
            ctype=r.headers.get('content-type')
            title, sample=strip_text(raw, ctype)
            status=getattr(r, 'status', None)
            return ProbeResult(url=url, ok=200 <= (status or 0) < 400, classification=classify(status, ctype, raw, None), status=status, final_url=r.geturl(), content_type=ctype, latency_ms=latency, sha256=hashlib.sha256(raw).hexdigest(), bytes_read=len(raw), title=title, text_sample=sample)
    except urllib.error.HTTPError as e:
        raw=e.read(max_bytes) if hasattr(e,'read') else b''
        latency=int((time.time()-start)*1000); ctype=e.headers.get('content-type') if e.headers else None
        title, sample=strip_text(raw, ctype)
        return ProbeResult(url=url, ok=False, classification=classify(e.code, ctype, raw, None), status=e.code, final_url=e.geturl(), content_type=ctype, latency_ms=latency, sha256=hashlib.sha256(raw).hexdigest() if raw else None, bytes_read=len(raw), title=title, text_sample=sample)
    except Exception as e:
        return ProbeResult(url=url, ok=False, classification=classify(None, None, None, str(e)), latency_ms=int((time.time()-start)*1000), error=str(e))

def main():
    ap=argparse.ArgumentParser(description='Probe URLs and emit structured JSON for agent web-access reliability checks.')
    ap.add_argument('urls', nargs='+')
    ap.add_argument('--timeout', type=float, default=12)
    ap.add_argument('--max-bytes', type=int, default=250000)
    args=ap.parse_args()
    print(json.dumps([asdict(probe(u, args.timeout, args.max_bytes)) for u in args.urls], indent=2, ensure_ascii=False))
if __name__ == '__main__': main()
