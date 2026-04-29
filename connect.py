import psycopg2
from config import db_config

conn = psycopg2.connect(**db_config)
cur = conn.cursor()