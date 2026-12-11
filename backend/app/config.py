import os


def _db_url() -> str:
    url = (
        os.getenv("DATABASE_URL")
        or os.getenv("POSTGRES_URL")
        or "postgresql+psycopg://postgres:postgres@localhost:5432/wallet_sim"
    )
    # Normalise URLs from hosting providers (Neon, Vercel Postgres, Render, Railway)
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


DATABASE_URL = _db_url()
JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-change-me-please-32-bytes-min!!")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
SERVERLESS = bool(os.getenv("VERCEL"))
AUTO_SEED = os.getenv("AUTO_SEED", "true").lower() in ("1", "true", "yes")
CURRENCY = "LRD"
