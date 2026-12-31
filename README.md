# FAI System

# Layout

```
apps/web/           Next.js app
apps/api/           FastAPI backend
models/             trained model files
storage/uploads/    uploaded .mp4 files
storage/clips/      10-second incident clips
docker-compose.yml  PostgreSQL only
```

## Modules

| Modules                                    | File                                                       |
| ------------------------------------------ | ---------------------------------------------------------- |
| Preprocess                                 | `apps/api/app/modules/preprocess.py`                       |
| Detection and tracking                     | `apps/api/app/modules/detect_track.py` + `crash_detect.py` |
| Accident classifier and incident reasoning | `apps/api/app/modules/accident.py`                         |
| Severity                                   | `apps/api/app/modules/severity.py`                         |
| Obstruction                                | `apps/api/app/modules/obstruction.py`                      |
| Fire and smoke                             | `apps/api/app/modules/fire_smoke.py`                       |
| Agency rules / report                      | `apps/api/app/modules/decision.py`                         |
| Dashboard                                  | `apps/web`                                                 |

## Run

You need Docker Desktop, Python 3.12 and Node.js 22. Start the three parts in this order, with the API and the web app in separate terminals.

PostgreSQL (database `fai`, user `fai`, password `fai`, port `5432`):

```bash
docker compose up -d
```

API (`apps/api`):

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

For an NVIDIA GPU, install PyTorch with this command before `requirements.txt`. Without a GPU the models still run, but slower.

```bash
pip install torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu128
```

The API runs on http://localhost:8000, and http://localhost:8000/docs lists all its endpoints. After pulling new code, run the `pip install` command again and restart the API, which also updates the database.

Web (`apps/web`):

```bash
npm install
npm run dev
```

Open http://localhost:3000. If the API runs on another address, set `NEXT_PUBLIC_API_URL` before `npm run dev`.

## Use the dashboard

1. Click **Upload video**, choose a camera and an `.mp4` file, then click **Upload**.
2. The video page shows each step while the video is processed. The report appears when all steps are finished.
3. Watch the clip and check what the AI found. If the video has several incidents, each one has its own tab.
4. Decide. The note is optional:
   - **Confirm accident**: the priority and agencies are right. If the AI shows "Needs review", choose a priority first.
   - **Confirm with changes**: you changed the AI's priority or agencies. It is saved as Modified.
   - **Reject as false alarm**: there was no accident. The AI's priority and agencies are put back.
5. To correct a decision later, open the incident and click **Change decision**.

Good to know:

- Keep videos short. All frames stay in memory, about 1 GB for 90 seconds.
- Use videos from a fixed camera. If the camera moves, the page warns that the results may be wrong.
- Severity and overturned are placeholder values until that module is added, so the priority and agencies may be wrong. Then remove the note in `apps/web/app/Report.tsx`.
- Alerts less than 5 seconds apart count as one incident. A second crash that starts while the first one still raises alerts is not shown separately.
- The cameras are demo cameras. To change them, edit `CAMERAS` in `apps/api/app/db/schema.py` and restart the API.
