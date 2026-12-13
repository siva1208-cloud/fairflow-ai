# FairFlow AI

A free pricing and sustainability advisor for independent yoga and Pilates teachers. Upload your expenses, classes,
registrations and profile, and FairFlow AI shows:

- what you really earn per hour;
- how sliding-scale, sponsored, pay-what-you-can and intro pricing would change your earnings;
- how affordable your classes are in your ZIP code;
- how many seats you can subsidize while still reaching your own income floor.

Every number is tagged **Observed** (read from your files), **Derived** (calculated from them) or **Assumed**
(a default, a survey estimate or something you typed in).

Built by Sivagami Lakshmanan as a Chicago Education Advocacy Cooperative (ChiEAC) Fellow. FairFlow AI is a ChiEAC
program asset. It provides planning estimates and is not financial, tax, or legal advice.

---

## Put it online (no coding needed, about 20 minutes)

You need two free accounts: **GitHub** (stores the files) and **Streamlit Community Cloud** (runs the website).

1. **Create a GitHub account** at github.com, if you do not have one.
2. **Create the repository.** Click **+** (top right) > **New repository**. Name it `fairflow-ai`, choose **Public**,
   and click **Create repository**.
3. **Upload the files.** On the new repository page, click **uploading an existing file**.
   - Unzip `fairflow-ai.zip` on your computer.
   - Open the `fairflow-ai` folder and drag *everything inside it* into the browser window.
   - Make sure you drag the folders too: `fairflow`, `app_pages`, `templates`, `data`, `tests`, `scripts`.
   - Click **Commit changes**.
   - **Hidden folder:** `.streamlit` holds the color theme, and your computer may hide it. If it does not upload,
     the app still works, just in default colors.
4. **Connect Streamlit.** Go to share.streamlit.io and click **Continue with GitHub**. Allow access when asked.
5. **Deploy.** Click **Create app**, then **Deploy a public app from GitHub**, and fill in:
   - Repository: `your-github-name/fairflow-ai`
   - Branch: `main`
   - Main file path: `streamlit_app.py`
   - App URL: pick something short, such as `fairflow-ai`
   - Advanced settings > Python version: **3.12**
6. **Click Deploy.** The first build takes 2 to 5 minutes. When it finishes, your public link looks like
   `https://fairflow-ai.streamlit.app`.
7. **Test it:**
   - Open the link in a private browser window.
   - Click **Load demo instructor (Maya)**.
   - Open each of the five pages from the left menu.

If the build fails, click **Manage app** (bottom right) to see the log. Copy the last 20 lines into a message
to whoever is helping you.

**Hand-off to ChiEAC:** in the repository, go to **Settings** > **Collaborators** and add ChiEAC's GitHub account.
To transfer the repository instead, use **Settings** > **Transfer**. Both are covered in the brief's Section 11.

## Run it on your own computer (optional)

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```

To run the checks: `pytest`

## What's inside

| Path | What it is |
|---|---|
| `streamlit_app.py` | Entry point and navigation |
| `app_pages/` | The five pages: Upload & Baseline, Strategies, Simulator, Recommendations, Client Page & Plan |
| `fairflow/model.py` | Data contract, validation in plain English, baseline metrics (brief 9.1) and source tags (9.4) |
| `fairflow/affordability.py` | Class Affordability Index (9.2) |
| `fairflow/strategies.py` | The four strategies (9.3) |
| `fairflow/simulator.py` | Monte Carlo bands (9.6) and both optimizers (9.5) |
| `fairflow/recommend.py` | Rules-based recommendations, each citing its numbers |
| `fairflow/report.py` | Client page (Markdown and PDF) and Pricing Plan PDF |
| `templates/` | The six input templates (header plus three example rows) |
| `data/demo/` | Maya, the synthetic demo instructor (6 months) |
| `tests/` | Automated checks |

## Data contract

The six files and their column names are in the brief's Appendix A, and the files in `templates/` follow it exactly.

- **Required:** `expenses`, `classes`, `registrations`, `instructor_profile`.
- **Optional:** `prices` and `client_survey`. When a client survey is present, the tier mix is estimated from it
  and tagged *Assumed (survey)*.

## Methodology notes: changes from the brief's specification

1. **Triangular attendance (9.6).**
   - A triangular distribution is defined by its minimum, *mode* and maximum. It does not take a mean.
   - Putting the observed mean in the mode slot would shift the simulated mean.
   - So the mode is backed out as `3 x mean - min - max`, then clipped into the range.
   - A test checks that the simulated mean equals the observed mean.
2. **Intro package (9.3).**
   - The brief defines a 90-day value per new client.
   - Every other result is monthly, so the app converts it to a steady-state monthly figure:
     new clients per month x 90-day value.
3. **Sponsor fee (9.3).**
   - The brief's formula, `(F/n + v) +` the contribution the class would have earned, charges the sponsor for room
     and fixed costs twice. Those costs are already counted in the contribution comparison.
   - The fee that leaves earnings unchanged is the revenue the class would have earned: `attendance x average price`.
     The app reports that figure.
4. **Maximum subsidized seats (9.5).**
   - Sponsored classes and pay-what-you-can sessions are whole numbers, so the app tries every allowed combination.
   - For each combination it solves a linear program for the tier seats.
   - This replaces the brief's "relax integrality, then round down" approach.
   - The capacity constraint is `tier seats + capacity x (sponsored + PWYC classes) <= classes x capacity`, so seats
     are never double-counted.

## Known limitations

- **Reference values are placeholders until you replace them.** The living wage ($25.00), the ZIP median income
  ($60,000) and the poverty guideline ($26,650, the 2025 figure for a household of three) live in the sidebar.
  Replace them with figures from livingwage.mit.edu, data.census.gov (table B19013) and aspe.hhs.gov.
- **The Excel oracle workbook is not included yet.** The tests currently check internal consistency instead, for
  example that net earnings equal revenue minus every cost to the dollar.
- **No LLM narrative and no Spanish client page.** Both are stretch features in the brief.
- **Data privacy.** Uploaded files stay in the browser session and are never stored. Do not commit real pilot data
  to this repository.
