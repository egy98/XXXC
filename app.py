import os
import sys
import subprocess
import time

# --- 1. تثبيت المكتبات تلقائياً عند التشغيل ---
print("🚀 Starting pip install... Please wait!")
try:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
    print("✅ Dependencies installed successfully!")
except Exception as e:
    print(f"❌ Error installing dependencies: {e}")

# --- 2. استدعاء المكتبات بعد التثبيت ---
import shutil
import psutil
import signal
from flask import Flask, request, jsonify, render_template_string
import zipfile

app = Flask(__name__)

# --- 3. الإعدادات (متطابقة 100% مع لوحتك الأساسية) ---
API_SECRET_KEY = os.environ.get("API_KEY", "XC3_SUPER_SECRET_KEY_2026")
WORKERS_DIR = os.path.join(os.getcwd(), "workers")
running_jobs = {}

def check_auth():
    """التحقق من أن الطلب قادم من اللوحة الأم الخاصة بك فقط"""
    return request.headers.get("X-API-KEY") == API_SECRET_KEY

# --- 4. واجهة الفحص السريعة ---
@app.route('/', methods=['GET'])
def index():
    html = """
    <html>
    <head><title>XC3 Node Worker</title></head>
    <body style="font-family: Arial; padding: 50px; text-align: center; color: #333; background-color: #f4f4f9;">
        <h2 style="color: #28a745;">🟢 XC3 Worker Node is Active</h2>
        <p>This node is fully compatible with XC3 Master Panel and ready to execute tasks.</p>
    </body>
    </html>
    """
    return render_template_string(html)

# --- 5. استقبال ملفات البوت (الـ ZIP) وفك ضغطها ---
@app.route('/deploy', methods=['POST'])
def deploy_bot():
    if not check_auth(): return jsonify({"error": "Unauthorized"}), 401
    
    bot_id = request.form.get("bot_id")
    if not bot_id or 'file' not in request.files:
        return jsonify({"error": "Missing ID or payload"}), 400

    file = request.files['file']
    job_path = os.path.join(WORKERS_DIR, str(bot_id))

    # حماية البيانات: حفظ الملفات المهمة قبل التحديث لتجنب فقدانها
    saved_data = {}
    files_to_save = ['users.json', 'accs.txt']
    
    if os.path.exists(job_path):
        for f in files_to_save:
            f_path = os.path.join(job_path, f)
            if os.path.exists(f_path):
                with open(f_path, 'r', encoding='utf-8') as data_file:
                    saved_data[f] = data_file.read()
        shutil.rmtree(job_path)
        
    os.makedirs(job_path, exist_ok=True)
    zip_path = os.path.join(WORKERS_DIR, f"{bot_id}.zip")
    file.save(zip_path)
    
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(job_path)
        os.remove(zip_path)
        
        # استرجاع الملفات المهمة بعد فك الضغط
        for f, data in saved_data.items():
            with open(os.path.join(job_path, f), 'w', encoding='utf-8') as data_file:
                data_file.write(data)
                
        return jsonify({"success": True, "message": "Deployed successfully"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- 6. تشغيل البوت ---
@app.route('/start', methods=['POST'])
def start_bot():
    if not check_auth(): return jsonify({"error": "Unauthorized"}), 401
    
    bot_id = request.json.get("bot_id")
    job_path = os.path.join(WORKERS_DIR, str(bot_id))
    
    script_to_run = "GO.py" if os.path.exists(os.path.join(job_path, "GO.py")) else "main.py"
    if not os.path.exists(os.path.join(job_path, script_to_run)):
        return jsonify({"error": "Executable not found"}), 404

    if bot_id in running_jobs:
        stop_bot_process(bot_id)

    try:
        # تشغيل البوت في الخلفية باستخدام مسار بايثون الصحيح للسيرفر
        process = subprocess.Popen(
            [sys.executable, script_to_run],
            cwd=job_path,
            stdout=subprocess.DEVNULL, 
            stderr=subprocess.DEVNULL,
            preexec_fn=os.setsid 
        )
        running_jobs[bot_id] = process.pid
        return jsonify({"success": True, "message": "Started"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- 7. إيقاف البوت ---
@app.route('/stop', methods=['POST'])
def stop_bot():
    if not check_auth(): return jsonify({"error": "Unauthorized"}), 401
    bot_id = request.json.get("bot_id")
    if stop_bot_process(bot_id):
        return jsonify({"success": True, "message": "Stopped"})
    return jsonify({"error": "Not running"}), 400

def stop_bot_process(bot_id):
    if bot_id in running_jobs:
        pid = running_jobs[bot_id]
        try:
            os.killpg(os.getpgid(pid), signal.SIGKILL)
        except Exception: pass 
        del running_jobs[bot_id]
        return True
    return False

# --- 8. فحص حالة البوتات (Watchdog Ping) ---
@app.route('/status', methods=['GET'])
def check_status():
    if not check_auth(): return jsonify({"error": "Unauthorized"}), 401
    active_bots = []
    for bot_id, pid in list(running_jobs.items()):
        if psutil.pid_exists(pid):
            active_bots.append(bot_id)
        else:
            del running_jobs[bot_id]
    return jsonify({"active_bots_count": len(active_bots), "active_bots": active_bots})

# --- 9. تحديث الملفات الفردية (خاص بمزامنة users.json) ---
@app.route('/update_file', methods=['POST'])
def update_file():
    if not check_auth(): return jsonify({"error": "Unauthorized"}), 401
    
    bot_id = request.form.get("bot_id")
    file_name = request.form.get("file_name")
    
    if not bot_id or not file_name or 'file' not in request.files:
        return jsonify({"error": "Missing params"}), 400
    
    job_path = os.path.join(WORKERS_DIR, str(bot_id))
    if os.path.exists(job_path):
        file = request.files['file']
        file.save(os.path.join(job_path, file_name))
        return jsonify({"success": True})
        
    return jsonify({"error": "Not found"}), 404

# --- 10. تشغيل السيرفر ---
if __name__ == '__main__':
    os.makedirs(WORKERS_DIR, exist_ok=True)
    # سحب البورت المخصص من لوحة Pterodactyl/Wispbyte تلقائياً
    port = int(os.environ.get("SERVER_PORT", os.environ.get("PORT", 8080)))
    print(f"🚀 Node starting on port {port}...")
    app.run(host='0.0.0.0', port=port)
