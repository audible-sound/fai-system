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

## Models

The models are trained in [fai-models](https://github.com/audible-sound/fai-models). Git ignores the model files in both repos, so copy these four into `models/` before starting the API:

| File in `fai-models`                           | Name in `models/`          | Used for                       |
| ---------------------------------------------- | -------------------------- | ------------------------------ |
| `yolo26n.pt`                                   | `yolo26n.pt`               | Finding and tracking vehicles  |
| `runs/crash_tune_1/weights/best.pt`            | `crash_detector.pt`        | Crash detector                 |
| `runs/accident_tuned/accident_classifier.json` | `accident_classifier.json` | Accident classifier            |
| `runs/accident_tuned/alert_rules.json`         | `alert_rules.json`         | Score limits for the alerts    |

After retraining, copy the new files over the old ones. If the features or settings changed, update the code in `apps/api/app/modules/` too.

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

Open http://localhost:8000/docs to upload an `.mp4` with `POST /videos`, then see the results with `GET /incidents`. All frames of a video stay in memory, so keep uploads short (about 1 GB for 90 seconds).

To use another database, set `DATABASE_URL` before starting the API. The default is `postgresql://fai:fai@localhost:5432/fai`.

Web (`apps/web`):

```bash
npm run dev
```
