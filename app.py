from flask import Flask, request, jsonify, render_template
import yt_dlp
import os
import json
from datetime import datetime

app = Flask(__name__, template_folder="templates")

DOWNLOAD_FOLDER = "downloads"
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

KEYS_FILE = "keys.json"


# -----------------------------
# Load Keys
# -----------------------------
def load_keys():
    if os.path.exists(KEYS_FILE):
        with open(KEYS_FILE, "r") as f:
            return json.load(f)
    return {}


# -----------------------------
# Save Keys
# -----------------------------
def save_keys(keys):
    with open(KEYS_FILE, "w") as f:
        json.dump(keys, f, indent=4)


# -----------------------------
# License Check
# -----------------------------
def check_license(key, device_id="unknown"):
    keys = load_keys()

    if key in keys:
        data = keys[key]

        # Expiry check
        if datetime.now().strftime("%Y-%m-%d") > data["expires"]:
            return "EXPIRED"

        # Device binding
        if data["device"] == "":
            data["device"] = device_id
            save_keys(keys)

        elif data["device"] != device_id:
            return "BLOCKED"

        return "PRO"

    return "FREE"


# -----------------------------
# Home
# -----------------------------
@app.route("/")
def home():
    return render_template("index.html")


# -----------------------------
# Download
# -----------------------------
@app.route("/download", methods=["POST"])
def download():
    data = request.json

    url = data.get("url")
    key = data.get("key", "")

    if not url:
        return jsonify({"status": "error", "message": "No URL provided"})

    device_id = request.remote_addr
    user_type = check_license(key, device_id)

    try:
        ydl_opts = {
            'outtmpl': f'{DOWNLOAD_FOLDER}/%(title)s.%(ext)s',
        }

        # Quality control
        if user_type == "FREE":
            ydl_opts['format'] = 'worst'
        elif user_type == "PRO":
            ydl_opts['format'] = 'best'
        else:
            return jsonify({
                "status": "error",
                "message": f"License issue: {user_type}",
                "type": user_type
            })

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)

        return jsonify({
            "status": "success",
            "file": filename,
            "type": user_type
        })

    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e),
            "type": user_type
        })


# -----------------------------
# Check Key
# -----------------------------
@app.route("/check_key", methods=["POST"])
def check_key():
    data = request.json
    key = data.get("key", "")

    device_id = request.remote_addr
    result = check_license(key, device_id)

    return jsonify({
        "type": result,
        "valid": result == "PRO"
    })


# -----------------------------
# Create Key (Admin)
# -----------------------------
@app.route("/create_key", methods=["POST"])
def create_key():
    data = request.json

    new_key = data.get("key")
    expires = data.get("expires", "2099-12-31")

    if not new_key:
        return jsonify({"status": "error", "message": "No key provided"})

    keys = load_keys()

    keys[new_key] = {
        "type": "PRO",
        "expires": expires,
        "device": ""
    }

    save_keys(keys)

    return jsonify({
        "status": "created",
        "key": new_key
    })


# -----------------------------
# Run
# -----------------------------
import os

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)