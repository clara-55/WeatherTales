import os

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "weathertales")

JWT_SECRET = os.environ["JWT_SECRET"]
ACCESS_MINUTES = 15
REFRESH_DAYS = 7 
TMDB_TOKEN = os.getenv("TMDB_TOKEN", "")

CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")
    if o.strip()
]