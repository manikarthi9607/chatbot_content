from flask import Flask, request, jsonify
import json
import os
from database.db import init_db_pool, get_db_connection

app = Flask(__name__)
CONFIG_FILE = "config.json"

# ----------------- GET CHATBOT CONTENT ----------------- #

@app.route("/chatbot/test" , methods=["POST"])
def test_fn():
    response = {"errorCode":0}
    try:
        data = request.get_json()
        if not data:
            response.update({"errorCode":0,"errorMessage":"No data received"})
    
    except Exception:
        return jsonify({"message": "Internal Server Error"}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5006, debug=True, threaded=True)
