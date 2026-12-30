# FAI System

# Layout

```
apps/web/           Next.js app
apps/api/           FastAPI backend
models/             local model files, not in Git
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

Web (`apps/web`):

```bash
npm run dev
```
