# Ship checklist — DocPulse

Use this when publishing or refreshing the public demo.

## Local

```bash
cd Project2
python3 -m venv .venv
make install
make demo
make ui          # http://localhost:8503
make test && make lint
```

## GitHub

```bash
git status
git push origin main
```

Repo: https://github.com/stephencox1026/docpulse

## Streamlit Cloud

1. Open [share.streamlit.io](https://share.streamlit.io) → **New app**
2. Repository: `stephencox1026/docpulse`
3. Branch: `main`
4. Main file path: `ui/cloud_app.py`
5. Python version: 3.11+ (default is fine)
6. Advanced → confirm `requirements.txt` and `packages.txt` are detected
7. Deploy — first boot runs `make demo` equivalent (1–3 minutes)
8. Live URL (current): https://stephencox1026-docpulse-uicloud-app-gq8dha.streamlit.app/

No secrets required for the offline demo.

## Screenshots + Loom

1. Capture stills into `docs/screenshots/` (Overview, Revenue Alerts, Action Plan, System Health)
2. Record ~3 min walkthrough with [docs/DEMO.md](DEMO.md)
3. Paste the Loom URL into README under **Demo video**

## Done when

- [ ] Public repo loads
- [ ] Live Cloud URL opens the briefing UI
- [ ] README has live link + screenshots + Loom link
- [ ] `make demo && make ui` still works offline
