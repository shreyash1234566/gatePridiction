# Exhaustive question audit

For the current signed-in Chrome route and its readiness limits, begin with
`START_HERE.md`. The commands below also document the older separate-profile
fallback; do not run it alongside the Chrome extension.

This workflow reviews every record in the root `Q.json` (currently **1,625**
records in 25 paper groups, not the roughly 11,600 mentioned in discussion).
The supplied 2017 Session 2 PDF has 65 additional questions not yet in
`Q.json`; its image-backed draft is in
`work/reconstruction/GATE_CS_2017_2_candidates.json`. Source text and
options still require verification. It does not use the old 200-question gold
set. The source-inventory repair changed `Q.json` with a saved checkpoint;
the browser labeling pipeline does not change either source JSON file. Its
working output is `audit_pipeline/work/audited_dataset.json`.

## Browser-only workflow

**No provider API is used.** The old `audit.py run` and
`taxonomy_review.py run` commands are deliberately disabled. The approved
same-profile route is the unpacked extension in `chrome_extension/` plus the
loopback-only `chrome_bridge.cjs`. The extension has access only to the five
named chat sites and `127.0.0.1:47653`; it does not request cookie, debugger,
or all-sites permissions. It opens fresh tabs in your signed-in Chrome profile
and never reuses the five existing conversations. The two imported pilot votes
are preserved. The older `browser_runner.cjs` below remains a separate-profile
fallback, not the same-profile route. **The extension is saved but not installed:**
Chrome's extension-management page was blocked to automated browser control.
Do not treat these files as a running audit until you manually load and test it.

To install manually, open Chrome's Extensions management page yourself, enable
Developer mode, choose **Load unpacked**, and select the full
`E:\GATE PRIDICTION\audit_pipeline\chrome_extension` folder. Review the listed
site permissions before confirming; stop if Chrome asks for anything broader.
From a terminal in the repository root, run `node audit_pipeline/chrome_bridge.cjs`.
Open the extension's dashboard from its toolbar button, paste the 64-character
token printed by the bridge, and choose the bounded three-review pilot first.
Keep both the dashboard tab and bridge terminal open while a run is active.
If Chrome or a site interrupts the run, inspect `work/browser_runner_state.json`;
never erase or automatically replay a `sent_or_sending` checkpoint. The
same-profile extension has not yet completed a live pilot, so unattended full
operation is not verified. Source-image upload in this extension is deliberately
not enabled: such a question stops before sending until that UI path is tested.

The candidate taxonomy combines 2026/2027 CS/GA scope with historical 2015
scope so that older Software Engineering, Web Technologies, and Numerical
Methods questions have possible homes. General Aptitude has its own Spatial
Aptitude topic, and several unambiguous duplicate names were removed. It now
contains 97 topics and 622 candidate micro-topics. **It is not a frozen truth
map yet**: all 622 candidates
must pass the independent topic review and any disagreements/moves/gaps must be
resolved. The question-label gate remains closed until then. Earlier two votes
on the unchanged Divide and Conquer topic remain valid because their exact
prompt and official source PDFs still match.

The browser runner is unattended after sign-in. It sends one blind prompt in
a fresh conversation, waits for a complete JSON response, imports it through
the strict validator, and only then advances. First three votes are ChatGPT,
DeepSeek, and Z.ai/GLM. Gemini is used if those three do not agree; Claude is
used if four votes still lack a three-vote consensus. It never silently
repairs malformed JSON, invents a vote, or continues after a site error.
Question review is now blocked until the 97-topic taxonomy audit has resolved
every candidate concept and any agreed gaps. At that point the program writes
`work/frozen_labels.json` and gives models only its approved concept IDs.
Models return an ID, not a free-form final spelling; the output subject,
topic, and micro-topic strings come from that frozen map. If the taxonomy
contains unresolved renames, moves, removals, duplicate canonical names, or
agreed missing micro-topics, it stops instead of labeling against a dirty map.

The commands below are for the older **separate-profile fallback only**. They
would require a new login and are not the requested same-Chrome route. Use
`START_HERE.md` and the unpacked extension instead. For maintainers only:

```powershell
$env:AUDIT_PYTHON = 'C:\Users\ayush\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
node audit_pipeline/browser_runner.cjs setup
node audit_pipeline/browser_runner.cjs check
node audit_pipeline/browser_runner.cjs run --limit 3
node audit_pipeline/browser_runner.cjs status
node audit_pipeline/browser_runner.cjs run
```

`setup` is the one-time sign-in step; complete login yourself in the newly
opened browser and press Enter in the terminal. `check` verifies the current
model/mode UI on all five sites without sending a question. The three-job
pilot sends real prompts. The final `run` continues from saved votes and can
take a long time; keep the machine and terminal running. Use `--kind taxonomy`
or `--kind question` to restrict work. If Node cannot locate its bundled
Playwright dependency, run `npm install --prefix audit_pipeline`.
After each question vote, the runner regenerates the working audit report.
It does not automatically publish or overwrite the final `Q_audited.json`;
that remains a separate, gated step after reviewing unresolved records.

`work/browser_runner_state.json` is the checkpoint. On a missing answer,
timeout, login/rate-limit wall, invalid JSON, unexpected model, or changed
page, the process halts and writes the error, URL, screenshot, and diagnostic
text under `work/browser_answers/`. Previous votes remain append-only. A job
marked `sent_or_sending` must be inspected before any retry: the website may
have received it even if the process crashed. A stale lock file also requires
checking that the old process has stopped before removing it. There is no
automatic duplicate submission or CAPTCHA bypass. Terminal output and the
state file are the failure alert; this is not a background notification service.
For questions with a verified source-page PNG, the runner uses the site's
upload control and requires visible attachment evidence before sending. If
that site's upload UI cannot confirm the attachment, the job halts unsent.

1. Put the four official syllabus PDFs and any official question papers being
   checked into `audit_pipeline/work/sources/`. The exact official URLs for
   2022–2026 papers are in `source_registry.json`. The 2026/2027 CS and GA syllabus
   PDFs are needed by the taxonomy reviewer.
2. Run `python audit_pipeline/audit.py prepare` and inspect the printed source
   flags and `work/taxonomy_duplicate_candidates.json` (created by `report`).
3. Alternatively, use `web_review.py taxonomy-next --slot web_chatgpt --out
   audit_pipeline/work/handoff/taxonomy_chatgpt.txt` to make the first blind
   syllabus prompt. Send it to the selected reasoning model in a new web
   chat. Save its JSON response, then import it with `taxonomy-submit`.
   Repeat in slot order: `web_chatgpt`, `web_deepseek`, `web_glm`, then
   `web_gemini` and `web_claude` only when additional decisions are needed. Each slot is blind
   to the others. There are 89 taxonomy topics. Run `taxonomy_review.py
   report` to update the approval gate.
4. For manual recovery, use `web_review.py question-next --slot web_chatgpt --out
   audit_pipeline/work/handoff/question_chatgpt.txt` to make a blind question
   prompt. Send it to the same named website, save JSON, and use
   `question-submit` to import. Repeat for the other sites in slot order.
   The first three reviews are required for every question; fourth and fifth
   are requested only when three matching decisions have not emerged. The importer
   checks the concept ID, evidence quotes, input hashes, reviewer order,
   site URL, and duplicate submissions. `web_review.py progress` shows
   completed counts. The vote logs are append-only and resumable.
5. Run `python audit_pipeline/audit.py report` to regenerate the dataset and
   taxonomy gap proposals from saved votes. `python audit_pipeline/audit.py
   publish` creates the root `Q_audited.json` only if **every** question is
   accepted. Publication fails closed otherwise.

Example import after a browser answer is saved to a local JSON file:

```powershell
python audit_pipeline/web_review.py question-submit --slot web_chatgpt --id q0001_a16b70ec --model "model shown in browser" --url "https://chatgpt.com/c/..." --file audit_pipeline/work/handoff/answer.json
python audit_pipeline/web_review.py taxonomy-submit --slot web_chatgpt --subject Algorithms --topic "Algorithm Design: Divide and Conquer" --model "model shown in browser" --url "https://chatgpt.com/c/..." --file audit_pipeline/work/handoff/taxonomy_answer.json
```

Every response must contain a full path concept ID, an independently checkable
solution derivation, and exact quotes from the question.
The code rejects invalid IDs and unsupported evidence quotes. It does not
treat a model's self-reported confidence as a calibrated probability.

`accepted` requires at least three matching votes, taxonomy approval, and no
source flags. `provisional` means a leading label
exists but lacks that evidence. `unresolved` means the votes indicate a gap,
missing evidence, or disagreement. Questions with no votes are `not_reviewed`.
All categories remain in the output so no question silently disappears.
The report also lists conflicting old labels for duplicate questions in
`work/legacy_label_conflicts.json`; those old labels are never shown to the
model reviewers.

## Source verification

`source_registry.json` records official paper links and may contain question
specific entries keyed by generated question ID. A verified source record can
provide `question_number`, `source_text_verified: true`, and
`assets_verified: true` once the paper text and any needed figures/code have
actually been checked. A URL alone does not verify a transcription.

For the 2022–2026 papers, the source verifier compares each question to a local
copy of the official PDF. With `pypdf` installed, run, one paper at a time:

```powershell
python audit_pipeline/source_verify.py --paper-id GATE_CS1_2026 --pdf audit_pipeline/work/sources/CS1_2026.pdf
python audit_pipeline/source_verify.py --paper-id GATE_CS2_2026 --pdf audit_pipeline/work/sources/CS2_2026.pdf
python audit_pipeline/audit.py prepare
```

The verifier accepts only strong machine matches of question text **and
options** (default score threshold 0.95), and records the PDF checksum, page,
and similarity score in `work/source_registry_auto.json`. Visual questions
also receive rendered page images for the models. A similarity score is still
not a semantic proof. The official paper
URLs are in `source_registry.json`; place PDFs from those URLs at the shown
paths before verifying. The main `python` on this machine lacks `pypdf`, but
Codex's bundled Python includes it.

The PDFs for 2022–2026 have been downloaded to the ignored `work/sources`
directory and checked. At the conservative threshold, **173 of 518** records
in those eight papers have a strong machine match. All other records stay
flagged; low matches must not be interpreted as false questions, because PDF
text extraction and formatting can differ. The 2022 PDF contains 65 numbered
questions while this dataset has 63 records for that paper. The verifier
searches all source question numbers so a missing item cannot shift every
subsequent link. Historical papers before 2022 are not yet source-linked.

## Which websites to open

The web slots are ChatGPT Think, DeepSeek DeepThink, Z.ai GLM-5.3 Deep Think
**High**, Gemini Pro, and Claude Sonnet **High**, in that order. Max is not
used. The runner verifies the visible controls before sending each prompt;
if a site changes them, it stops. Separate fresh chats preserve independence.
The pilot should be inspected before a full run. Browser UI, model availability,
usage limits, and visual question handling can change; there is no guaranteed
100% accurate or permanently unattended path through third-party chat sites.

The current repository does not include verified links and figures for every
historical question. As a result, this workflow will initially produce
provisional or unresolved labels. Do not set verification flags without an
actual source comparison. A changed question file or taxonomy cannot be
combined with old model votes; preserve the old `work` directory as an audit
record and prepare a new run.

## Taxonomy

The current `golden_taxonomy.json` is treated as a candidate vocabulary.
Potential duplicate names are reported, and models can return
`taxonomy_gap` rather than force a semantically wrong path. Gap proposals are
collected in `work/taxonomy_gap_proposals.json`. Any revised taxonomy requires
a new full run because earlier votes used different allowed concepts.
The current candidate map is **not** a verified final syllabus map: it
contains near-duplicate wordings and potentially misplaced concepts. A
three-model consensus does not mathematically prove that every label is true.

`taxonomy_review.py` independently checks all 89 topics against the official
2026 and revised 2027 CS and GA syllabus PDFs. It records candidate aliases,
misplaced concepts, gaps, and disagreements without silently rewriting the
taxonomy. An alias is only eligible when at least three reviewers agree on the exact
target; similar names such as LR and LL parsing are not automatically merged.

This pipeline can prove coverage and structural validity. Agreement among
models cannot prove semantic perfection, especially when they share missing
source material or an incorrect taxonomy.
