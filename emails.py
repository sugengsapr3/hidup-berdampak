"""
Pengiriman email notifikasi via Resend (HTTP API, cocok untuk serverless Vercel).

Dipakai saat pembayaran kelas berhasil:
- Email ke PEMBELI  : konfirmasi akses kelas.
- Email ke ADMIN    : info ada pembelian (email pembeli, kelas, jumlah).

Konfigurasi via environment:
- RESEND_API_KEY : API key dari resend.com (wajib agar email terkirim)
- EMAIL_FROM      : alamat pengirim (default onboarding@resend.dev sebelum domain sendiri)
- ADMIN_EMAIL     : tujuan notifikasi admin (default hidup.berdampak.media@gmail.com)

Aman: bila RESEND_API_KEY belum di-set, fungsi tidak error, hanya melewati kirim.
"""
import os
import hashlib
import hmac
import secrets
import time
import re
from urllib.parse import urlsplit
from email.utils import parseaddr

import requests

RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "").strip()
EMAIL_FROM = os.environ.get("EMAIL_FROM", "HIDUP BERDAMPAK <onboarding@resend.dev>").strip()
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "hidup.berdampak.media@gmail.com").strip()

_RESEND_ENDPOINT = "https://api.resend.com/emails"


def emails_enabled():
    return bool(RESEND_API_KEY)


def otp_relay_config():
    url = os.environ.get("OTP_APPS_SCRIPT_URL", "").strip()
    secret = os.environ.get("OTP_APPS_SCRIPT_SECRET", "").strip()
    if not url or len(secret) < 48:
        return None
    try:
        parsed = urlsplit(url)
        valid = (parsed.scheme == "https" and parsed.netloc == "script.google.com"
                 and not parsed.query and not parsed.fragment
                 and re.fullmatch(r"/macros/s/[A-Za-z0-9_-]+/exec", parsed.path))
    except ValueError:
        return None
    return (url,secret) if valid else None

def otp_relay_selected():
    return bool(os.environ.get("OTP_APPS_SCRIPT_URL") or os.environ.get("OTP_APPS_SCRIPT_SECRET"))

def otp_email_enabled():
    if otp_relay_selected():
        return otp_relay_config() is not None

    sender = parseaddr(os.environ.get("OTP_EMAIL_FROM", EMAIL_FROM))[1].lower()
    # A recipient-restricted testing sender cannot serve real learner accounts.
    return bool((os.environ.get("OTP_RESEND_API_KEY") or RESEND_API_KEY) and "@" in sender and not sender.endswith("@resend.dev"))

def _send_gmail_relay(to, code):
    config = otp_relay_config()
    if not config or not re.fullmatch(r"[0-9]{6}", code):
        return False
    url,key = config
    ts = int(time.time())
    nonce = secrets.token_hex(16)
    payload = {"ts":ts,"nonce":nonce,"to":to,"code":code}
    message = "\n".join(("hb-otp-v1",str(ts),nonce,to,code))
    payload["sig"] = hmac.new(key.encode(),message.encode(),hashlib.sha256).hexdigest()
    try:
        # ContentService redirects to a read-only result on script.googleusercontent.com.
        # Do not allow requests to forward the signed body to a different endpoint.
        resp = requests.post(url,json=payload,timeout=15,allow_redirects=False)
        if resp.status_code in (302,303):
            location = resp.headers.get("Location","")
            parsed = urlsplit(location)
            if parsed.scheme != "https" or parsed.netloc != "script.googleusercontent.com":
                return False
            resp = requests.get(location,timeout=10,allow_redirects=False)
        return resp.status_code == 200 and resp.json().get("ok") is True
    except (requests.RequestException,ValueError,AttributeError):
        return False

def send_login_code(to, code):
    if otp_relay_selected():
        return _send_gmail_relay(to,code)
    if not otp_email_enabled():
        return False
    html = f"""
    <div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;color:#242124;padding:24px">
      <h2>HIDUP BERDAMPAK</h2>
      <p>Gunakan kode berikut untuk masuk ke akunmu:</p>
      <p style="font-size:32px;font-weight:bold;letter-spacing:8px;background:#f6edf0;padding:18px;text-align:center">{code}</p>
      <p>Kode berlaku 10 menit dan hanya bisa digunakan sekali. Jangan bagikan kode kepada siapa pun.</p>
      <p>Jika kamu tidak meminta kode ini, abaikan pesan ini.</p>
    </div>"""
    ok, _ = _send(to, "Kode masuk Hidup Berdampak", html,
                  sender=os.environ.get("OTP_EMAIL_FROM", EMAIL_FROM),
                  api_key=os.environ.get("OTP_RESEND_API_KEY") or RESEND_API_KEY)
    return ok

def _rupiah(amount):
    try:
        return "Rp " + f"{int(amount):,}".replace(",", ".")
    except Exception:
        return f"Rp {amount}"


def _send(to, subject, html, *, attachment=None, sender=None, api_key=None):
    """Kirim satu email. Kembalikan (ok, error). Tidak melempar exception."""
    key = api_key or RESEND_API_KEY
    if not key:
        return False, "RESEND_API_KEY belum di-set."
    payload = {"from": sender or EMAIL_FROM, "to": [to], "subject": subject, "html": html}
    if attachment:
        payload["attachments"] = [attachment]
    try:
        resp = requests.post(
            _RESEND_ENDPOINT,
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=15,
        )
        if resp.status_code in (200, 201):
            return True, None
        return False, f"Resend {resp.status_code}: {resp.text}"
    except Exception as e:
        return False, repr(e)


def send_purchase_emails(buyer_email, buyer_name, course_title, amount):
    """Kirim email ke pembeli & admin setelah pembayaran berhasil.

    Mengembalikan dict berisi status masing-masing (untuk logging).
    Tidak pernah melempar exception agar tidak mengganggu alur webhook.
    """
    result = {"buyer": None, "admin": None}
    if not RESEND_API_KEY:
        return result

    nama = buyer_name or buyer_email.split("@")[0]
    harga = _rupiah(amount)

    # --- Email ke PEMBELI ---
    buyer_html = f"""
    <div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;color:#1d1d1f">
      <h2 style="color:#0f1115">Pembayaran Berhasil 🌱</h2>
      <p>Halo {nama},</p>
      <p>Terima kasih. Pembayaranmu untuk kelas
         <strong>{course_title}</strong> sebesar <strong>{harga}</strong>
         telah kami terima.</p>
      <p>Kamu sekarang sudah punya akses penuh ke kelas ini. Buka lewat halaman
         Akun kamu:</p>
      <p>
        <a href="https://hidupberdampak.vercel.app/akun"
           style="background:#D9A441;color:#17130A;padding:12px 22px;border-radius:10px;
                  text-decoration:none;font-weight:bold">Buka Kelas Saya</a>
      </p>
      <p style="color:#6b7280;font-size:13px;margin-top:24px">
        HIDUP. BERDAMPAK — Live with Purpose. Create Impact.
      </p>
    </div>
    """
    ok, err = _send(buyer_email, f"Pembayaran berhasil — {course_title}", buyer_html)
    result["buyer"] = "ok" if ok else f"gagal: {err}"

    # --- Email ke ADMIN ---
    admin_html = f"""
    <div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;color:#1d1d1f">
      <h2 style="color:#0f1115">Pembelian Kelas Baru 💰</h2>
      <p>Ada pembayaran kelas yang berhasil:</p>
      <table style="border-collapse:collapse;width:100%">
        <tr><td style="padding:6px 0;color:#6b7280">Kelas</td>
            <td style="padding:6px 0"><strong>{course_title}</strong></td></tr>
        <tr><td style="padding:6px 0;color:#6b7280">Pembeli</td>
            <td style="padding:6px 0">{nama} ({buyer_email})</td></tr>
        <tr><td style="padding:6px 0;color:#6b7280">Jumlah</td>
            <td style="padding:6px 0"><strong>{harga}</strong></td></tr>
      </table>
      <p style="color:#6b7280;font-size:13px;margin-top:24px">
        Notifikasi otomatis dari hidupberdampak.vercel.app
      </p>
    </div>
    """
    ok2, err2 = _send(ADMIN_EMAIL, f"[Pembelian] {course_title} — {harga}", admin_html)
    result["admin"] = "ok" if ok2 else f"gagal: {err2}"

    return result

