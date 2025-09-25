from flask import Flask, request, jsonify, g, has_request_context
import json
import os
import uuid
from database.db import init_db_pool, get_db_connection
import logging
from logging.handlers import TimedRotatingFileHandler

app = Flask(__name__)
CONFIG_FILE = "config.json"

# ----------------- Logs folder setup ----------------- #
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)
log_file = os.path.join(LOG_DIR, "app.log")

# ----------------- Logger setup ----------------- #
logger = logging.getLogger("app_log")
logger.setLevel(logging.INFO)

handler = TimedRotatingFileHandler(log_file, when="midnight", backupCount=7)
formatter = logging.Formatter(
    '%(asctime)s | %(levelname)s | %(name)s | [request_id=%(request_id)s | mobile=%(mobile)s] | %(message)s'
)
handler.setFormatter(formatter)
logger.addHandler(handler)

# ----------------- Request ID & Mobile Number ----------------- #
@app.before_request
def start_request():
    g.request_id = str(uuid.uuid4())
    g.mobile_number = (request.get_json(silent=True) or {}).get("mobileNumber", "-")

class RequestIdFilter(logging.Filter):
    def filter(self, record):
        if has_request_context():
            record.request_id = getattr(g, "request_id", "-")
            record.mobile = getattr(g, "mobile_number", "-")
        else:
            record.request_id = "-"
            record.mobile = "-"
        return True

logger.addFilter(RequestIdFilter())

logger.info("Logger initialized successfully")  # test log at startup

# ----------------- GET CHATBOT CONTENT ----------------- #
@app.route("/chatbot/getContent", methods=["POST"])
def get_content():
    response = {"errorCode": 0, "message": "", "data": {}}
    try:
        data = request.get_json()
        logger.info(f"Incoming request data: {data}")

        if not data:
            logger.warning("Invalid JSON body")
            response.update({"errorCode": 400, "message": "Invalid JSON body"})
            return jsonify(response), 400

        mobileNumber = data.get("mobileNumber")
        flag = data.get("flag")
        lang = data.get("lang", "EN")
        db_key = data.get("dbKey")

        if not db_key:
            logger.warning("Missing dbKey")
            response.update({"errorCode": 400, "message": "dbKey is required"})
            return jsonify(response), 400

        query = """
            SELECT variable_name, content
            FROM chatbot_content
            WHERE flag = %s AND language = %s AND is_active = 1
        """

        with get_db_connection(db_key) as conn:
            with conn.cursor(dictionary=True) as cursor:
                cursor.execute(query, (flag, lang))
                rows = cursor.fetchall()

        if not rows:
            logger.info(f"No data found for flag={flag}, lang={lang}")
            response.update({"errorCode": 404, "message": "No data found"})
            return jsonify(response), 404

        response.update({
            "errorCode": 1,
            "message": "Success",
            "data": {flag: {row["variable_name"]: row["content"] for row in rows}}
        })

        logger.info("Data fetched successfully")
        return jsonify(response), 200

    except Exception as e:
        logger.exception("Error in get_content")
        response.update({"errorCode": 500, "message": "Internal Server Error"})
        return jsonify(response), 500

# ----------------- UPDATE DB CONFIG ----------------- #
@app.route("/chatbot/getContent", methods=["PUT"])
def update_db_config():
    try:
        data = request.get_json()
        logger.info(f"Updating DB config: {data}")

        if not data:
            return jsonify({"message": "Invalid JSON body"}), 400

        db_key = data.get("dbKey")
        config = data.get("config")

        if not db_key or not config:
            return jsonify({"message": "dbKey and config are required"}), 400

        if "database" not in config:
            return jsonify({"message": "Missing required field: database"}), 400

        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    config_json = json.load(f)
            except json.JSONDecodeError:
                config_json = {}
        else:
            config_json = {}

        config_json.setdefault("db", {})
        config_json["db"][db_key] = config

        with open(CONFIG_FILE, "w") as f:
            json.dump(config_json, f, indent=2)

        init_db_pool(db_key, config)
        logger.info(f"Config for {db_key} updated successfully")
        return jsonify({"message": f"Config for {db_key} updated successfully"}), 200

    except Exception as e:
        logger.exception("Error in update_db_config")
        return jsonify({"message": "Internal Server Error"}), 500

# ----------------- GET DB CONFIG ----------------- #
@app.route("/chatbot/db-config", methods=["GET"])
def get_db_config():
    try:
        db_key = request.args.get("dbKey")
        logger.info(f"Fetching DB config for: {db_key}")

        if not os.path.exists(CONFIG_FILE):
            logger.warning("Config file not found")
            return jsonify({"message": "Config file not found"}), 404

        with open(CONFIG_FILE, "r") as f:
            try:
                config_json = json.load(f)
            except json.JSONDecodeError:
                logger.error("Config file is corrupted")
                return jsonify({"message": "Config file is corrupted"}), 500

        config_json.setdefault("db", {})

        if db_key:
            config = config_json["db"].get(db_key)
            if not config:
                logger.warning(f"No config found for {db_key}")
                return jsonify({"message": f"No config found for {db_key}"}), 404
            return jsonify({db_key: config}), 200
        else:
            return jsonify(config_json["db"]), 200

    except Exception as e:
        logger.exception("Error in get_db_config")
        return jsonify({"message": "Internal Server Error"}), 500

# ----------------- Run App ----------------- #
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5006, debug=True, threaded=True)
