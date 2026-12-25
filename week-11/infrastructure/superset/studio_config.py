"""Local Superset metadata uses an independent, non-superuser account."""

import os

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
SQLALCHEMY_DATABASE_URI = (
    f"postgresql+psycopg2://ssmeta:{os.environ['STUDIO_META']}@warehouse:5432/ssmeta"
)
WTF_CSRF_ENABLED = True
SESSION_COOKIE_SECURE = False
SESSION_COOKIE_SAMESITE = "Lax"
