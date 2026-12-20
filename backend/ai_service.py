"""Explicit AI provider adapter: local rules by default; no private records forwarded."""
import json
import math
import os
import re
import threading
import time
import unicodedata
from collections import Counter, deque
from functools import lru_cache
from urllib import request, error

MAX_MESSAGE = 1600
_MAX_RESPONSE = 65536
_calls = deque()
_lock = threading.Lock()

# Synthetic navigation utterances only. Never extended from user messages or records.
# The parameters below are learned from these examples, rather than keyword routing.
_TRAINING = {
    "request": (
        "איך יוצרים בקשת אירוח", "אני מחפש אירוח לשבת", "הגשת בקשה לארוחת שבת", "לבחור תאריך ועיר לבקשה",
        "לבטל בקשת אירוח קיימת", "האם אפשר לבקש לינה וסעודה", "בקשה לשני אורחים בירושלים", "איפה הבקשות ששלחתי",
        "בחירת סעודות ומספר אורחים", "שינוי העדפות בקשת אירוח",
        "create a hospitality request", "find a Shabbat meal", "submit my hosting request", "cancel an existing request",
        "choose request date and cities", "request dinner and overnight sleeping", "where are my requests", "number of guests for a meal",
    ),
    "host": (
        "איך מארחים מקבלים אורח", "איפה בקשות שמתאימות לבית שלי", "לקבל התאמה לאירוח", "מארח רוצה לראות לוח אירוח",
        "עדכון קיבולת המשפחה המארחת", "מתי המנהל מאשר מארחים", "להסתיר התאמה שלא מתאימה", "הזמנת משפחה חדשה לארח",
        "לראות אירוחים שאישרתי", "קבלת אורחים וסידור לוח המארח",
        "accept a guest as a host", "show matching guest requests", "view my hosting schedule", "change host capacity",
        "waiting for host approval", "hide a match from the list", "invite another host family", "confirm a guest match",
    ),
    "profile": (
        "איך מעדכנים פרופיל", "שינוי מספר הטלפון שלי", "להעלות תמונת פרופיל", "עריכת השם והמוסד",
        "איפה מוסיפים אלרגיות", "לשנות פרטים אישיים", "רוצה לעדכן עיר בפרופיל", "איך מסירים תמונה אישית",
        "העדפות כשרות בפרופיל", "איפה אפשר לכתוב על עצמי",
        "edit my profile information", "change my phone number", "upload a profile photo", "update personal details",
        "change my institution or name", "add dietary allergies to profile", "remove my picture", "update profile city",
    ),
    "account": (
        "איך נרשמים למערכת", "כניסה לחשבון שלי", "להתחבר בתור אורח", "יציאה מהחשבון",
        "מחיקת חשבון עם סיסמה", "איפה טופס הרשמה", "איך ליצור חשבון חדש", "האם ניתן להירשם כמארח",
        "אני לא זוכר את הסיסמה", "הרשמה עם אימייל וסיסמה",
        "how to register an account", "sign in to my account", "log out of the application", "delete my account",
        "create a new guest account", "where is the registration form", "forgot my password", "login with email and password",
    ),
    "notifications": (
        "איפה רואים התראות", "לסמן הודעה כנקראה", "לעדכן העדפות אימייל", "להפסיק הודעות וואטסאפ",
        "העדפות קשר ותזכורות", "איך לבטל תזכורות אירוח", "לקרוא עדכונים על בקשות", "לא לקבל הודעות חיצוניות",
        "מתי שולחים הודעת אישור", "התראות ועדכונים באזור האישי",
        "where are my notifications", "mark notification as read", "change email preferences", "turn off WhatsApp messages",
        "unsubscribe from reminders", "read my recent updates", "notification delivery settings", "stop external messages",
    ),
    "support": (
        "איך פונים לתמיכה", "לפתוח פנייה לעזרה", "לדווח על תקלה באתר", "המערכת לא עובדת לי",
        "איפה רואים תשובת צוות", "מעקב אחרי פנייה פתוחה", "לשלוח שאלה לצוות התמיכה", "אני צריך עזרה עם בעיה",
        "איך ליצור קשר עם מנהל", "לשלוח משוב על תקלה טכנית",
        "contact the support team", "report a technical problem", "open a support ticket", "the website is broken",
        "track my help ticket", "where is the team reply", "send a question to support", "get help with an error",
    ),
    "other": (
        "תחזית מזג האוויר והטמפרטורה", "חדשות פוליטיקה ובחירות", "תוצאות משחקי ספורט וכדורגל", "מתכון לעוגת שוקולד",
        "פתרון תרגיל מתמטי", "המלצה רפואית ותרופות", "סיפור דמיוני על בעלי חיים", "ייעוץ השקעות בבורסה",
        "אסטרונומיה וכוכבי לכת", "כתיבת שירה וספרות",
        "weather forecast temperature and rain", "political news and elections", "sports scores and football games", "bake a chocolate cake recipe",
        "mathematics algebra and calculus", "medical advice and medication", "creative fiction and poetry", "stock market investment advice",
    ),
}
_STOP_WORDS = frozenset((
    "how do i my a an the to of in on is can where with and me please want are what it "
    "איך אני את שלי מה לי האם אפשר על רוצה איפה עם של זה אתכם בבקשה"
).split())


def _features(text):
    words = re.findall(r"[a-z\u0590-\u05ff]+", unicodedata.normalize("NFKC", text).lower())
    features = Counter()
    for word in words:
        if word in _STOP_WORDS:
            continue
        features["w:" + word] += 1
        for size in (3, 4):
            for index in range(max(0, len(word) - size + 1)):
                features["c:" + word[index:index + size]] += 1
    return Counter({key: min(3, value) for key, value in features.items()})


class _IntentModel:
    """Small multinomial Naive Bayes model with learned character/word counts."""
    def __init__(self, examples):
        self.counts = {intent: Counter() for intent in examples}
        self.documents = {intent: len(rows) for intent, rows in examples.items()}
        for intent, rows in examples.items():
            for text in rows:
                self.counts[intent].update(_features(text))
        self.vocabulary = frozenset(key for counts in self.counts.values() for key in counts)
        self.totals = {intent: sum(counts.values()) for intent, counts in self.counts.items()}

    def predict(self, text):
        features = _features(text)
        known = {key: count for key, count in features.items() if key in self.vocabulary}
        coverage = sum(known.values()) / max(1, sum(features.values()))
        if len(known) < 2 or coverage < .30:
            return {"intent": "unknown", "confidence": 0.0, "coverage": round(coverage, 3)}
        alpha, scores = .5, {}
        total_docs = sum(self.documents.values())
        for intent, counts in self.counts.items():
            denominator = self.totals[intent] + alpha * len(self.vocabulary)
            scores[intent] = math.log(self.documents[intent] / total_docs) + sum(
                count * math.log((counts[key] + alpha) / denominator) for key, count in known.items())
        maximum = max(scores.values())
        exp = {intent: math.exp(score - maximum) for intent, score in scores.items()}
        total = sum(exp.values())
        ranked = sorted(((intent, value / total) for intent, value in exp.items()), key=lambda row: row[1], reverse=True)
        intent, confidence = ranked[0]
        if intent == "other" or confidence < .72 or confidence - ranked[1][1] < .20:
            intent = "unknown"
        return {"intent": intent, "confidence": round(confidence, 4), "coverage": round(coverage, 3)}


@lru_cache(maxsize=1)
def _intent_model():
    return _IntentModel(_TRAINING)


def _local_model(message):
    result = _intent_model().predict(message)
    responses = {
        "request": "במסך בקשה חדשה בוחרים תאריך מלוח האירוח, ערים, מספר אורחים, סעודות ולינה. לאחר בדיקה שולחים ועוקבים במסך בקשות האירוח שלי; שם גם מבטלים בקשה.",
        "host": "מארחים משלימים פרופיל וממתינים לאישור מנהל. לאחר האישור מסך בקשות שמתאימות לי מציג התאמות לפי פרטי האירוח והקיבולת. אפשר לקבל או להסתיר בקשה, ולראות אירוחים מאושרים בלוח האירוח.",
        "profile": "במסך הפרופיל שלי אפשר לערוך שם, טלפון, עיר, מוסד, העדפות ותמונה. אחרי העריכה בוחרים שמירת השינויים. שתפו רק מידע הנחוץ לאירוח.",
        "account": "הרשמה וכניסה זמינות בראש האתר. אורחים בוחרים מוסד, ומארחים בוחרים עיר וממתינים לאישור. יציאה זמינה בראש האזור האישי; מחיקת חשבון בפרופיל דורשת סיסמה. לעזרה בסיסמה פנו לתמיכה; איפוס חיצוני דורש הגדרת ספק זהות.",
        "notifications": "במסך עדכונים והעדפות קוראים התראות ומסמנים כנקרא. אפשר לעדכן העדפות אימייל ו־WhatsApp. בסביבת הפיתוח ההודעות נשמרות במערכת ואינן נשלחות לספק חיצוני.",
        "support": "במסך עזרה ותמיכה כותבים נושא ותיאור ושולחים פנייה. באזור הפניות שלי אפשר לעקוב אחרי מצב הטיפול ותשובת הצוות. אין צורך לשתף סיסמאות או מידע רגיש.",
        "unknown": "המודל המקומי לא זיהה בביטחון נושא נתמך. נסחו שאלה על הרשמה, פרופיל, בקשות אירוח, מארחים, התראות או תמיכה. העוזר מוגבל להדרכת שימוש במערכת.",
    }
    return {"answer": responses[result["intent"]], "provider": "local_model", "intent": result["intent"],
            "confidence": result["confidence"], "model_type": "multinomial_naive_bayes_character_ngrams",
            "limitations": "מודל סיווג כוונות קטן שאומן על דוגמאות סינתטיות; אינו מודל שפה גדול. התשובה נבחרת ממדריך קבוע, ללא גישה לנתונים פרטיים או אישור אירוח."}


def _safe_message(message):
    if not isinstance(message, str) or not message.strip() or len(message) > MAX_MESSAGE:
        raise ValueError("Message must contain 1 to 1600 characters")
    text = message.strip()
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[email removed]", text)
    text = re.sub(r"(?:sk-|sb_secret_)[A-Za-z0-9_-]+", "[secret removed]", text)
    text = re.sub(r"(?:\+?\d[\d ()-]{6,}\d)", "[number removed]", text)
    return text


def _local(message):
    if any(word in message.lower() for word in ("אירוח", "בקשה", "request", "שבת")):
        answer = "כדי לבקש אירוח, בחרו שבת עתידית, ערים מתאימות, מספר אורחים, ארוחות והאם נדרשת לינה. בדקו את הפרטים לפני שליחה. אפשר לעקוב אחר המצב במסך הבקשות."
    elif any(word in message.lower() for word in ("מארח", "host", "קיבולת")):
        answer = "מארחים משלימים פרופיל וממתינים לאישור מנהל. לאחר האישור ניתן לצפות בבקשות המתאימות לעיר ולקיבולת, להסתיר בקשה או לקבל אורח ולבדוק את לוח האירוח."
    elif any(word in message.lower() for word in ("פרופיל", "profile", "פרטיות")):
        answer = "בפרופיל אפשר לעדכן פרטים והעדפות. שתפו רק מידע הנחוץ לאירוח. מידע פרטי אינו מוצג במפה הציבורית, ומחיקת חשבון דורשת אימות."
    else:
        answer = "אפשר לעזור בניווט בהרשמה, פרופיל, בקשות אירוח ומסלול המארחים. כתבו על איזו פעולה תרצו הסבר. אין למסור כאן פרטים אישיים, מספרי טלפון או סודות."
    return {"answer": answer, "provider": "local_rules", "limitations": "הדרכה מקומית מבוססת כללים; לא הופעל מודל AI חיצוני."}


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _request_openai(payload, api_key):
    req = request.Request(
        "https://api.openai.com/v1/responses", data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"}, method="POST",
    )
    opener = request.build_opener(_NoRedirect())
    with opener.open(req, timeout=15) as response:
        raw = response.read(_MAX_RESPONSE + 1)
    if len(raw) > _MAX_RESPONSE:
        raise ValueError("Response too large")
    return json.loads(raw)


def assist(message: str, context: dict | None = None) -> dict:
    """Return truthful provider status. Context/records are never part of an external prompt.

    Explicit AI_PROVIDER=openai, OPENAI_API_KEY and OPENAI_MODEL enable billed calls.
    The API endpoint authenticates callers; this adapter also bounds process-wide calls.
    No request bodies, credentials or model errors are logged or returned.
    """
    safe = _safe_message(message)
    provider = os.getenv("AI_PROVIDER", "local_rules").lower()
    if provider == "local_rules":
        return _local(safe)
    if provider == "local_model":
        return _local_model(safe)
    if provider != "openai":
        return {"answer": "ספק העזרה אינו זמין כרגע.", "provider": "unavailable", "limitations": "Invalid provider configuration"}
    key, model = os.getenv("OPENAI_API_KEY", ""), os.getenv("OPENAI_MODEL", "")
    if not key or not model:
        return {"answer": "עזרת AI חיצונית עדיין אינה מוגדרת. אפשר להמשיך להשתמש במערכת.", "provider": "unavailable", "limitations": "OpenAI requires explicit key and model configuration"}
    now = time.monotonic()
    with _lock:
        while _calls and now - _calls[0] > 60:
            _calls.popleft()
        if len(_calls) >= 20:
            return {"answer": "הגעתם למגבלת פניות העזרה. נסו שוב בעוד דקה.", "provider": "unavailable", "limitations": "Rate limited"}
        _calls.append(now)
    payload = {
        "model": model, "store": False, "max_output_tokens": 400,
        "instructions": "Answer briefly in Hebrew as the Anywhere in Israel hospitality app helper. Give navigation and request-writing guidance only. Never claim to save, book, approve or contact anyone. Do not invent availability or access to private records. Do not infer sensitive religious/health characteristics or decide hosting eligibility. Tell users not to provide personal data or secrets.",
        "input": safe,
    }
    try:
        response = _request_openai(payload, key)
        texts = [part["text"] for item in response.get("output", []) if item.get("type") == "message"
                 for part in item.get("content", []) if part.get("type") == "output_text" and isinstance(part.get("text"), str)]
        if not texts:
            raise ValueError("No text response")
        return {"answer": "\n".join(texts)[:4000], "provider": "openai", "limitations": "תשובת מודל עשויה לטעות; אין בה אישור אירוח או גישה לנתונים פרטיים."}
    except (error.URLError, TimeoutError, OSError, ValueError, TypeError, KeyError, AttributeError):
        return {"answer": "עזרת AI אינה זמינה כרגע. נסו שוב מאוחר יותר.", "provider": "unavailable", "limitations": "Provider request failed"}
