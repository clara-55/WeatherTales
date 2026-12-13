import os

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "weathertales")

JWT_SECRET = os.environ["JWT_SECRET"]
ACCESS_MINUTES = 15
REFRESH_DAYS = 7 
TMDB_TOKEN = os.getenv("TMDB_TOKEN", "")