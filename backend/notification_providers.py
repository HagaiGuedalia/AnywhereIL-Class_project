"""Explicitly enabled, fail-closed SMTP and Meta WhatsApp adapters.

Importing this module, constructing the transport, and inspecting configuration
never sends anything. No dotenv files, unverified TLS, debug logging or redirects.
"""
import json
import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import make_msgid
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler, ProxyHandler

TIMEOUT_SECONDS = 10
MAX_RESPONSE_BYTES = 64 * 1024
SAFE_CODES = frozenset({
    "sending_disabled", "unsupported_channel", "configuration_invalid",
    "smtp_missing_settings", "whatsapp_missing_settings", "recipient_invalid",
    "recipient_unverified", "whatsapp_opt_in_required", "template_not_confirmed",
    "smtp_authentication_failed", "smtp_recipient_rejected", "smtp_message_rejected",
    "smtp_unavailable", "smtp_tls_failed", "smtp_protocol_failed",
    "whatsapp_authentication_failed", "whatsapp_request_rejected",
    "whatsapp_rate_limited", "whatsapp_unavailable", "whatsapp_invalid_response",
    "whatsapp_tls_failed",
    "provider_result_uncertain", "provider_error",
})
EVENT_MESSAGES = {
    "submitted": "בקשת האירוח נשמרה. אפשר לעקוב אחריה באתר.",
    "accepted": "האירוח אושר. פרטי האירוח זמינים באזור האישי באתר.",
    "cancelled": "האירוח בוטל או השתנה. יש לבדוק את העדכון באזור האישי באתר.",
    "declined": "יש עדכון להתאמה. הבקשה עדיין זמינה למשפחות אחרות באתר.",
    "matching": "פורסמה בקשת אירוח שעשויה להתאים לכם. הפרטים זמינים באתר.",
    "reminder": "תזכורת לאירוח הקרוב. פרטי האירוח זמינים באתר.",
    "generic": "יש עדכון חדש באזור האישי שלכם באתר Anywhere in Israel.",
}


class ProviderError(Exception):
    """Only safe fixed codes cross the adapter boundary; never provider bodies."""
    def __init__(self, code, *, retryable=False, uncertain=False):
        self.code = code if code in SAFE_CODES else "provider_error"
        self.retryable = bool(retryable)
        self.uncertain = bool(uncertain)
        super().__init__(self.code)


def require_enabled(environ=None):
    env = os.environ if environ is None else environ
    # Missing DEMO_MODE is not equivalent to an explicit false.
    if env.get("NOTIFICATION_SEND_MODE") != "enabled" or env.get("DEMO_MODE", "").lower() != "false":
        raise ProviderError("sending_disabled")


def public_origin(environ):
    value = environ.get("APP_PUBLIC_URL", "")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        raise ProviderError("configuration_invalid") from None
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path not in ("", "/")
            or port not in (None, 443) or re.search(r"[\s\x00-\x1f\x7f]", value)):
        raise ProviderError("configuration_invalid")
    return value.rstrip("/")


def email_address(value):
    if not isinstance(value, str) or len(value) > 254 or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z]{2,63}", value):
        raise ProviderError("recipient_invalid")
    return value


def tls_context():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # A credential-bearing request must never follow a provider redirect.
        return None


class ConfiguredTransport:
    simulation = False

    def __init__(self, environ=None):
        self.environ = os.environ if environ is None else environ

    def check_configuration(self, channel):
        require_enabled(self.environ)
        public_origin(self.environ)
        if channel == "email":
            self._smtp_settings()
        elif channel == "whatsapp":
            self._whatsapp_settings()
        else:
            raise ProviderError("unsupported_channel")
        return {"configured": True, "channel": channel, "simulation": False}

    def send(self, channel, recipient, notification):
        # Check on EVERY invocation, including an operator disabling an existing
        # worker after it constructed this object.
        self.check_configuration(channel)
        if channel == "email":
            return self._email(recipient, notification)
        return self._whatsapp(recipient)

    def _smtp_settings(self):
        env = self.environ
        if not all(env.get(key) for key in ("SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM", "SMTP_SECURITY")):
            raise ProviderError("smtp_missing_settings")
        host, security = env["SMTP_HOST"], env["SMTP_SECURITY"]
        if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", host) or security not in ("ssl", "starttls"):
            raise ProviderError("configuration_invalid")
        try:
            port = int(env.get("SMTP_PORT", "465" if security == "ssl" else "587"))
            sender = email_address(env["SMTP_FROM"])
        except (ValueError, ProviderError):
            raise ProviderError("configuration_invalid") from None
        if port not in (465, 587) or (security == "ssl" and port != 465) or (security == "starttls" and port != 587):
            raise ProviderError("configuration_invalid")
        return host, port, security, sender

    def _email(self, recipient, notification):
        address = email_address(recipient.get("email"))
        if recipient.get("email_verified") is not True:
            raise ProviderError("recipient_unverified")
        host, port, security, sender = self._smtp_settings()
        origin = public_origin(self.environ)
        message = EmailMessage()
        message["From"] = sender
        message["To"] = address
        message["Subject"] = "עדכון מ־Anywhere in Israel"
        message["Message-ID"] = make_msgid(domain=sender.rsplit("@", 1)[1])
        # Fixed event text and fixed application URL only: raw title/body, names,
        # full addresses, free text and arbitrary links are never forwarded.
        event = notification.get("event", "generic")
        text = EVENT_MESSAGES.get(event, EVENT_MESSAGES["generic"]) + "\n" + origin + "/#requests"
        token = notification.get("unsubscribe_token")
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,100}", token):
            raise ProviderError("configuration_invalid")
        text += "\nניהול דיוור שאינו חיוני: " + origin + "/?unsubscribe=" + token + "#unsubscribe"
        message.set_content(text, charset="utf-8")
        try:
            context = tls_context()
            if security == "ssl":
                connection = smtplib.SMTP_SSL(host, port, timeout=TIMEOUT_SECONDS, context=context)
            else:
                connection = smtplib.SMTP(host, port, timeout=TIMEOUT_SECONDS)
            with connection as smtp:
                smtp.ehlo()
                if security == "starttls":
                    smtp.starttls(context=context)
                    smtp.ehlo()
                smtp.login(self.environ["SMTP_USERNAME"], self.environ["SMTP_PASSWORD"])
                refused = smtp.send_message(message, from_addr=sender, to_addrs=[address])
                if refused:
                    raise ProviderError("smtp_recipient_rejected")
        except ProviderError:
            raise
        except smtplib.SMTPAuthenticationError:
            raise ProviderError("smtp_authentication_failed") from None
        except smtplib.SMTPRecipientsRefused as exc:
            transient = all(400 <= int(code) < 500 for code, _ in exc.recipients.values())
            raise ProviderError("smtp_recipient_rejected", retryable=transient) from None
        except smtplib.SMTPDataError as exc:
            raise ProviderError("smtp_message_rejected", retryable=400 <= exc.smtp_code < 500) from None
        except smtplib.SMTPConnectError:
            raise ProviderError("smtp_unavailable", retryable=True) from None
        except ssl.SSLError:
            raise ProviderError("smtp_tls_failed") from None
        except smtplib.SMTPNotSupportedError:
            raise ProviderError("smtp_protocol_failed") from None
        except (OSError, smtplib.SMTPException):
            # The server may have accepted DATA before the connection was lost.
            # The worker does not automatically retry ambiguous outcomes.
            raise ProviderError("provider_result_uncertain", uncertain=True) from None
        return {"status": "Sent", "provider_id": str(message["Message-ID"]), "simulation": False}

    def _whatsapp_settings(self):
        env = self.environ
        keys = ("WHATSAPP_API_VERSION", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_ACCESS_TOKEN", "WHATSAPP_TEMPLATE_NAME", "WHATSAPP_TEMPLATE_LANGUAGE")
        if not all(env.get(key) for key in keys):
            raise ProviderError("whatsapp_missing_settings")
        if env.get("WHATSAPP_TEMPLATE_APPROVED") != "true":
            raise ProviderError("template_not_confirmed")
        if (not re.fullmatch(r"v[0-9]{1,3}\.[0-9]{1,2}", env["WHATSAPP_API_VERSION"])
                or not re.fullmatch(r"[0-9]{5,30}", env["WHATSAPP_PHONE_NUMBER_ID"])
                or not re.fullmatch(r"[a-z0-9_]{1,512}", env["WHATSAPP_TEMPLATE_NAME"])
                or not re.fullmatch(r"[a-z]{2,3}(?:_[A-Z]{2})?", env["WHATSAPP_TEMPLATE_LANGUAGE"])
                or re.search(r"[\s\x00-\x1f\x7f]", env["WHATSAPP_ACCESS_TOKEN"])):
            raise ProviderError("configuration_invalid")
        return "https://graph.facebook.com/" + env["WHATSAPP_API_VERSION"] + "/" + env["WHATSAPP_PHONE_NUMBER_ID"] + "/messages"

    def _whatsapp(self, recipient):
        if recipient.get("phone_verified") is not True:
            raise ProviderError("recipient_unverified")
        if recipient.get("whatsapp_opt_in") is not True:
            raise ProviderError("whatsapp_opt_in_required")
        phone = recipient.get("phone", "")
        if not isinstance(phone, str) or not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone):
            raise ProviderError("recipient_invalid")
        endpoint = self._whatsapp_settings()
        # Operator-approved generic utility template, with NO dynamic components.
        # The approved template itself must contain the application URL. This
        # prevents arbitrary private free text/address from entering a template.
        payload = {"messaging_product":"whatsapp", "recipient_type":"individual",
                   "to":phone[1:], "type":"template", "template":{
                       "name":self.environ["WHATSAPP_TEMPLATE_NAME"],
                       "language":{"code":self.environ["WHATSAPP_TEMPLATE_LANGUAGE"]}}}
        request = Request(endpoint, data=json.dumps(payload).encode("utf-8"), method="POST", headers={
            "Authorization":"Bearer " + self.environ["WHATSAPP_ACCESS_TOKEN"],
            "Content-Type":"application/json", "Accept":"application/json"})
        try:
            opener = build_opener(ProxyHandler({}), HTTPSHandler(context=tls_context()), NoRedirect())
            with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
                if response.status != 200:
                    raise ProviderError("whatsapp_invalid_response", uncertain=True)
                raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise ProviderError("whatsapp_invalid_response", uncertain=True)
            result = json.loads(raw)
            provider_id = result["messages"][0]["id"]
            if not isinstance(provider_id, str) or not re.fullmatch(r"wamid\.[A-Za-z0-9+/=._-]{1,200}", provider_id):
                raise ProviderError("whatsapp_invalid_response", uncertain=True)
        except ProviderError:
            raise
        except HTTPError as exc:
            code=exc.code
            # Close the response without reading/logging its potentially private
            # error body; also avoids resource-warning reprs exposing that body.
            exc.close()
            if code in (401, 403):
                raise ProviderError("whatsapp_authentication_failed") from None
            if code == 429:
                raise ProviderError("whatsapp_rate_limited", retryable=True) from None
            if 500 <= code <= 599:
                raise ProviderError("whatsapp_unavailable", retryable=True) from None
            raise ProviderError("whatsapp_request_rejected") from None
        except (json.JSONDecodeError, KeyError, IndexError, TypeError, UnicodeDecodeError):
            raise ProviderError("whatsapp_invalid_response", uncertain=True) from None
        except ssl.SSLError:
            raise ProviderError("whatsapp_tls_failed") from None
        except (URLError, OSError):
            raise ProviderError("provider_result_uncertain", uncertain=True) from None
        # API acceptance is not proof of handset delivery. Only a separately
        # authenticated provider webhook may establish a Delivered state.
        return {"status":"Sent", "provider_id":provider_id, "simulation":False}
