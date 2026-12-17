# ConflictRadar dashboard

The dashboard uses the local Express API. Copy `.env.example` to `.env.local` to override the backend URL (default `http://127.0.0.1:8000`).

From this directory:

```powershell
npm ci
npm test
npm run build
npm run dev
```

The Vite development server proxies `/api` requests to `VITE_API_BASE_URL`, avoiding a backend CORS change. Start PostgreSQL and the backend first. The dashboard reads repositories, branches, and analyses from the existing API; it does not contain sample prediction data.
