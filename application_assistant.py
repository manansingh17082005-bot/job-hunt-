"""Visible, local, approval-first job application form assistant."""
import ipaddress, re
from urllib.parse import urlparse
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

_manager = _browser = _context = None

HINTS = {
 "full_name": ["full name", "your name", "candidate name"],
 "first_name": ["first name", "given name"],
 "last_name": ["last name", "surname", "family name"],
 "email": ["email", "e-mail"], "phone": ["phone", "mobile", "telephone"],
 "city": ["city"], "country": ["country"], "location": ["location"],
 "linkedin": ["linkedin"], "portfolio": ["portfolio", "github"],
 "website": ["website", "personal site"]
}

def prepare_application(url, profile):
    global _manager, _browser, _context
    if sync_playwright is None:
        raise RuntimeError("Install browser support: py -m pip install playwright && py -m playwright install chromium")
    parsed = urlparse((url or "").strip())
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Only valid HTTPS application URLs are supported.")
    host = parsed.hostname.lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise ValueError("Local/private network URLs are not allowed.")
    try:
        ip = ipaddress.ip_address(host)
        if not ip.is_global: raise ValueError("Private IP addresses are not allowed.")
    except ValueError as exc:
        if "not allowed" in str(exc): raise
    profile = {k: str(v).strip()[:1000] for k,v in (profile or {}).items()
               if k in HINTS and isinstance(v,str) and v.strip()}
    if "full_name" in profile:
        names=profile["full_name"].split()
        profile.setdefault("first_name", names[0])
        if len(names)>1: profile.setdefault("last_name"," ".join(names[1:]))
    if not profile: raise ValueError("Enter confirmed profile details first.")
    if _context is None:
        _manager=sync_playwright().start()
        _browser=_manager.chromium.launch(headless=False)
        _context=_browser.new_context()
    page=_context.new_page()
    page.goto(parsed.geturl(), wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(1000)
    fields=page.locator("input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=file]):not([type=password]), textarea")
    filled=[]; skipped=[]
    for i in range(min(fields.count(),100)):
        el=fields.nth(i)
        try:
            if not el.is_visible() or not el.is_enabled(): continue
            kind=(el.get_attribute("type") or "text").lower()
            tag=el.evaluate("(e)=>e.tagName.toLowerCase()")
            if tag!="textarea" and kind not in {"text","email","tel","url","search"}: continue
            meta=el.evaluate("""e => [Array.from(e.labels||[]).map(x=>x.innerText).join(' '),e.closest('label')?.innerText,e.getAttribute('aria-label'),e.placeholder,e.name,e.autocomplete,e.id].filter(Boolean).join(' ').toLowerCase()""")
            key=next((k for k,hints in HINTS.items() if k in profile and any(re.search(r'(?<![a-z])'+re.escape(h)+r'(?![a-z])',meta) for h in hints)),None)
            if key:
                el.fill(profile[key]); filled.append({"field":meta[:90],"profile_field":key})
            else: skipped.append(meta[:90] or "Unlabelled field")
        except Exception: continue
    return {"status":"ready_for_review","title":page.title(),"url":page.url,"filled_count":len(filled),
      "filled_fields":filled,"skipped_count":len(skipped),"skipped_fields":skipped[:25],
      "message":"Review the visible browser page. JOBHUNT AI does not submit forms, upload files, answer screening questions, or bypass login/CAPTCHA."}

def close_browser():
    global _manager,_browser,_context
    if _context: _context.close()
    if _browser: _browser.close()
    if _manager: _manager.stop()
    _manager=_browser=_context=None
    return {"status":"closed"}
