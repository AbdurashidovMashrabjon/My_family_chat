# FamilyChat — Complete Setup Guide

Private family messenger with real-time chat, media sharing, push notifications, admin panel, and APK distribution.

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Prerequisites](#2-prerequisites)
3. [Step 1 — Clone & Configure Environment](#3-step-1--clone--configure-environment)
4. [Step 2 — Set Up VPS Server](#4-step-2--set-up-vps-server)
5. [Step 3 — Configure DNS](#5-step-3--configure-dns)
6. [Step 4 — SSL Certificates](#6-step-4--ssl-certificates)
7. [Step 5 — Configure S3 Storage](#7-step-5--configure-s3-storage)
8. [Step 6 — Configure Firebase FCM](#8-step-6--configure-firebase-fcm)
9. [Step 7 — Configure OTP Backend](#9-step-7--configure-otp-backend)
10. [Step 8 — Deploy Backend](#10-step-8--deploy-backend)
11. [Step 9 — Build & Deploy Admin Panel](#11-step-9--build--deploy-admin-panel)
12. [Step 10 — Build & Sign Android APK](#12-step-10--build--sign-android-apk)
13. [Step 11 — Publish APK to Your Website](#13-step-11--publish-apk-to-your-website)
14. [Step 12 — Create Admin Account](#14-step-12--create-admin-account)
15. [Step 13 — First User Onboarding](#15-step-13--first-user-onboarding)
16. [Maintenance & Operations](#16-maintenance--operations)
17. [Troubleshooting](#17-troubleshooting)
18. [Security Checklist](#18-security-checklist)
19. [Project Structure](#19-project-structure)

---

## 1. Architecture Overview

```
Users (Android APK)
      │ HTTPS / WSS
      ▼
  [Nginx]  ← SSL termination, rate limiting
      │
  ┌───┴───────────────────┐
  │  Django + Channels    │  ← REST API + WebSocket
  │  (Daphne ASGI)        │
  └───────────────────────┘
      │               │
  [PostgreSQL]    [Redis]  ← DB / Cache / Channel layer
      
  [Celery Worker]          ← Push notifications, thumbnails
  
  [S3 Storage]             ← Media files (external)
  [Firebase FCM]           ← Push notifications
```

**Services:**
- `api` — Django + Daphne (HTTP + WebSocket on port 8000)
- `worker` — Celery for background tasks
- `postgres` — PostgreSQL 15
- `redis` — Redis 7 (cache + channel layer + broker)
- `nginx` — Reverse proxy + SSL
- `certbot` — Auto SSL renewal

---

## 2. Prerequisites

**On your local machine:**
- Git
- Docker Desktop (for local dev) OR just git push to server
- Flutter SDK 3.10+ (for mobile build)
- Node.js 18+ (for admin panel build)
- Android Studio + Android SDK (for APK build)

**Server:**
- Ubuntu 22.04 VPS (minimum 2GB RAM, 2 vCPU)
- Your 50GB disk is sufficient for backend
- Root or sudo access

**Accounts to create:**
- S3-compatible storage: [Wasabi](https://wasabi.com) (cheapest) or Backblaze B2 or AWS S3
- Firebase project (free tier sufficient)
- (Optional) Twilio for SMS OTP

---

## 3. Step 1 — Clone & Configure Environment

```bash
# On your VPS
git clone https://github.com/yourusername/familychat.git /opt/familychat
cd /opt/familychat

# Copy and edit environment file
cp .env.example .env
nano .env
```

**Fill in ALL values in `.env`:**

```bash
# Generate SECRET_KEY (run this in Python):
python3 -c "import secrets; print(secrets.token_urlsafe(50))"

# Generate strong passwords for Postgres and Redis
# Use: openssl rand -base64 32
```

**Key values to set:**
| Variable | Description |
|---|---|
| `SECRET_KEY` | Random 50-char string |
| `POSTGRES_PASSWORD` | Strong DB password |
| `REDIS_PASSWORD` | Strong Redis password |
| `AWS_ACCESS_KEY_ID` | Your S3 access key |
| `AWS_SECRET_ACCESS_KEY` | Your S3 secret key |
| `AWS_STORAGE_BUCKET_NAME` | Your bucket name |
| `AWS_S3_ENDPOINT_URL` | Wasabi/B2/AWS endpoint |
| `FIREBASE_CREDENTIALS_JSON` | Path to Firebase JSON |
| `ALLOWED_HOSTS` | `api.yourdomain.com` |
| `CORS_ALLOWED_ORIGINS` | `https://admin.yourdomain.com` |

---

## 4. Step 2 — Set Up VPS Server

```bash
# Run as root on fresh Ubuntu 22.04
bash scripts/setup_server.sh

# Re-login after running (for docker group)
exit
ssh user@your-server-ip
```

---

## 5. Step 3 — Configure DNS

In your domain registrar's DNS panel, add these **A records**:

| Subdomain | Points to |
|---|---|
| `yourdomain.com` | Your VPS IP |
| `api.yourdomain.com` | Your VPS IP |
| `admin.yourdomain.com` | Your VPS IP |

Wait 5–30 minutes for DNS propagation before proceeding.

Verify with:
```bash
dig api.yourdomain.com +short
# Should return your VPS IP
```

---

## 6. Step 4 — SSL Certificates

```bash
cd /opt/familychat

# First: start nginx on HTTP only (edit conf temporarily to remove ssl_certificate lines)
# Then run:
bash scripts/setup_ssl.sh yourdomain.com admin@yourdomain.com

# After certs are obtained, the script restarts nginx with HTTPS
```

**Auto-renewal is handled by the `certbot` Docker service** (already in docker-compose.yml).

---

## 7. Step 5 — Configure S3 Storage

### Option A: Wasabi (recommended — cheapest)
1. Go to [wasabi.com](https://wasabi.com) → Create account
2. Create a bucket: `familychat-media` in region `us-east-1`
3. Create access keys in Security → Access Keys
4. Set in `.env`:
   ```
   AWS_S3_ENDPOINT_URL=https://s3.wasabisys.com
   AWS_S3_REGION_NAME=us-east-1
   ```

### Option B: Backblaze B2
1. Create bucket → Enable S3-compatible API
2. Set endpoint: `https://s3.us-west-004.backblazeb2.com` (check your region)

### Option C: AWS S3
1. Create bucket, create IAM user with S3 access
2. Leave `AWS_S3_ENDPOINT_URL` empty (uses default AWS)

### Bucket Policy (important — keep private)
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Deny",
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::familychat-media/*",
    "Condition": {
      "StringNotEquals": {
        "aws:PrincipalArn": "arn:aws:iam::YOUR_ACCOUNT:user/familychat-api"
      }
    }
  }]
}
```

Files are served via **signed URLs** (expire after 1 hour) — this is already implemented.

---

## 8. Step 6 — Configure Firebase FCM

1. Go to [Firebase Console](https://console.firebase.google.com)
2. Create project: "FamilyChat"
3. Add Android app:
   - Package name: `com.yourname.familychat` (must match `mobile/android/app/build.gradle`)
   - Download `google-services.json` → place in `mobile/android/app/`
4. Go to Project Settings → Service Accounts → Generate new private key
5. Download JSON → save as `/opt/familychat/backend/config/firebase-credentials.json`
6. Set in `.env`: `FIREBASE_CREDENTIALS_JSON=/app/config/firebase-credentials.json`

---

## 9. Step 7 — Configure OTP Backend

### MVP Option (No SMS needed): Manual OTP
Set `OTP_BACKEND=manual` in `.env`

The OTP prints to Docker logs. Admin can tell users their code manually.
View OTP: `docker compose logs api | grep "DEV OTP"`

### Recommended: Twilio SMS
1. Sign up at [twilio.com](https://twilio.com) (free trial: $15 credit)
2. Get phone number
3. Set in `.env`:
   ```
   OTP_BACKEND=twilio
   TWILIO_ACCOUNT_SID=ACxxxx
   TWILIO_AUTH_TOKEN=your_token
   TWILIO_PHONE_NUMBER=+1234567890
   ```

### Alternative: Invite Code Only
Skip OTP entirely — use invite codes:
1. Admin creates invite codes in admin panel
2. Users register with invite code + set a password (requires code change in auth)

---

## 10. Step 8 — Deploy Backend

```bash
cd /opt/familychat

# Build and start all services
docker compose up -d --build

# Check all services are running
docker compose ps

# Verify API is up
curl https://api.yourdomain.com/api/app/version?platform=android

# View logs
docker compose logs -f api
docker compose logs -f worker
```

**Expected output of `docker compose ps`:**
```
NAME              STATUS
familychat-api      Up (healthy)
familychat-worker   Up
familychat-postgres Up (healthy)
familychat-redis    Up (healthy)
familychat-nginx    Up
familychat-certbot  Up
```

---

## 11. Step 9 — Build & Deploy Admin Panel

```bash
# On your local machine (or VPS)
cd frontend-admin
npm install
npm run build
# Output is in dist/

# Copy to VPS
scp -r dist/* user@your-server:/var/www/admin/

# Or on VPS directly:
cd /opt/familychat/frontend-admin
npm install && npm run build
mkdir -p /var/www/admin
cp -r dist/* /var/www/admin/
```

Access the admin panel at: `https://admin.yourdomain.com`

---

## 12. Step 10 — Build & Sign Android APK

### 12.1 Configure the Flutter app

Edit `mobile/lib/services/api_service.dart`:
```dart
const String _baseUrl = 'https://api.yourdomain.com/api';
```

Edit `mobile/lib/services/websocket_service.dart`:
```dart
const String _wsUrl = 'wss://api.yourdomain.com/ws';
```

### 12.2 Place Firebase config
```bash
# Already downloaded in Step 6
cp ~/Downloads/google-services.json mobile/android/app/google-services.json
```

### 12.3 Create signing keystore (ONCE — keep this file safe!)
```bash
cd mobile
keytool -genkey -v \
  -keystore android/familychat-release.keystore \
  -alias familychat \
  -keyalg RSA \
  -keysize 2048 \
  -validity 10000

# You'll be prompted for passwords — remember them!
# BACKUP THIS FILE SECURELY — if lost, you cannot update the app
```

### 12.4 Configure signing

Create `mobile/android/key.properties`:
```properties
storePassword=YOUR_KEYSTORE_PASSWORD
keyPassword=YOUR_KEY_PASSWORD
keyAlias=familychat
storeFile=../familychat-release.keystore
```

Edit `mobile/android/app/build.gradle` — add signing config:
```gradle
android {
    ...
    signingConfigs {
        release {
            keyAlias keystoreProperties['keyAlias']
            keyPassword keystoreProperties['keyPassword']
            storeFile file(keystoreProperties['storeFile'])
            storePassword keystoreProperties['storePassword']
        }
    }
    buildTypes {
        release {
            signingConfig signingConfigs.release
            minifyEnabled true
            proguardFiles getDefaultProguardFile('proguard-android.txt'), 'proguard-rules.pro'
        }
    }
}
```

### 12.5 Build release APK
```bash
cd mobile
flutter pub get
flutter build apk --release

# Output:
# build/app/outputs/flutter-apk/app-release.apk
```

### 12.6 Get checksum
```bash
sha256sum build/app/outputs/flutter-apk/app-release.apk
# Note this value — you'll need it for admin panel
```

---

## 13. Step 11 — Publish APK to Your Website

### 13.1 Upload APK
```bash
# Copy APK to web server
scp build/app/outputs/flutter-apk/app-release.apk \
  user@your-server:/var/www/html/familychat-v1.0.0.apk
```

### 13.2 Register version in admin panel

1. Open `https://admin.yourdomain.com`
2. Go to **App Versions** → **+ New Version**
3. Fill in:
   - Version Code: `1` (increment for each release)
   - Version Name: `1.0.0`
   - APK URL: `https://yourdomain.com/familychat-v1.0.0.apk`
   - SHA-256: (from step 12.6)
   - Changelog: "Initial release"
   - ✅ Mark as latest

### 13.3 Create download page

Create `/var/www/html/download/index.html` with:
- Download button linking to APK
- Version info
- Install instructions (see template in `docs/download-page.html`)
- SHA-256 checksum display

---

## 14. Step 12 — Create Admin Account

```bash
# On VPS
docker compose exec api python manage.py shell

# In Django shell:
from apps.auth_app.models import User
admin = User.objects.create_superuser(
    phone='+1234567890',
    password='YourSecurePassword123!'
)
admin.status = 'ACTIVE'
admin.save()
print(f"Admin created: {admin.phone}")
exit()
```

---

## 15. Step 13 — First User Onboarding

### Create invite codes (admin panel)
1. Login to admin panel
2. Go to **Users** → (invite creation is via API for now)
3. Or via API:
```bash
curl -X POST https://api.yourdomain.com/api/admin/invites/create \
  -H "Authorization: Bearer YOUR_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"max_uses": 10, "expires_hours": 168}'
```

### Install app (user instructions to share)

1. Open `https://yourdomain.com/download` on Android phone
2. Tap "Download APK"
3. When prompted: **"Install unknown apps"** → allow for your browser
4. Install the downloaded file
5. Open FamilyChat
6. Enter your phone number
7. Enter OTP code (received via SMS or from admin)
8. Start chatting!

---

## 16. Maintenance & Operations

### Set up daily backups
```bash
# Add to crontab (runs at 2 AM daily)
crontab -e
# Add line:
0 2 * * * /opt/familychat/scripts/backup.sh >> /var/log/familychat-backup.log 2>&1
```

### Update the app
```bash
cd /opt/familychat
git pull origin main
bash scripts/deploy.sh
```

### View logs
```bash
docker compose logs -f api      # API logs
docker compose logs -f worker   # Celery logs
docker compose logs -f nginx    # Nginx access/error logs
```

### Monitor disk usage
```bash
df -h                           # Total disk
docker system df                # Docker usage
du -sh /var/lib/docker/volumes/ # Volume sizes
```

### Release a new APK version
1. Make code changes
2. Update `version` in `mobile/pubspec.yaml` (e.g., `1.1.0+2`)
3. Build: `flutter build apk --release`
4. Upload APK to server
5. In admin panel → App Versions → add new version with higher `version_code`
6. Users will see update banner on next app open

---

## 17. Troubleshooting

### API not responding
```bash
docker compose ps                    # Check all containers
docker compose logs api --tail=50    # Check errors
docker compose restart api
```

### WebSocket not connecting
- Check nginx config has `Upgrade` headers
- Verify `wss://` URL in Flutter app
- Check firewall: `ufw status`

### OTP not sending
- If `OTP_BACKEND=manual`: `docker compose logs api | grep "DEV OTP"`
- Check Twilio dashboard for errors
- Rate limit: max 10 OTPs/hour per phone

### Push notifications not working
- Verify `firebase-credentials.json` is mounted
- Check FCM token is registered (`/api/me/device` endpoint)
- Check Celery worker: `docker compose logs worker`

### Database connection error
```bash
docker compose exec postgres psql -U familychat -c "\l"
# If fails: docker compose restart postgres
```

### SSL certificate issues
```bash
docker compose run --rm certbot certificates   # List certs
docker compose run --rm certbot renew          # Force renew
docker compose restart nginx
```

---

## 18. Security Checklist

Before going live:

- [ ] Changed all passwords in `.env` from defaults
- [ ] `SECRET_KEY` is random 50+ chars
- [ ] `DEBUG=False` in `.env`
- [ ] Keystore backed up securely (offline + encrypted)
- [ ] Firebase credentials file not in git (add to `.gitignore`)
- [ ] `.env` not in git (add to `.gitignore`)
- [ ] HTTPS working on all three domains
- [ ] Admin password is strong
- [ ] Firewall configured (only 80, 443, SSH open)
- [ ] Fail2ban running
- [ ] Backups configured and tested
- [ ] S3 bucket is private (no public access)

---

## 19. Project Structure

```
familychat/
├── docker-compose.yml          # All services
├── .env.example                # Environment template
│
├── backend/                    # Django backend
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── config/
│   │   ├── settings.py         # All Django settings
│   │   ├── urls.py             # URL routing
│   │   ├── asgi.py             # ASGI + WebSocket
│   │   └── celery.py           # Celery config
│   └── apps/
│       ├── auth_app/           # OTP auth, users, invites
│       ├── chats/              # Chat models, WS consumer
│       ├── messages/           # Message models + API
│       ├── attachments/        # S3 upload, thumbnails
│       ├── notifications/      # FCM push tasks
│       ├── admin_panel/        # Admin REST API
│       └── app_versions/       # APK version management
│
├── frontend-admin/             # React + Tailwind admin panel
│   ├── src/
│   │   ├── App.jsx             # All pages + routing
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
│
├── mobile/                     # Flutter Android app
│   ├── pubspec.yaml
│   ├── lib/
│   │   ├── main.dart           # App entry point
│   │   ├── services/
│   │   │   ├── api_service.dart     # All REST calls
│   │   │   └── websocket_service.dart # WS connection
│   │   ├── providers/
│   │   │   ├── auth_provider.dart
│   │   │   ├── chat_provider.dart
│   │   │   └── websocket_provider.dart
│   │   └── screens/
│   │       ├── auth/           # Login, OTP screens
│   │       ├── chat/           # Chat list, chat screen
│   │       ├── splash_screen.dart
│   │       └── update_banner.dart  # APK update prompt
│   └── android/
│       └── app/
│           └── AndroidManifest.xml
│
├── nginx/
│   ├── nginx.conf              # Main nginx config
│   └── conf.d/default.conf     # Virtual hosts + SSL
│
└── scripts/
    ├── setup_server.sh         # VPS initial setup
    ├── setup_ssl.sh            # Let's Encrypt setup
    ├── deploy.sh               # Deploy updates
    └── backup.sh               # PostgreSQL backup
```

---

## API Quick Reference

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/auth/request-otp` | Send OTP to phone |
| POST | `/api/auth/verify-otp` | Verify OTP → get tokens |
| POST | `/api/auth/refresh` | Refresh access token |
| GET | `/api/me` | Get own profile |
| GET | `/api/chats` | List chats |
| POST | `/api/chats/direct` | Create 1:1 chat |
| POST | `/api/chats/group` | Create group chat |
| GET | `/api/chats/:id/messages` | Get messages (paginated) |
| POST | `/api/attachments/presign` | Get S3 upload URL |
| GET | `/api/app/version?platform=android` | Check for APK update |

**WebSocket:** `wss://api.yourdomain.com/ws?token=ACCESS_TOKEN`

---

*Built with Django + Flutter + React. For questions or issues, check the troubleshooting section above.*
