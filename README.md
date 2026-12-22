# BriefReady — Project Brief Review

> **Team Cithes** — Cithes R, Yukesh Hari S, Jeya Harini S  
> Turn any pasted client chat or email into a grounded, editable project brief, deliverables checklist, and prioritised client question list — **without inventing assumptions**.

---

## Quick Start (Zero Dependencies — Runs in 3 Seconds)

Requires **Python 3.9+** (standard library only — no `pip install` needed for local run).

```bash
# 1. Unzip and enter folder
cd BriefReady-TeamCithes

# 2. Start the server (opens http://127.0.0.1:8000 automatically)
python run.py
```

- **Windows:** Double-click `start.bat` or run `python run.py`
- **macOS / Linux:** Run `./start.sh` or `python3 run.py`
- **Run Automated Tests:**
  ```bash
  python -m unittest discover -s tests -v
  ```

---

## Key Features Implemented

1. **Side-by-Side Verbatim Source Inspector:** Displays the client's original pasted message alongside the review with interactive color-coded phrase highlights (`Confirmed` in green, `Unclear / Vague` in amber). Clicking any quoted citation jumps straight to its exact substring in the original text.
2. **Zero-Hallucination Grounding Verifier:** Every `Confirmed` and `Unclear` item passes a strict server-side substring verifier proving it exists verbatim in the source text. Unresolved fields are explicitly marked **`To be confirmed`**.
3. **12-Category Vague Term Lexicon:** Flags subjective and open-ended wording (`modern`, `quickly`, `simple`, `ASAP`, `standard features`, `etc.`, `affordable`, `some content`, etc.) with plain-English risk explanations and targeted clarifying questions.
4. **9-Dimension Missing Decision Audit:** Checks Goal, Page/Screen Scope, Core Features, Timeline, Budget, Tech Stack/Hosting, Client Responsibilities/Content, Revisions, and Definition of Done.
5. **Live Readiness Score & Ambiguity Risk Meter:** Updates dynamically in real time as you edit fields or resolve `To be confirmed` placeholders.
6. **Fully Editable Brief & Deliverables Checklist:** Edit every section inline, add/remove/check off deliverables, toggle `Confirmed` vs `To be confirmed`, and export to **Markdown (`.md`)**, **JSON (`.json`)**, **Clipboard**, or **Print / PDF**.
7. **Prioritised Client Questions & Follow-Up Composer:** Select, edit, or add questions and switch instantly between **Professional Email**, **Friendly Chat / WhatsApp**, and **Bullet List** formats.
8. **Client-Reply Diff & Re-Review:** Paste the client's reply to your questions to see a **Before vs. After** readiness jump, newly resolved gaps, and newly confirmed citations — then apply directly to the workspace.
9. **Privacy-First Local Draft Vault:** Zero server-side storage. Save drafts locally in browser `localStorage` with one-click **Wipe All Local Data**, plus automated **PII detection** for emails, phone numbers, URLs, and long numeric identifiers.

---

## Deploying Online (Render / Railway / Docker)

- **Render:** Push this repo to GitHub and click *New Blueprint* — `render.yaml` is preconfigured.
- **Docker:**
  ```bash
  docker build -t briefready .
  docker run -p 8000:8000 briefready
  ```
- **Gunicorn (Linux):**
  ```bash
  pip install -r requirements.txt
  gunicorn -w 2 -b 0.0.0.0:8000 backend.wsgi:application
  ```

---

## Team Contributions (Team Cithes)

- **Cithes R:** Product architecture, grounded extraction engine, strict verbatim verifier, WSGI backend API, and deployment packaging.
- **Yukesh Hari S:** Responsive split-screen frontend workbench, live inline highlighting, editable brief/checklist state, client message composer, and local draft vault.
- **Jeya Harini S:** Vague-term taxonomy, 9-dimension brief rubric, PII/security hardening, automated test suite, and documentation.
