import json
from mysql.connector import pooling, Error
from contextlib import contextmanager
from flask import g
import logging

logger = logging.getLogger("app_log")

# Global dict of pools
cnxpool_map = {}
db_config_map = {}  # store all configs in memory

def init_db_pool(db_key, config=None, config_file="config.json", force=False):
    """
    Initialize or reinitialize DB connection pool for a specific key.
    """
    global cnxpool_map, db_config_map

    # Load configs from file if not already loaded
    if not db_config_map and config_file:
        try:
            with open(config_file, "r") as f:
                db_config_map = json.load(f).get("db", {})
        except Exception as e:
            logger.error(f"[DB:{db_key}] Failed to load config file: {str(e)}")
            db_config_map = {}

    # Update/override config in memory if provided
    if config:
        db_config_map[db_key] = config

    # If pool already exists and not forcing reload → skip
    if db_key in cnxpool_map and not force:
        return

    # Reset pool if forcing reload
    cnxpool_map.pop(db_key, None)

    # Validate db_key
    if db_key not in db_config_map:
        raise RuntimeError(f"No DB config found for key '{db_key}'")

    # Read pool size from config.json or default to 10
    pool_size = db_config_map[db_key].get("pool_size", 10)

    # Try creating new pool
    try:
        cnxpool_map[db_key] = pooling.MySQLConnectionPool(
            pool_name=f"mypool_{db_key}",
            pool_size=pool_size,
            **{k: v for k, v in db_config_map[db_key].items() if k != "pool_size"}
        )
        logger.info(f"[DB:{db_key}] Connection pool created successfully")
    except Error as e:
        cnxpool_map.pop(db_key, None)
        logger.error(f"[DB:{db_key}] Failed to create connection pool: {str(e)}")
        raise e

@contextmanager
def get_db_connection(db_key):
    """
    Context manager to borrow a connection from the pool and return it automatically.
    """
    if db_key not in cnxpool_map:
        msg = f"DB pool for '{db_key}' is not initialized. Please set DB credentials first."
        logger.error(f"[DB:{db_key}] {msg}")
        raise RuntimeError(msg)

    conn = None
    try:
        conn = cnxpool_map[db_key].get_connection()
        yield conn
    except Error as e:
        logger.error(f"[DB:{db_key}] DB operation error: {str(e)}")
        raise e
    finally:
        if conn:
            conn.close()  # returns connection to pool
