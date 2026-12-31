"""
The NFL touchdown bot. Settings are loaded from config/.env before any module reads them.
"""

from os.path import abspath, dirname, join

from dotenv import load_dotenv

load_dotenv(join(dirname(dirname(abspath(__file__))), "config", ".env"))
