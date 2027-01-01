import hashlib
import hmac
import re
import emails

URL="https://script.google.com/macros/s/SyntheticDeploymentId/exec"
KEY="synthetic-test-key-not-real-"*4

class Response:
    def __init__(self,status,payload=None,headers=None):
        self.status_code=status
        self.payload=payload
        self.headers=headers or {}
    def json(self):
        return self.payload

def test_relay_configured_and_signed(monkeypatch):
    monkeypatch.setenv("OTP_APPS_SCRIPT_URL",URL)
    monkeypatch.setenv("OTP_APPS_SCRIPT_SECRET",KEY)
    assert emails.otp_email_enabled()
    data={}
    def post(url,json,timeout,allow_redirects):
        assert url==URL and not allow_redirects
        assert re.fullmatch(r"[a-f0-9]{32}",json["nonce"])
        assert json["to"]=="tester@example.test" and json["code"]=="012345"
        message="\n".join(("hb-otp-v1",str(json["ts"]),json["nonce"],json["to"],json["code"]))
        assert hmac.compare_digest(json["sig"],hmac.new(KEY.encode(),message.encode(),hashlib.sha256).hexdigest())
        data.update(json)
        return Response(302,headers={"Location":"https://script.googleusercontent.com/macros/echo?token=synthetic"})
    def get(url,timeout,allow_redirects):
        assert url.startswith("https://script.googleusercontent.com/") and not allow_redirects
        return Response(200,{"ok":True})
    monkeypatch.setattr(emails.requests,"post",post)
    monkeypatch.setattr(emails.requests,"get",get)
    assert emails.send_login_code("tester@example.test","012345")
    assert data["code"]=="012345"
    monkeypatch.setattr(emails.requests,"get",lambda *a,**k: Response(200,{"ok":False}))
    assert not emails.send_login_code("tester@example.test","012345")

def test_relay_rejects_untrusted_configuration_redirect_and_partial(monkeypatch):
    monkeypatch.setenv("OTP_APPS_SCRIPT_URL","https://example.test/macros/s/abc/exec")
    monkeypatch.setenv("OTP_APPS_SCRIPT_SECRET",KEY)
    assert not emails.otp_email_enabled()
    assert not emails.send_login_code("tester@example.test","012345")
    monkeypatch.setenv("OTP_APPS_SCRIPT_URL",URL)
    monkeypatch.delenv("OTP_APPS_SCRIPT_SECRET")
    assert not emails.otp_email_enabled()
    monkeypatch.setenv("OTP_APPS_SCRIPT_SECRET",KEY)
    monkeypatch.setattr(emails.requests,"post",lambda *a,**k: Response(307,headers={"Location":"https://example.test/"}))
    assert not emails.send_login_code("tester@example.test","012345")
    monkeypatch.setattr(emails.requests,"post",lambda *a,**k: Response(302,headers={"Location":"https://script.googleusercontent.com.evil.test/"}))
    assert not emails.send_login_code("tester@example.test","012345")
