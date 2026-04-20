# 🔍 Missing Person AI — Setup & Run Guide

## Prerequisites
- Python **3.10 or 3.11** (MediaPipe has issues with 3.14 — use pyenv or conda)
- Git (optional)

---

## Step 1 — Clone / Extract the project
```bash
# If you downloaded the zip, extract it first, then open a terminal inside the folder
cd Finding-missing-person-using-AI-master
```

---

## Step 2 — Create a virtual environment
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

---

## Step 3 — Install dependencies
```bash
pip install -r requirements.txt
```

> **Optional upgrade — better face recognition:**
> Uncomment the `deepface` lines in `requirements.txt`, then:
> ```bash
> pip install deepface tf-keras
> ```
> DeepFace uses VGG-Face embeddings (much more accurate than KNN mesh).
> First run will auto-download the VGG-Face model (~580 MB).

---

## Step 4 — Configure credentials
Edit `login_config.yml`:
- Change `admin` / `officer1` usernames and emails
- **Generate a new password hash** (don't use the default `abc`):
  ```python
  import bcrypt
  print(bcrypt.hashpw(b"MyNewPassword123", bcrypt.gensalt()).decode())
  ```
- Paste the output hash into the `password:` field

---

## Step 5 — Configure email (optional)
```bash
cp .env.example .env
# Edit .env with your SMTP details
```
For Gmail: create an **App Password** at myaccount.google.com → Security → App passwords.

---

## Step 6 — Create required folders
```bash
mkdir -p resources scripts/bulk_data/publicly_seen scripts/bulk_data/reported
```

---

## Step 7 — Run the app
```bash
streamlit run Home.py
```
Open your browser at: **http://localhost:8501**

Default login:
- Username: `admin`
- Password: `abc`  ← **change this immediately**

---

## How it works

| Role | Can do |
|---|---|
| **Officer** | Register cases, view cases |
| **Admin** | Everything + trigger matching + delete/edit + resend emails |

### Workflow
1. **Officer** registers a missing person → uploads photo → face mesh extracted by MediaPipe
2. **Public** submits a sighting via mobile app (`streamlit run mobile_app.py --server.port 8502`)
3. **Admin** clicks "Run Matching" → system compares faces → matches displayed with confidence %
4. On match → status updated to "Found" → email sent to complainant

---

## Matching Engines

| Engine | Accuracy | Requirement |
|---|---|---|
| KNN Face-Mesh (default) | Medium | No extra install |
| DeepFace VGG-Face | High ✅ | `pip install deepface tf-keras` |

The app **auto-detects** which engine to use — if DeepFace is installed, it uses that.

---

## Common Issues

| Problem | Fix |
|---|---|
| `mediapipe` install fails | Use Python 3.10 or 3.11 (`pyenv install 3.11`) |
| Face not detected | Use well-lit, front-facing photo |
| Email not sending | Check `.env` SMTP values; use App Password for Gmail |
| `streamlit_authenticator` error | Pin: `pip install streamlit-authenticator==0.4.2` |
| Map not showing | `pip install folium streamlit-folium` |
