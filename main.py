import argparse
from submission_store import SubmissionStore, inquiry_key, default_store
import sys
import time
import json
import re
from urllib.parse import urlparse, unquote
from playwright.sync_api import sync_playwright, Error

INVENTORY = re.compile(r'new.{0,25}(inventory|vehicles|cars|trucks|suvs)|(?:inventory|vehicles|cars).{0,15}new|/new(?:[-_/]|$)|[?&](?:condition|type|status)=new\b|^\s*new\s*$', re.I)
DETAIL = re.compile(r'/new[-_/].+|vehicle.details|/vdp/|view (?:vehicle|details)|vehicle information|/inventory/.+|/vehicle/|/vehicle-details/', re.I)
EXCLUDE = re.compile(r'used|pre.owned|service|parts|finance|specials|sell your|trade.in', re.I)
INQUIRY = re.compile(r'contact|inquir|request info|check availability|get (?:more )?info|ask a question|confirm availability', re.I)
CONFIRM = re.compile(r'thank you.{0,100}(inquiry|interest|contact|request|submission)|(?:inquiry|request|message|form).{0,45}(?:received|submitted|sent successfully)|we (?:will|ll|’ll) (?:be in touch|contact you)', re.I | re.S)



def allowed_inventory_search(request):
    from urllib.parse import urlsplit
    import json

    url = urlsplit(request.url)

    if (
        request.method != "POST"
        or url.scheme != "https"
        or url.netloc != "hjnrb3s21408ezpfp.a1.typesense.net"
        or url.path != "/multi_search"
        or request.resource_type not in ("xhr", "fetch")
    ):
        return False

    try:
        data = json.loads(request.post_data or "")
        searches = data.get("searches")

        return (
            isinstance(searches, list)
            and 0 < len(searches) <= 20
            and all(
                isinstance(item, dict)
                for item in searches
            )
        )
    except (ValueError, TypeError, AttributeError):
        return False


class DeadlineExceeded(RuntimeError):
    pass


class ExecutionBudget:
    def __init__(self, seconds):
        self.started = time.monotonic()
        self.deadline = self.started + seconds
        self.stage = "startup"

    def check(self):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise DeadlineExceeded(
                "Execution deadline exceeded: " + self.stage
            )
        return remaining

    def enter(self, stage):
        self.stage = stage
        remaining = self.check()
        print(json.dumps({
            "event": "stage",
            "stage": stage,
            "elapsed": round(time.monotonic() - self.started, 2),
            "remaining": round(remaining, 2)
        }), file=sys.stderr, flush=True)

    def timeout(self, maximum):
        return max(1, min(maximum, int(self.check() * 1000)))


def links(page, pattern):
    rows = page.locator('a[href]').evaluate_all('''els => els.map(a => ({url:a.href, text:[(a.textContent || '').slice(0, 500), a.getAttribute('aria-label'), a.title].filter(Boolean).join(' ').trim()}))''')
    ranked = {}
    for row in rows:
        url, text = row['url'], row['text']
        decoded = unquote(url)
        if any(token in decoded for token in ('{{', '}}', '${', '<%', '%>')):
            continue
        if pattern is DETAIL and re.search(
            r'[?&](?:open-payment|tab)=', url, re.I
        ):
            continue
        if urlparse(url).scheme not in ('http', 'https') or urlparse(url).netloc != urlparse(page.url).netloc:
            continue
        if EXCLUDE.search(text + ' ' + urlparse(url).path):
            continue
        if not (pattern.search(text) or pattern.search(url)):
            continue
        if url.split('#')[0] == page.url.split('#')[0]:
            continue
        if pattern is DETAIL and (urlparse(url).path.rstrip('/') == urlparse(page.url).path.rstrip('/') or
            re.search(r'/(?:search|new-vehicles|contact)/?$', urlparse(url).path, re.I)):
            continue
        score = (
            5 * bool(pattern.search(text))
            + 3 * bool(pattern.search(urlparse(url).path))
            + 2 * bool(pattern.search(urlparse(url).query))
            + bool(pattern.search(url))
        )
        ranked[url] = max(ranked.get(url, 0), score)
    return sorted(ranked, key=ranked.get, reverse=True)


def discover_inventory(page, passive=False):
    candidates = links(page, INVENTORY)
    if candidates:
        return candidates

    menu_pattern = re.compile(
        r'^new(?: vehicles| cars| inventory| trucks| suvs)?$',
        re.I
    )

    for control in ([] if passive else page.get_by_role(
        'button', name=menu_pattern
    ).all()[:5]):
        try:
            if not control.is_visible():
                continue

            if control.get_attribute('aria-expanded') != 'false':
                continue

            control.click(timeout=1500)
            page.wait_for_timeout(500)

            candidates = links(page, INVENTORY)
            if candidates:
                return candidates

        except Error:
            continue

    for _ in range(4):
        page.wait_for_timeout(500)
        candidates = links(page, INVENTORY)
        if candidates:
            return candidates

    return []


from platform_inventory import platform_candidates


def discover_vehicles(page):
    # Wait only when no usable vehicle links are available.
    for attempt in range(7):
        print(json.dumps({
            'event': 'extraction',
            'stage': 'platform_candidates_start',
            'attempt': attempt + 1
        }), file=sys.stderr, flush=True)

        started = time.monotonic()
        structured = platform_candidates(page)

        print(json.dumps({
            'event': 'extraction',
            'stage': 'platform_candidates_end',
            'count': len(structured),
            'seconds': round(time.monotonic() - started, 2)
        }), file=sys.stderr, flush=True)

        print(json.dumps({
            'event': 'extraction',
            'stage': 'generic_links_start'
        }), file=sys.stderr, flush=True)

        started = time.monotonic()
        generic = links(page, DETAIL)

        print(json.dumps({
            'event': 'extraction',
            'stage': 'generic_links_end',
            'count': len(generic),
            'seconds': round(time.monotonic() - started, 2)
        }), file=sys.stderr, flush=True)

        candidates = list(dict.fromkeys(structured + generic))
        if candidates:
            return candidates
        if attempt < 6:
            page.wait_for_timeout(750)
    return []


def settle(page, passive=False):
    page.wait_for_timeout(900)
    if passive:
        return
    for pattern in (r'^accept all$', r'^accept cookies$', r'^close$', r'^no thanks$'):
        try:
            button = page.get_by_role('button', name=re.compile(pattern, re.I)).first
            if button.is_visible():
                button.click(timeout=1000)
        except Error:
            pass


def navigate(page, url, passive=False, budget=None):
    timeout = budget.timeout(25000) if budget else 25000
    response = page.goto(url, wait_until='domcontentloaded', timeout=timeout)
    if response and response.status in (401, 403, 429):
        raise RuntimeError('Access challenge; stopped')
    settle(page, passive)


def blocked(page):
    return bool(re.search(r'verify (?:that )?you are human|complete the captcha|access denied|checking your browser|just a moment|attention required', page.title() + ' ' + page.locator('body').inner_text(timeout=5000), re.I))


def vehicle_evidence(page):
    body = page.locator('body').inner_text(timeout=5000)
    headings = page.locator('h1:visible').all_inner_texts()
    heading = headings[0].strip() if headings else ''
    identity = heading or page.title()

    if re.search(r'\bused\b|\bpre[- ]?owned\b|\bcpo\b',
                 identity, re.I):
        return None

    if re.search(
        r'\bcondition\s*[:\-]?\s*(?:used|pre[- ]?owned)\b',
        body, re.I
    ):
        return None

    if re.fullmatch(
        r'(?:shop\s+|browse\s+)?(?:new\s+)?'
        r'(?:inventory|vehicles|cars|trucks|suvs)',
        heading, re.I
    ):
        return None

    vins = set(re.findall(
        r'\b[A-HJ-NPR-Z0-9]{17}\b', body.upper()
    ))

    multiple_vins = len(vins) > 1
    if multiple_vins:
        url_vins = set(re.findall(
            r'\b[A-HJ-NPR-Z0-9]{17}\b',
            urlparse(page.url).path.upper()
        ))
        if len(url_vins) != 1 or not url_vins <= vins:
            return None
        vins = url_vins

    vin = re.search(
        r'\bVIN\s*[:#]?\s*([A-Z0-9]{6,17})\b',
        body, re.I
    )

    stock = re.search(
        r'\bStock\s*(?:#|number|no\.?|:)\s*'
        r'[:#]?\s*([A-Z0-9-]{3,})',
        body, re.I
    )

    msrp = re.search(
        r'\bMSRP\s*[:$ ]*\d', body, re.I
    )

    if not (vins or vin or stock or msrp):
        return None

    return {
        'heading': identity,
        'vin': next(iter(vins), None)
               or (vin.group(1) if vin else None),
        'stock': stock.group(1) if stock and not multiple_vins else None,
        'msrp_present': bool(msrp) and not multiple_vins
    }


def run(page, args, result):
    result['trace'] = []
    result['failure_stage'] = 'homepage'
    budget = ExecutionBudget(args.deadline)
    budget.enter('homepage')
    navigate(page, args.url, args.passive, budget)

    if blocked(page):
        raise RuntimeError('Access challenge; stopped')

    result['failure_stage'] = 'inventory_discovery'
    budget.enter('inventory_discovery')
    inventories = discover_inventory(page, args.passive)
    result['inventory_candidates'] = inventories[:5]

    from forms import prepare, submit

    verified_vehicle = False
    visited_vehicles = set()

    for inventory in inventories[:5]:
        inventory_trace = {
            'url': inventory,
            'vehicles': [],
            'status': 'STARTED'
        }
        result['trace'].append(inventory_trace)

        try:
            budget.enter('inventory_navigation')
            navigate(page, inventory, args.passive, budget)

            if blocked(page):
                raise RuntimeError('Access challenge; stopped')

            budget.enter('vehicle_discovery')
            vehicles = discover_vehicles(page)
            inventory_trace['candidate_count'] = len(vehicles)
            inventory_trace['status'] = 'INSPECTED'

            result['failure_stage'] = (
                'form_discovery' if verified_vehicle else 'vehicle_discovery'
            )

            fresh_vehicles = [
                url for url in vehicles
                if url.split('#')[0] not in visited_vehicles
            ]
            inventory_trace['duplicate_candidates'] = (
                len(vehicles) - len(fresh_vehicles)
            )
            for vehicle in fresh_vehicles[:6]:
                visited_vehicles.add(vehicle.split('#')[0])
                attempt = {
                    'url': vehicle,
                    'status': 'STARTED',
                    'form_diagnostics': {}
                }
                inventory_trace['vehicles'].append(attempt)

                try:
                    budget.enter('vehicle_navigation')
                    navigate(page, vehicle, args.passive, budget)

                    if blocked(page):
                        raise RuntimeError('Access challenge; stopped')

                    budget.enter('vehicle_verification')
                    evidence = vehicle_evidence(page)

                    if evidence is None:
                        attempt['status'] = 'IDENTITY_REJECTED'
                        continue

                    verified_vehicle = True
                    vehicle_url = page.url
                    attempt['vehicle_url'] = vehicle_url
                    attempt['evidence'] = evidence
                    result['failure_stage'] = 'form_discovery'

                    budget.enter('form_discovery')
                    prepared = prepare(
                        page, args, INQUIRY, args.passive,
                        attempt['form_diagnostics'], budget=budget
                    )

                    attempt['form_page'] = page.url

                    if prepared is None:
                        attempt['status'] = 'FORM_NOT_FOUND'
                        continue

                    attempt['status'] = 'FORM_READY'

                    result.update(
                        inventory=inventory,
                        vehicle=vehicle_url,
                        form_url=page.url,
                        vehicle_evidence=evidence,
                        fields=prepared[2]
                    )

                    review = getattr(args, 'review', None)
                    if review is not None:
                        review(page, prepared, result)
                        return

                    if not args.submit:
                        result['status'] = 'DRY_RUN_READY'
                        result['failure_stage'] = None
                        return

                    budget.enter('submission')
                    # Once submission preparation starts, never retry.
                    result['status'] = 'UNVERIFIED'
                    result['failure_stage'] = 'submission'

                    store = getattr(args, 'store', None)
                    key = None

                    if store:
                        key = inquiry_key(
                            args.url, vehicle_url, evidence,
                            args.email, args.phone
                        )

                        if not (store.reserve(key) or store.reserve_verified_retry(key)):
                            result['status'] = 'DUPLICATE_BLOCKED'
                            result['previous_status'] = store.status(key)
                            return

                    try:
                        result.update(submit(page, prepared, CONFIRM))
                    except Error as exc:
                        result['error'] = str(exc)[:300]
                    finally:
                        if store and key:
                            ledger_status = result['status']
                            if (ledger_status == 'FAILED_VALIDATION'
                                    and result.get('submission_click_attempted') is False):
                                ledger_status = 'VERIFIED_PRECLICK_FAILURE'
                            store.finish(key, ledger_status)

                    if result['status'] in ('CONFIRMED', 'ACCEPTED'):
                        result['failure_stage'] = None

                    return

                except Error as exc:
                    attempt['status'] = 'BROWSER_ERROR'
                    attempt['error'] = str(exc)[:300]

        except Error as exc:
            inventory_trace['status'] = 'BROWSER_ERROR'
            inventory_trace['error'] = str(exc)[:300]

    result['status'] = 'FAILED_DISCOVERY'


def main():
    parser = argparse.ArgumentParser(description='Deterministic dealership inquiry CLI')
    parser.add_argument('--url', required=True)
    parser.add_argument('--submit', action='store_true', help='Only for authorized test dealerships')
    parser.add_argument('--first-name', default='Test')
    parser.add_argument('--last-name', default='Lead')
    parser.add_argument('--message',
        default='Test inquiry for authorized automation evaluation.')
    parser.add_argument('--email', default='test.lead@example.com')
    parser.add_argument('--submission-db')
    parser.add_argument('--authorize-live', action='store_true')
    parser.add_argument('--phone', default='2025550142')
    parser.add_argument('--zip', default='60601')
    parser.add_argument("--probe-modal", action="store_true")
    parser.add_argument('--passive', action='store_true', help='Restricted public dry-run evaluation')
    parser.add_argument('--headed', action='store_true')
    parser.add_argument('--chromium-path')
    parser.add_argument('--deadline', type=float, default=90)
    args = parser.parse_args()
    if not 0 < args.deadline <= 600:
        parser.error('--deadline must be between 0 and 600 seconds')
    if args.probe_modal and (not args.passive or args.submit):
        parser.error("--probe-modal requires --passive without --submit")
    if args.passive and args.submit:
        parser.error('--passive cannot be combined with --submit')
    if urlparse(args.url).scheme not in ('http', 'https') or not urlparse(args.url).hostname:
        parser.error('Supply an HTTP(S) homepage URL')
    hostname = urlparse(args.url).hostname
    local_fixture = hostname in ('localhost', '127.0.0.1', '::1')

    if args.submit and not local_fixture:
        if not args.authorize_live:
            parser.error('Explicit --authorize-live is required')
        if not args.submission_db:
            parser.error('A persistent --submission-db is required')
        if (
            args.first_name == 'Test' or
            args.last_name == 'Lead' or
            args.email.endswith('@example.com') or
            args.phone == '2025550142' or
            args.message == 'Test inquiry for authorized automation evaluation.'
        ):
            parser.error('Supply genuine customer and inquiry details')

        if not args.first_name.strip() or not args.last_name.strip():
            parser.error('Customer names are required')

        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', args.email):
            parser.error('Invalid customer email')

        digits = re.sub(r'\D', '', args.phone)
        if not 10 <= len(digits) <= 15:
            parser.error('Invalid customer phone')

        if not args.message.strip():
            parser.error('Inquiry message is required')

    args.store = None
    if args.submit and (args.submission_db or not local_fixture):
        args.store = SubmissionStore(
            args.submission_db or default_store()
        )

    result = {'homepage': args.url, 'status': 'FAILED', 'llm_calls': 0}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=not args.headed, executable_path=args.chromium_path)
            page = browser.new_page(service_workers='block' if args.passive else 'allow')
            if args.passive:
                page.context.route('**/*', lambda route: route.continue_()
                    if (route.request.method in ('GET', 'HEAD') or allowed_inventory_search(route.request)) else route.abort())
                page.context.route_web_socket('**/*', lambda ws: ws.close())
            page.set_default_timeout(4000)
            try:
                run(page, args, result)
            finally:
                browser.close()
    except DeadlineExceeded as exc:
        result['status'] = 'DEADLINE_EXCEEDED'
        result['error'] = str(exc)
    except (Error, RuntimeError) as exc:
        result['error'] = str(exc)[:500]
    print(json.dumps(result, indent=2))
    return 0 if result['status'] in ('CONFIRMED', 'ACCEPTED', 'DRY_RUN_READY') else 1


if __name__ == '__main__':
    raise SystemExit(main())
