import re
from urllib.parse import urlparse, urljoin
from playwright.sync_api import Error


def field_value(description, args):
    description = re.sub(r'[_-]+', ' ', description.lower())

    if re.search(
        r'password|credit card|social security|ssn|captcha|'
        r'consent|agreement|signature|payment',
        description
    ):
        return None

    first = getattr(args, 'first_name', 'Test')
    last = getattr(args, 'last_name', 'Lead')

    mappings = [
        (r'first\s*name|given\s*name|fname', first),
        (r'last\s*name|family\s*name|surname|lname', last),
        (r'middle\s*name', getattr(args, 'middle_name', None)),
        (r'e\s*mail', getattr(args, 'email', None)),
        (r'phone|mobile|telephone|\btel\b',
         getattr(args, 'phone', None)),
        (r'zip|postal', getattr(args, 'zip', None)),
        (r'address\s*(2|line\s*2)|apartment|suite',
         getattr(args, 'address2', None)),
        (r'street|address\s*1|address\s*line\s*1|\baddress\b',
         getattr(args, 'address', None)),
        (r'\bcity\b|\btown\b', getattr(args, 'city', None)),
        (r'\bstate\b|province', getattr(args, 'state', None)),
        (r'\bcountry\b', getattr(args, 'country', None)),
        (r'\bcompany\b|organization',
         getattr(args, 'company', None)),
        (r'\bsubject\b', getattr(args, 'subject', None)),
        (r'comment|message|question|textarea',
         getattr(args, 'message',
                 'Test inquiry for authorized automation evaluation.')),
        (r'\bname\b|full\s*name|customer\s*name',
         first + ' ' + last),
    ]

    for pattern, value in mappings:
        if re.search(pattern, description, re.I):
            return value

    return None


def record(diagnostics, reason):
    if diagnostics is not None:
        diagnostics[reason] = diagnostics.get(reason, 0) + 1


def inspect_form(form, args, diagnostics=None):
    fields = []
    unsupported = form.locator(
        'select:required, input:required[type=checkbox], '
        'input:required[type=radio], input:required[type=file], '
        'input:required[type=password]'
    )
    for control in unsupported.all():
        if control.is_enabled():
            record(diagnostics, 'unsupported_required_control')
            return None
    for field in form.locator('input, textarea').all():
        if not field.is_visible() or not field.is_editable():
            continue
        info = field.evaluate(r'''e => ({type:e.type, required:e.required, description:[e.name,e.id,e.placeholder,e.getAttribute('aria-label'),...(e.getAttribute('aria-labelledby')||'').split(/\s+/).map(id=>e.ownerDocument.getElementById(id)?.textContent||''),e.autocomplete,e.tagName,...Array.from(e.labels||[],l=>l.innerText)].join(' ')})''')
        if info['type'] in ('hidden', 'checkbox', 'radio', 'submit', 'button', 'file', 'password'):
            continue
        value = field_value(info['description'] + ' ' + info['type'], args)
        if value is not None:
            fields.append((field, value, info['description'].strip()))
        elif info['required']:
            record(diagnostics, 'unmapped_required_field')
            return None
    values = [f[1] for f in fields]
    if args.email not in values and args.phone not in values:
        record(diagnostics, 'contact_field_missing')
        return None
    first = getattr(args, 'first_name', 'Test')
    last = getattr(args, 'last_name', 'Lead')
    if first + ' ' + last not in values and not (
        first in values and last in values
    ):
        record(diagnostics, 'name_field_missing')
        return None
    buttons = form.locator('button, input[type=submit], [role=button]')
    for button in buttons.all():
        if not button.is_visible():
            continue
        if not button.is_enabled():
            continue
        if button.evaluate("e => e.type === 'reset'"):
            continue
        label = ' '.join(filter(None, [
            button.inner_text(),
            button.get_attribute('value'),
            button.get_attribute('aria-label'),
            button.get_attribute('title')
        ])).strip()
        if re.search(r'submit|send|contact|inquir|request|availability|get info', label, re.I):
            return fields, button
    record(diagnostics, 'submit_control_missing')
    return None


def collect_form_metadata(page, diagnostics):
    if diagnostics is None:
        return

    snapshots = []

    for frame in page.frames[:12]:
        try:
            snapshot = frame.locator('body').evaluate(r'''
                body => {
                    const attr = (e, name) =>
                        (e.getAttribute(name) || '').slice(0, 200);

                    const visible = e => {
                        const s = getComputedStyle(e);
                        return e.getClientRects().length > 0 &&
                            s.visibility !== 'hidden' &&
                            s.display !== 'none';
                    };

                    const describe = e => ({
                        tag: e.tagName,
                        type: attr(e, 'type'),
                        name: attr(e, 'name'),
                        id: attr(e, 'id'),
                        role: attr(e, 'role'),
                        placeholder: attr(e, 'placeholder'),
                        ariaLabel: attr(e, 'aria-label'),
                        ariaLabelledBy: attr(e, 'aria-labelledby'),
                        autocomplete: attr(e, 'autocomplete'),
                        required: !!e.required ||
                            attr(e, 'aria-required') === 'true',
                        disabled: !!e.disabled ||
                            attr(e, 'aria-disabled') === 'true',
                        readonly: !!e.readOnly,
                        visible: visible(e),
                        labels: Array.from(e.labels || [],
                            l => l.innerText.slice(0, 120))
                    });

                    return {
                        forms: Array.from(
                            body.querySelectorAll('form,[role=form]')
                        ).slice(0, 12).map(f => ({
                            id: attr(f, 'id'),
                            className: attr(f, 'class'),
                            visible: visible(f),
                            fields: Array.from(f.querySelectorAll(
                                'input,textarea,select,[role=textbox],[role=combobox]'
                            )).slice(0, 40).map(describe)
                        })),
                        customFields: Array.from(body.querySelectorAll(
                            'input,textarea,select,[role=textbox],[role=combobox]'
                        )).filter(e => !e.closest('form,[role=form]'))
                            .slice(0, 30).map(describe),
                        inquiryTriggers: Array.from(body.querySelectorAll(
                            'button,a,[role=button]'
                        )).filter(e => /contact|inquir|availability|request info|get info/i
                            .test((e.innerText || '') + ' ' + attr(e,'aria-label')))
                            .slice(0, 20).map(e => ({
                                text: (e.innerText || '').slice(0, 120),
                                id: attr(e, 'id'),
                                visible: visible(e),
                                target: attr(e, 'data-target'),
                                bsTarget: attr(e, 'data-bs-target'),
                                controls: attr(e, 'aria-controls'),
                                href: attr(e, 'href')
                            }))
                    };
                }
            ''', timeout=2000)
            snapshots.append({
                'frame_url': frame.url,
                'metadata': snapshot
            })
        except Error:
            continue

    diagnostics['dom_snapshot'] = snapshots


def find_form(page, args, diagnostics=None, budget=None):
    for frame in list(page.frames):
        if budget:
            budget.check()
        try:
            if frame.is_detached():
                record(diagnostics, 'detached_frame')
                continue
            candidates = frame.locator('form, [role=form]').all()
        except Error:
            record(diagnostics, 'frame_enumeration_error')
            continue
        for form in candidates:
            if budget:
                budget.check()
            record(diagnostics, 'forms_seen')
            try:
                if not form.is_visible():
                    record(diagnostics, 'hidden_forms')
                    continue
                record(diagnostics, 'visible_forms')
                found = inspect_form(form, args, diagnostics)
                if found:
                    return found
            except Error:
                record(diagnostics, 'form_inspection_error')
                continue
    return None



def open_safe_inquiry_modal(page, args, diagnostics, budget=None):
    pattern = re.compile(
        r"confirm availability|check availability|"
        r"request information|request info|get e.?price|"
        r"get today's price|contact dealer",
        re.I,
    )

    for button in page.get_by_role(
        "button", name=pattern
    ).all()[:12]:
        try:
            if not button.is_visible() or not button.is_enabled():
                continue

            unsafe = button.evaluate(
                "e => Boolean(e.form || "
                "e.closest('form,[role=form]') || "
                "e.getAttribute('type') === 'submit')"
            )

            if unsafe:
                continue

            record(diagnostics, "safe_modal_attempts")
            button.click(timeout=3000)

            for attempt in range(6):
                found = find_form(page, args, diagnostics, budget)

                if found:
                    record(diagnostics, "safe_modal_ready")
                    return found

                if attempt < 5:
                    page.wait_for_timeout(500)

            # Do not repeatedly activate unrelated controls.
            return None

        except Error:
            record(diagnostics, "safe_modal_error")
            continue

    return None


def prepare(page, args, inquiry, passive=False, diagnostics=None, budget=None):
    if not passive:
        for attempt in range(3):
            if budget:
                budget.check()
            cookie_result = resolve_cookie_preferences(page)
            if cookie_result == "COOKIE_CONTROL_DISMISSED":
                record(diagnostics, "cookie_control_dismissed")
                break
            if attempt < 2:
                page.wait_for_timeout(500)

    found = find_form(page, args, diagnostics, budget)
    if not found:
        for _ in range(2):
            if budget:
                budget.check()
            page.wait_for_timeout(500)
            found = find_form(page, args, diagnostics, budget)
            if found:
                break
    if not found and passive and getattr(args, 'probe_modal', False):
        found = open_safe_inquiry_modal(page, args, diagnostics, budget)
    if not found and passive:
        vehicle = urlparse(page.url)
        for link in page.get_by_role('link', name=inquiry).all()[:20]:
            href = link.get_attribute('href') or ''
            target = urlparse(urljoin(page.url, href))
            if (target.scheme, target.netloc) != (vehicle.scheme, vehicle.netloc):
                continue
            if target.path.rstrip('/') != vehicle.path.rstrip('/') + '/contact':
                continue
            record(diagnostics, 'contact_page_attempts')
            response = page.goto(target.geturl(), wait_until='domcontentloaded', timeout=12000)
            if response and response.status in (401, 403, 429):
                raise RuntimeError('Access challenge; stopped')
            if response and response.status >= 400:
                return None
            if re.search(r'just a moment|attention required|access denied', page.title(), re.I):
                raise RuntimeError('Access challenge; stopped')
            if (urlparse(page.url).scheme, urlparse(page.url).netloc) != (vehicle.scheme, vehicle.netloc):
                return None
            for attempt in range(5):
                found = find_form(page, args, diagnostics, budget)
                if found:
                    break
                if attempt < 4:
                    page.wait_for_timeout(600)
            break
    if not found and not passive:
        for role in ('button', 'link'):
            for button in page.get_by_role(role, name=inquiry).all()[:8]:
                try:
                    if not button.is_visible():
                        continue
                    if button.evaluate(
                        "e => Boolean(e.form || e.closest('form, [role=form]'))"
                    ):
                        continue
                    if role == 'link':
                        href = button.get_attribute('href') or ''
                        if href and not href.startswith(('#', 'javascript:')):
                            continue
                    button.click(timeout=2000)
                    for attempt in range(8):
                        if budget:
                            budget.check()
                        page.wait_for_timeout(500)
                        found = find_form(page, args, diagnostics, budget)
                        if found:
                            break
                    if found:
                        break
                except Error:
                    continue
            if found:
                break
    if not found:
        if passive and diagnostics is not None:
            diagnostics['passive_inquiry_buttons'] = page.get_by_role(
                'button', name=inquiry
            ).count()
        if budget:
            budget.check()
        collect_form_metadata(page, diagnostics)

        for attempt in range(6):
            if budget:
                budget.check()

            found = find_form(page, args, diagnostics, budget)

            if found:
                record(diagnostics, 'late_form_recovered')
                break

            if attempt < 5:
                page.wait_for_timeout(500)

        if not found:
            record(diagnostics, 'form_not_found')
            return None
    record(diagnostics, 'form_ready')
    fields, button = found
    # Dry run deliberately does not type into third-party forms (autosave risk).
    return fields, button, [description for _, _, description in fields]



def classify_submission(confirmation, responses):
    if any(r["rejected"] for r in responses):
        return "FAILED_SUBMISSION"

    if confirmation:
        return "CONFIRMED"

    if any(200 <= r["status"] < 300 for r in responses):
        return "ACCEPTED"

    return "UNVERIFIED"


def lead_response(response, dealer_host):
    from urllib.parse import urlsplit

    url = urlsplit(response.url)

    if response.request.method != "POST":
        return False

    host = (url.hostname or "").removeprefix("www.")

    if host != dealer_host:
        return False

    return bool(re.fullmatch(
        r"/api/lead/save/[^/]+/?",
        url.path,
        re.I
    ))


def submit(page, prepared, confirmation):
    fields, button, _ = prepared
    def evidence():
        matches = set()
        for frame in page.frames:
            try:
                body = frame.locator('body').inner_text(timeout=1500)
                matches.update(m.group(0).strip() for m in confirmation.finditer(body))
            except Error:
                continue
        return matches
    try:
        for field, value, _ in fields:
            field.fill(value, timeout=3000)
        if not button.is_enabled() or not button.evaluate(
            "e => !e.form || e.form.checkValidity()"
        ):
            return {
                'status': 'FAILED_VALIDATION',
                'submission_click_attempted': False,
                'error': 'Form validation failed before submission'
            }
        button.scroll_into_view_if_needed(timeout=5000)
        for attempt in range(3):
            resolve_cookie_preferences(page)
            try:
                button.click(trial=True, timeout=5000)
                break
            except Error:
                if attempt == 2:
                    raise
                page.wait_for_timeout(750)
        before = evidence()
    except Error as exc:
        return {
            'status': 'FAILED_VALIDATION',
            'submission_click_attempted': False,
            'error': str(exc)[:3000]
        }
    from time import monotonic

    dealer_host = (
        urlparse(page.url).hostname or ""
    ).removeprefix("www.")

    captured = []
    responses = []
    confirmations = set()
    click_error = None

    def listener(response):
        if lead_response(response, dealer_host):
            captured.append(response)

    page.context.on("response", listener)

    try:
        button.click(timeout=10000)

        deadline = monotonic() + 15

        while monotonic() < deadline:
            page.wait_for_timeout(250)
            confirmations.update(evidence() - before)

    except Error as exc:
        click_error = str(exc)[:1000]

    finally:
        page.context.remove_listener("response", listener)

    for response in captured:
        rejected = response.status >= 400
        body_read = False

        try:
            body = response.json()
            body_read = True

            if isinstance(body, dict):
                normalized = {
                    str(k).lower(): v
                    for k, v in body.items()
                }

                rejected = rejected or (
                    normalized.get("success") is False
                    or normalized.get("issuccess") is False
                    or normalized.get("accepted") is False
                    or bool(normalized.get("error"))
                    or bool(normalized.get("errors"))
                    or str(normalized.get("status", "")).lower()
                    in ("failed", "failure", "error", "rejected")
                )

        except (Error, ValueError):
            pass

        responses.append({
            "endpoint": urlparse(response.url).path,
            "status": response.status,
            "rejected": rejected,
            "body_read": body_read
        })

    status = classify_submission(confirmations, responses)

    if click_error and status == "ACCEPTED":
        status = "UNVERIFIED"

    result = {
        "status": status,
        "submission_click_attempted": True,
        "submission_responses": responses
    }

    if confirmations:
        result["confirmation"] = sorted(confirmations)[0][:300]

    if click_error:
        result["error"] = click_error
    elif status == "FAILED_SUBMISSION":
        result["error"] = "Lead endpoint reported rejection"
    elif status == "UNVERIFIED":
        result["error"] = "No reliable submission acceptance observed"

    return result


def resolve_cookie_preferences(page):
    import re
    from playwright.sync_api import Error

    roots = (
        "#ca-consent-root",
        "#termly-code-snippet-support",
        "[role=dialog]",
        "[aria-label*=cookie i]",
        "[data-termly-part=banner]",
    )

    accepted = re.compile(
        r"^(accept all(?: cookies)?|"
        r"accept(?: cookies)?|"
        r"allow all(?: cookies)?|"
        r"agree to all|"
        r"accept all and continue|"
        r"accept all cookies and continue|"
        r"allow all cookies and continue|"
        r"reject all(?: cookies)?|"
        r"decline(?: all)?(?: cookies)?|"
        r"deny(?: all)?(?: cookies)?|"
        r"only necessary(?: cookies)?)$",
        re.I
    )

    for frame in list(page.frames):
        for selector in roots:
            try:
                containers = frame.locator(selector)

                for i in range(min(containers.count(), 10)):
                    root = containers.nth(i)

                    if not root.is_visible():
                        continue

                    controls = root.locator(
                        "button, [role=button], "
                        "input[type=button], a"
                    )

                    for j in range(min(controls.count(), 40)):
                        control = controls.nth(j)

                        if not control.is_visible():
                            continue

                        values = [
                            control.inner_text(timeout=1000),
                            control.get_attribute("aria-label"),
                            control.get_attribute("value"),
                            control.get_attribute("title"),
                        ]

                        labels = [
                            " ".join(v.split())
                            for v in values if v
                        ]

                        if not any(
                            accepted.fullmatch(v)
                            for v in labels
                        ):
                            continue

                        if not control.is_enabled():
                            continue

                        control.click(timeout=3000)
                        try:
                            control.wait_for(
                                state="hidden", timeout=4000
                            )
                            return "COOKIE_CONTROL_DISMISSED"
                        except Error:
                            continue

            except Error:
                continue

    return "NO_MATCHING_COOKIE_CONTROL"
