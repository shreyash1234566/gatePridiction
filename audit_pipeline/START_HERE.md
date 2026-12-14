# Start here: browser-only GATE audit

## Honest readiness state (28 September 2026)

The project is **not yet ready for an unattended full question run**. It now
has 1,625 question records in `Q.json` across 25 paper groups—not the 11,600+
records discussed earlier. Those 25 groups have 65 questions each, after
replacing the incorrect 2016 Set 1 copy with questions extracted from its own
paper and inserting four omitted questions (2012 Q60, 2014 Set 1 CS Q20,
2022 Q43–44). A checkpoint of the original file is in
`work/reconstruction/Q_before_source_repair.json`. The local `pdf` folder also
contains a *different* 2017 Session 2 paper: all 65 questions are still
absent from `Q.json`. Its 65 page-linked, OCR-searchable draft records are in
`work/reconstruction/GATE_CS_2017_2_candidates.json`, but exact text and
options need image-level verification before insertion. The two 2026 source
papers are in `audit_pipeline/work/sources`. **Do not treat the current 1,625
as a complete or fully verified 2011–2026 bank.**

The 2011 copy is an image-only scan, so ordinary PDF text extraction matches
0/65 questions. Page screenshots are now linked in `Q.json` for all 65
reconstructed 2016 Set 1 questions and every one of the 126 questions found by
the current diagram/graph/table cue detector (193 records have image paths in
total). All paths exist. This does **not** prove every visual question was
detected, or that all text and answers are correct. See
`work/visual_evidence_report.json`. A full question-by-question transcription
and answer-key audit remains open; source similarity alone is not proof.

The candidate map now covers historical Software Engineering, Web
Technologies, and Numerical Methods as well as modern syllabus areas. Its
**622 exact micro-topic names still need review**. Only two syllabus votes
have been saved; no question votes have been saved. A model's agreement is
not a mathematical certificate of 100% correctness. The browser labeling
pipeline does not overwrite `Q.json`, rejects unmatched source text and
images, and blocks publication while source gaps remain.

The local browser extension files and bridge exist, and code tests pass. **The
extension has not been installed or run through a live three-job pilot.** Site
interfaces can change; do not treat code checks as a guarantee of unattended
operation or 100% label accuracy.

## What to install

Only load the project's own unpacked Chrome extension at
`E:\GATE PRIDICTION\audit_pipeline\chrome_extension`. No Playwright
extension, API key, browser-profile copy, or second Chrome installation is
needed for this route. It opens new chat tabs in the same signed-in Chrome
profile; your five existing conversations remain untouched. Chrome's extension
management page must be operated by you manually; automation was denied there.

1. In your **already signed-in Chrome** window, manually open the Extensions
   management page (`chrome://extensions`). Turn on **Developer mode**.
2. Click **Load unpacked** and choose the complete folder above, not an
   individual file. Pin **GATE Syllabus Audit (Local)** if you like.
3. Review permissions. They should be the five chat sites plus local
   `127.0.0.1:47653`, with tabs/scripting. Stop if the permission list is broader.
4. After any later change to extension files, click **Reload** for this
   extension on that same page before retrying.

Sign in normally to ChatGPT, DeepSeek, Z.ai, Gemini, and Claude in this Chrome
profile. The project uses ChatGPT Think and DeepSeek DeepThink first, Z.ai
GLM-5.3 Deep Think **High** third, Gemini Pro fourth only if needed, and Claude
Sonnet **High** fifth only if needed. It never intentionally chooses Max.
Do not paste credentials into the extension. It does not use provider APIs.

## Check the local data first

In PowerShell, go to `E:\GATE PRIDICTION` and run:

```powershell
Set-Location 'E:\GATE PRIDICTION'
$env:AUDIT_PYTHON = 'C:\Users\ayush\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
& $env:AUDIT_PYTHON audit_pipeline/paper_inventory.py
& $env:AUDIT_PYTHON audit_pipeline/readiness.py
```

The expected current result is **NOT READY**. The inventory is a diagnostic:
its first-ten-question matching scores do not certify paper identity. The
batch source check is resumable and checkpoints each paper. Run it after the
PDFs are present:

```powershell
& $env:AUDIT_PYTHON audit_pipeline/source_verify_batch.py
& $env:AUDIT_PYTHON audit_pipeline/audit.py prepare
& $env:AUDIT_PYTHON audit_pipeline/readiness.py
```

These commands have already been run once on the current copies. Re-run after
you replace or add a PDF. Low matches remain unverified. Official provenance
is tracked separately and remains missing for many older copies. The 2011
scan and five other image-heavy papers have now had a local Windows OCR pass.
The OCR saves each page image, word-line geometry, and a tentative location
for each dataset question in `audit_pipeline/work/ocr`. It does **not** clear
source flags, because OCR can misread symbols, answer options, tables, and
diagrams. To repeat it for a replaced scanned PDF (no provider API or new
extension needed):

```powershell
& $env:AUDIT_PYTHON audit_pipeline/ocr_pdf.py --paper-id GATE_CS_2011 --locate
& $env:AUDIT_PYTHON audit_pipeline/audit.py prepare
```

The 2016 cross-paper collision has been removed, but its Set 1 extracted
formulae/figures and mirrored answer key still need final visual checks. The
2017 Session 2 draft and the broader source-transcription audit remain. Do **not**
start the full question stage until these blockers and the taxonomy review are
resolved.

## Bounded browser pilot, then syllabus review

The syllabus-review stage can be piloted while source repair is ongoing.
To start the local bridge in the same PowerShell window:

```powershell
node audit_pipeline/chrome_bridge.cjs
```

Keep that window open. It prints one local 64-character token. Click the
extension icon, choose **Open audit dashboard**, paste the token into the
dashboard, and click **Connect**. The token is only for this local bridge;
never paste it into an AI chat or share it publicly.

Click **Run 3-job pilot** first. The extension should open one fresh chat at a
time, select/check the required reasoning mode, paste the prepared prompt,
wait for a complete JSON answer, save it locally, validate it, and only then
continue. Inspect the dashboard and the newly generated files in
`audit_pipeline\work\browser_answers\`. Two earlier independent syllabus
votes already exist, so three *jobs* do not necessarily equal one complete
three-model topic review. If the pilot succeeds, use **Continue syllabus
audit**. Leave Chrome, the dashboard, and PowerShell open; the machine must
stay awake. Expect site limits and occasional halted jobs, not a guaranteed
overnight completion.

The final question stage remains blocked until the exact label map is frozen
and each question has source evidence. Accepted output is not automatically
published. The guarded publication command is:

```powershell
& $env:AUDIT_PYTHON audit_pipeline/audit.py publish
```

It refuses to publish if any question remains unaccepted. The original
`Q.json` and `golden_taxonomy.json` are not overwritten by publication.

## If something goes wrong

The extension stops at the first missing control, wrong model/mode, login or
rate-limit wall, missing/invalid answer, timeout, or importer error. It leaves
the failed tab open. Earlier validated votes remain saved. The bridge's
checkpoint is `audit_pipeline\work\browser_runner_state.json`; diagnostics
are in `audit_pipeline\work\browser_answers\`. A checkpoint marked
`sent_or_sending` may already have reached the website. **Do not erase it or
press Run again blindly.** Record the error and resolve that exact job first.
The extension does not yet support attaching verified source-page images, so
it halts such a question before sending. It also cannot solve CAPTCHAs or
silently bypass provider limits.

No email/phone notification service has been installed. The dashboard and
local checkpoint are the current error alert, so keep the dashboard visible.
If you need remote notifications or true unattended operation, that is a
separate integration and must be tested before relying on it.
