# Dealership Inquiry Automation

A Python and Playwright-based automation tool that automatically discovers new vehicle inventory, selects a vehicle, identifies and completes its inquiry form, submits a test inquiry and verifies the submission result.

The tool is designed to work with different dealership websites using their homepage URLs, without requiring hardcoded inventory or vehicle URLs.

## 1. Features

- Automatic new vehicle inventory discovery
- Dynamic vehicle selection and identity verification
- Automatic inquiry form detection
- Dynamic contact field identification
- Automatic cookie banner handling
- Live inquiry submission
- Website confirmation and HTTP response verification
- Single and multiple dealership URL support
- Individual execution logs
- Duplicate submission protection
- Zero LLM calls during execution
- No external AI services or API keys required

## 2. Installation

### Prerequisites

- Python 3.10 or above
- Git
- Internet connection

### Clone the repository

```bash
git clone https://github.com/AdityaB09/dealership-inquiry-prototype.git
cd dealership-inquiry-prototype
```

### Install dependencies

```bash
pip install -r requirements.txt
python -m playwright install chromium
```

## 3. Contact Configuration

The `config.example.json` file contains the default contact information used for the evaluation.

```json
{
    "first_name": "Test",
    "last_name": "Lead",
    "email": "test.lead@example.com",
    "phone": "2025550142",
    "zip": "60601",
    "message": "Test inquiry for authorized automation evaluation.",
    "deadline": 120,
    "submission_db": "submissions.sqlite3"
}
```

The contact information can be updated according to the evaluation requirements.

## 4. Enter Dealership URLs

Open the `urls.txt` file and replace its contents with the dealership homepage URLs you would like to evaluate.

Enter one URL per line.

### Single dealership evaluation

```text
https://www.findlayacura.com/
```

### Multiple dealership evaluation

```text
https://www.findlayacura.com/
https://www.findlaygmc.com/
https://www.longotoyota.com/
```

The tool is not restricted to ten URLs. It is designed to process a single dealership or multiple dealerships from the same input file.

No changes to the Python source code are required when providing new dealership URLs.

## 5. Run the Automation

```bash
python benchmark.py --urls urls.txt --submit --authorize-live
```

The same command can be used for both single and multiple dealership evaluations.

The automation processes each dealership individually and records its execution result.

## 6. Automation Workflow

```text
Dealership Homepage
        |
        v
New Inventory Discovery
        |
        v
Vehicle Selection
        |
        v
Vehicle Identity Verification
        |
        v
Inquiry Form Discovery
        |
        v
Contact Information Entry
        |
        v
Inquiry Submission
        |
        v
Confirmation Verification
        |
        v
Execution Result
```

The entire workflow is handled through browser automation without requiring manual intervention during normal execution.

## 7. Real-World Dealership Evaluation

Live testing was conducted across ten dealership websites on December 19 and December 20, 2026.

| No. | Dealership | Homepage URL | Result |
|---:|---|---|---|
| 1 | Findlay Acura | https://www.findlayacura.com/ | Confirmed |
| 2 | Findlay GMC | https://www.findlaygmc.com/ | Confirmed |
| 3 | Schaumburg Honda | https://www.schaumburghondaautos.com/ | Previously reported HTTP acceptance |
| 4 | Longo Toyota | https://www.longotoyota.com/ | Confirmed |
| 5 | Ricart Ford | https://www.ricartford.com/ | Confirmed |
| 6 | Mazda of Lodi | https://www.mazdaoflodi.com/ | Confirmed |
| 7 | Paradise Chevrolet | https://www.paradisechevrolet.com/ | Confirmed |
| 8 | Beach Ford | https://www.beachford.com/ | Confirmed |
| 9 | Stingray Chevrolet | https://www.stingraychevrolet.com/ | Confirmed |
| 10 | Bomnin Chevrolet | https://www.bomninchevrolet.com/ | Confirmed |

### Evaluation Summary

| Metric | Result |
|---|---:|
| Dealerships evaluated | 10 |
| Homepage navigation | 10/10 |
| New inventory discovery | 10/10 |
| Vehicle discovery | 10/10 |
| Vehicle identity verification | 10/10 |
| Inquiry form discovery | 10/10 |
| Inquiry form preparation | 10/10 |
| Verified website confirmations | 9/10 |
| Previously reported HTTP acceptance | 1 |
| Latest confirmed submission rate | 90% |
| LLM calls during execution | 0 |

## 8. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core automation and execution logic |
| Playwright | Browser automation and website interaction |
| Chromium | Browser execution |
| SQLite | Submission tracking |
| JSON | Configuration and structured execution results |

The solution uses browser-based discovery, dynamic element identification and rule-based decision-making without relying on LLMs or external AI services during execution.

## 9. Known Limitations

- Dealership websites use different layouts, form structures and third-party integrations, which may require additional handling for previously unseen websites.
- Cookie consent banners, CAPTCHA and bot protection mechanisms may affect automated browser interactions.
- Some dealerships may require additional contact information or have specific form validation requirements.
- Submission confirmation mechanisms vary across dealerships, including website confirmation messages and HTTP responses.
- Execution time may vary depending on website responsiveness, inventory size and third-party services.

Future improvements will focus on broader dealership compatibility, more reliable form interaction, improved recovery mechanisms and faster execution across larger sets of URLs.  


## 10. A Personal Note

I genuinely enjoyed working on this assignment because it was something new and very different from the projects I have worked on before.

Over these 10 days, I gave my best to understand how different dealership websites work and build a solution that could handle their different structures without relying on LLMs or AI calls during execution. There were many instances where something worked perfectly on one website but failed on another. Figuring out why that happened and finding a way to solve it was one of the most interesting parts of this project for me.

I am not sure how the solution will perform on the new URLs you will provide during the evaluation, but I am excited to see the results. Regardless of the outcome, I would like to continue working on this project, make it more robust and build something that can reliably handle many more dealership websites beyond these ten.

Thank you for giving me the opportunity to work on something so unique. I learned a lot in these 10 days, and I am genuinely glad that I got the chance to build something different.

**Aditya Bagayatkar**