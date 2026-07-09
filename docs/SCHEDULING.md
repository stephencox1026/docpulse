# Scheduling DocPulse daily ops

`make daily-ops` is a normal offline job: rescore from warehouse → run four agents in parallel → write `data/digests/YYYY-MM-DD.html` → optionally SMTP.

Nothing runs by itself unless you schedule it.

## Option A — cron (recommended for a real daily run)

```cron
0 8 * * * cd "/Users/stephencox/Desktop/Cursor Projects/Resume Booster/Project2" && /usr/bin/make daily-ops >> data/daily_ops.log 2>&1
```

Use the absolute path to `make` / `.venv/bin/python` if cron’s PATH is minimal.

## Option B — API process scheduler

In `.env`:

```
DOCPULSE_ENABLE_SCHEDULER=true
DOCPULSE_SCHEDULER_HOUR=8
DOCPULSE_SCHEDULER_MINUTE=0
```

Then keep `make api` running. A background thread fires `daily_ops` once per local day at that time.

**Caveat:** if the laptop sleeps or the API process stops, the job does not run. Same honesty as any local scheduler.

## Option C — manual / demo

```bash
make agents-run    # agents only
make daily-ops     # full pipeline + digest
```

Open the HTML file under `data/digests/`. Email only sends when `DOCPULSE_SMTP_HOST` and `DOCPULSE_DIGEST_TO` are set.

## Production note (interview line)

> Locally we schedule with cron or the API process. In production this would be Airflow/Celery plus a real ESP. The important part is the same pipeline: independent agents, structured flags/insights/next steps, and a durable digest artifact.
