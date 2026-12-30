# Delivery Assistant UI (React)

Staging workspace served by FastAPI at `/` (built into `app/static/spa` via Docker).

## Local development

```bash
cd web
npm install
npm run dev
```

Proxy API in another terminal:

```bash
DELIVERY_MODE=staging uvicorn app.main:app --env-file .env --port 8000
```

Use Vite dev server; set `server.proxy` to `http://127.0.0.1:8000` in `vite.config.ts` if needed, or build and copy `dist` to `app/static/spa` for same-origin tests.

## Production build

```bash
npm run build
```

Docker image build runs this automatically.