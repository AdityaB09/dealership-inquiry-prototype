# Inventory extraction patterns adapted from agelter/ford-scrape.
# Upstream commit: 5e5afd8335e3008df84160d1b91ec6273963e5f4
# MIT license: THIRD_PARTY_FORD_SCRAPE_LICENSE.md

import re
from urllib.parse import urljoin, urlparse, unquote

VIN = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$", re.I)


def valid_candidate(base, href, vin):
    if not isinstance(href, str) or not isinstance(vin, str):
        return None

    if not VIN.fullmatch(vin.strip()):
        return None

    decoded = unquote(href)

    if any(x in decoded for x in ("{{", "}}", "${", "<%", "%>")):
        return None

    if not href or href.startswith(("#", "javascript:")):
        return None

    url = urljoin(base, href)
    parsed = urlparse(url)
    origin = urlparse(base)

    if parsed.scheme not in ("http", "https"):
        return None

    if parsed.netloc != origin.netloc:
        return None

    if parsed.path == origin.path:
        return None

    if re.search(
        r"used|preowned|pre-owned|finance|payment|service|trade",
        parsed.path,
        re.I,
    ):
        return None

    if re.search(r"(?:open-payment|tab)=", parsed.query, re.I):
        return None

    return url.split("#")[0]


def platform_candidates(page):
    rows = page.evaluate(r'''
        () => {
            const result = [];

            const selectors = [
                '.srpVehicle.hasVehicleInfo',
                '.vehicle.list-view.new-vehicle.publish',
                '.gv-inventory-list li[data-vin]',
                '[data-vin][data-year]'
            ];

            const cards = Array.from(document.querySelectorAll(
                selectors.join(',')
            )).slice(0, 300);

            for (const card of cards) {
                if (result.length >= 300) break;
                if (card.hidden ||
                    card.getAttribute('aria-hidden') === 'true') continue;

                const vin = card.getAttribute('data-vin') ||
                    ((card.textContent || '').slice(0, 12000).match(
                        /\b[A-HJ-NPR-Z0-9]{17}\b/i
                    ) || [])[0];

                if (!vin) continue;

                for (const a of Array.from(
                    card.querySelectorAll('a[href]')
                ).slice(0, 50)) {
                    if (result.length >= 300) break;
                    const href = a.getAttribute('href') || '';

                    if (href.toUpperCase().includes(vin.toUpperCase()) ||
                        /vehicle|inventory|details|\/new-/i.test(href)) {
                        result.push({vin, href});
                    }
                }
            }

            const vehicles = window.DDC?.dataLayer?.vehicles;

            if (Array.isArray(vehicles)) {
                for (const vehicle of vehicles.slice(0, 300)) {
                    if (result.length >= 300) break;
                    const href = vehicle.link ||
                        vehicle.url ||
                        vehicle.detailUrl;

                    if (vehicle.vin && href) {
                        result.push({
                            vin: vehicle.vin,
                            href
                        });
                    }
                }
            }

            return result.slice(0, 300);
        }
    ''')

    output = []

    for row in rows:
        candidate = valid_candidate(
            page.url,
            row.get("href"),
            row.get("vin"),
        )

        if candidate and candidate not in output:
            output.append(candidate)

    return output
