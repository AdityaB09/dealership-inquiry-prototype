# Dealership Inquiry Automation

A Python and Playwright command-line tool that automatically
discovers new vehicles on dealership websites and submits
vehicle inquiries using test contact information.

The tool uses deterministic browser automation.
It makes zero LLM calls.

## Requirements

- Python 3.10 or newer
- pip
- Playwright Chromium
- Internet connection

## Setup

Clone the repository:

```bash
git clone https://github.com/AdityaB09/dealership-inquiry-prototype.git
cd dealership-inquiry-prototype
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Activate on macOS or Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
python -m playwright install chromium
```

## Usage

View all supported command-line options:

```bash
python main.py --help
```

### Dry run

```bash
python main.py --url "https://DEALERSHIP-HOMEPAGE"
```

The dry run attempts to discover the inventory, select a vehicle,
open its details page and locate the inquiry form without
submitting an inquiry.

### Authorized live submission

```bash
python main.py --url "https://DEALERSHIP-HOMEPAGE" --submit --authorize-live --first-name Test --last-name Lead --email "YOUR_AUTHORIZED_TEST_EMAIL" --phone "YOUR_AUTHORIZED_TEST_PHONE" --zip 60607 --message "Authorized vehicle inquiry automation test" --deadline 120
```

Replace the homepage and contact placeholders with the supplied
dealership URL and authorized test contact information.

Use the live submission mode only on websites where testing
and submission are authorized.

No manual browser interaction is intended after launching
the command.

## How It Works

1. Opens the supplied dealership homepage.
2. Discovers the new vehicle inventory page.
3. Identifies a vehicle from the available listings.
4. Opens the vehicle details page.
5. Locates the inquiry form or supported inquiry modal.
6. Populates the form using the supplied test information.
7. Submits the form when live submission is authorized.
8. Checks available confirmation evidence and reports the result.

The homepage, inventory URL and vehicle URL are not required
to be hard-coded.

The implementation includes platform-specific discovery,
generic discovery fallbacks, cookie handling, deadline controls
and submission tracking.

## Submission Verification

The tool distinguishes confirmed submissions from failed
or unverified attempts.

A successful button click alone is not treated as sufficient
evidence of a confirmed submission.

A local SQLite submission ledger helps prevent duplicate
submissions and preserves uncertain submission outcomes.

## Testing

Run the automated test suite:

```bash
python -m unittest discover -s tests -v
```

Development testing included:

- Inventory and vehicle discovery
- Inquiry form detection
- Platform-specific discovery
- Submission confirmation handling
- Duplicate submission prevention
- Submission ledger recovery
- Deadline and failure handling
- Read-only benchmarking across dealership websites

Previous development testing included a confirmed live
submission. Automated tests and dry runs are not counted
as successful live submissions.

The requested seven-out-of-ten live submission target has
not yet been independently established.

## Known Limitations

Dealership websites vary significantly in their structure
and third-party integrations.

Some websites may use:

- CAPTCHA or bot protection
- Dynamically generated inventory pages
- Embedded third-party inquiry forms
- Custom validation requirements
- Unsupported dealership platforms
- Delayed or ambiguous submission confirmations

These conditions can prevent discovery, submission or
confirmation.

The tool does not attempt to bypass CAPTCHA or access controls.

## Technology

- Python
- Playwright
- Chromium
- SQLite
- unittest

No AI agent, LLM API, API key or hosted backend is required.
