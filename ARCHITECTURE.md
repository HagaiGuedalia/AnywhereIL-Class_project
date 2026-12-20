# ארכיטקטורת המערכת

עודכן: 20.12.2026. המוצר החדש הוא סביבת פיתוח נפרדת בעלת שמירה אמיתית, שני תהליכי API ו־pool חיבורים בלעדי לכל תהליך. אין ערבוב זהויות או מידע עם מסד Supabase המשותף.

```mermaid
flowchart LR
    B[דפדפן עברי RTL] -->|localhost:3001| N[Nginx fullfrontend]
    N -->|same-origin /api| F[FastAPI fullbackend]
    F --> S[(SQLite /data/application.db)]
    R[תזמון תזכורות חמישי] --> S
    K[גיבוי יומי ושחזור] --> S
    K --> BK[(גיבויים מקומיים 15 ימים)]
    F --> AI[עזרה: מודל מקומי או ספק מפורש]
    F --> O[תור התראות והדמיית משלוח]
```

`compose.development.yml` מרים חמישה שירותים: API, ממשק, גיבוי, תזכורות וניטור. רק Nginx וה־API נחשפים ב־localhost, ב־3001 ו־8001. ה־API אינו קורא `.env`; `APP_ENV=development` הוא תנאי עלייה ו־`DEMO_MODE=true` הוא opt-in לנתונים סינתטיים. SQLite משתמש ב־WAL, מפתחות זרים ו־transactions; פעולות קבלת אירוח מחזיקות נעילת כתיבה ומאמתות מחדש קיבולת ואישור מארח.

## מודל הנתונים

```mermaid
erDiagram
    INSTITUTIONS ||--o{ USERS : belongs_to
    USERS ||--o{ SESSIONS : owns
    USERS ||--o{ REQUESTS : guest_or_host
    REQUESTS ||--o{ FEEDBACK : receives
    USERS ||--o{ NOTIFICATIONS : receives
    NOTIFICATIONS ||--o{ OUTBOX : queues
    OUTBOX ||--o| DELIVERY_ATTEMPTS : tracks
    USERS ||--o{ TICKETS : creates
    USERS ||--o{ INVITATIONS : creates_or_uses
    USERS ||--o{ HIDDEN : hides_for_self
```

הקוד והסכמה ב־`backend/full_main.py`; פעולות הנמסרות למשתמש עוברות בדיקת זהות ותפקיד בשרת. המזהים לבעלות נגזרים מה־session. פירוט מסלולים נמצא ב־[FULL_BACKEND](backend/FULL_BACKEND.md) וב־Swagger המקומי.

## תהליך אורח ומארח

```mermaid
sequenceDiagram
    participant G as אורח
    participant API as API
    participant DB as SQLite
    participant H as מארח מאושר
    G->>API: יצירת בקשה מאומתת
    API->>DB: ולידציה ושמירה + התראה
    H->>API: בקשות המתאימות לעיר ולהעדפות
    API->>DB: בדיקת קיבולת וכשרות
    API-->>H: התאמות ללא פרטי קשר פרטיים
    H->>API: קבלת בקשה
    API->>DB: BEGIN IMMEDIATE, אימות מחדש ועדכון
    API-->>H: אישור + פרטי אורח מורשים
    G->>API: קריאת הבקשה העצמית
    API-->>G: סטטוס מאושר + פרטי המארח
```

```mermaid
stateDiagram-v2
    [*] --> open: אורח יוצר בקשה
    open --> accepted: מארח מאושר וקיבולת זמינה
    open --> cancelled: אורח מאשר ביטול
    accepted --> cancelled: אורח מאשר ביטול
    accepted --> open: מארח נחסם או נמחק
    cancelled --> [*]
```

הסתרה ודחייה של מארח אינן מבטלות בקשה לאחרים. תאריכי שישי מנורמלים לשבת הקרובה, כך ששתי בחירות לאותו סוף שבוע חולקות קיבולת. חגים מחושבים לפי לוח ישראל בספריית [pyluach](https://pyluach.readthedocs.io/en/latest/dates.html); אין חישוב זמני שקיעה או נסיעה.

## פרטיות ואבטחה בפיתוח

סיסמאות מטופלות בספריית Argon2 קיימת; session אקראי נשמר ב־cookie מסוג HttpOnly/SameSite=Lax ובמסד נשמר רק hash שלו. מנגנון כניסה מגביל ניסיונות. בקשות משנות נתונים בודקות Origin או כותרת לקוח מפורשת. הדפדפן אינו שומר tokens ב־localStorage. יצירת admin חסומה בהרשמה ציבורית. פרטי קשר מופיעים רק לאחר קבלה ולצדדים המורשים; תמונות נגישות לבעל הפרופיל בלבד, מאומתות ומוקטנות בשרת.

לוג API מכיל זמן, מזהה בקשה, מזהה משתמש, תבנית מסלול וסטטוס; אינו מכיל גוף, query, cookies או סודות. גישת מנהל למידע פרטי נרשמת ביומן ביקורת. ייצוא CSV מסונן ומוגן מפני נוסחאות. כותרות דפדפן מגבילות scripts למקור האתר, ו־Nginx אינו מדפיס כתובות הזמנה או unsubscribe בלוג גישה. Service Worker אינו שומר מידע פרטי במטמון.

## אינטגרציות וגבולות

`ai_service.py` כולל ספקים מסומנים במפורש; מסלול OpenAI מופעל רק בתצורה יזומה עם מפתח ומודל. אין שליחה אוטומטית של רשומות פרופיל למודל. `delivery_service.py` שומר ניסיונות משלוח, backoff ותזכורות; הדמיה נשארת מסומנת ולא נשלח מסר אמיתי. WhatsApp דורש opt-in ואישור טלפון, ואינו נעשה זמין באמצעות checkbox בלבד.

גיבוי יומי ושחזור נבדקים מקומית. גיבוי על אותו מחשב אינו התאוששות מאובדן המחשב. TLS, הצפנת אחסון, גיבוי מחוץ למחשב, התראות תפעוליות ויעד זמינות99% דורשים סביבת פריסה וראיות תפעוליות. הפעלת HTTP מקומית אינה עמידה בדרישת HTTPS של פריסה ציבורית.

## המסלול הקודם שנשמר

`docker-compose.yml`, `backend/main.py`, `backend/guests.py`, `frontend/index.html` ו־`guest.*` ממשיכים לתאר את סביבת התשתית/הרשמה המקורית ב־3000/8000. Google/Supabase שם דורשים TEST מאושר. המיגרציה הקודמת ב־`database/migrations/001_guest_registration.sql` אינה רצה אוטומטית; לא שונו מסד או הרשאות בענן. תרשימי המסמך מתארים את המימוש בפיתוח, ולא טוענים שהצוות אישר בדיעבד תרשימי UML או ספרינט.
