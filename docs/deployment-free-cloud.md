# Free cloud development deployment

This setup deploys the React frontend to Vercel, the FastAPI API to Render, and uses
Supabase for PostgreSQL and private S3-compatible object storage. It is intended for
development with dummy data only. Do not upload real patient data or secrets to the repo.

## 1. Supabase

1. Create a free Supabase project in a nearby region.
2. In **Connect**, copy the shared pooler **session mode** connection string (port 5432).
   Render may require the IPv4-compatible pooler. Change its scheme to
   `postgresql+asyncpg://` before assigning it to `DATABASE_URL`.
3. Create a private Storage bucket named `medvault-development`.
4. In Storage S3 settings, generate server-side S3 access keys. These credentials bypass
   Storage RLS and must exist only in Render environment variables.
5. Copy the S3 endpoint and region shown by Supabase.

Use a dedicated development project and dummy records. Render's free service tier does not
support pre-deploy commands, so the startup script runs `alembic upgrade head` before
starting Uvicorn. A failed migration prevents the API from starting.

## 2. Render backend

1. In Render, create a **Blueprint** from this GitHub repository. Render detects
   `render.yaml` and creates the `medvault-api-dev` free web service.
2. Supply the environment variables marked `sync: false`:

   - `DATABASE_URL`
   - `CORS_ORIGINS` (the exact Vercel URL, such as `https://medvault-dev.vercel.app`)
   - `S3_ENDPOINT_URL`
   - `S3_REGION`
   - `S3_BUCKET`
   - `S3_ACCESS_KEY_ID`
   - `S3_SECRET_ACCESS_KEY`

3. Deploy and verify `https://<service>.onrender.com/api/v1/health`.

Render generates `JWT_SECRET_KEY`. Never reuse the development key in production. Free
services can sleep when idle, so the first request may be slow.

## 3. Vercel frontend

1. Import the same GitHub repository into Vercel.
2. Set **Root Directory** to `frontend` and keep Vite framework detection enabled.
3. Add `VITE_API_BASE_URL=https://<service>.onrender.com` for Preview and Production.
4. Deploy. `frontend/vercel.json` provides the SPA fallback needed for client routes.
5. If the final Vercel hostname differs from `CORS_ORIGINS`, update that Render variable
   and redeploy the API.

## Local development

Local storage remains the default. Copy the example files and use the existing commands:

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
cd backend && pip install -e ".[dev]" && alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

In another terminal:

```bash
cd frontend && npm install && npm run dev
```

Leave `STORAGE_BACKEND=local` locally unless deliberately testing an isolated object-store
bucket. Never place Supabase credentials in a committed `.env` file.

## Validation and troubleshooting

- API health: `GET /api/v1/health`
- API docs: `/docs`
- Frontend API URL must omit a trailing slash and `/api/v1` suffix.
- Use the Supabase session pooler on IPv4-only hosts.
- Confirm the bucket exists before testing uploads; the application does not create it.
- The S3 access keys are backend-only and must never use the `VITE_` prefix.
