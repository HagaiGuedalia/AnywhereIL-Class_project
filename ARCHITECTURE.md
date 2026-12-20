# ארכיטקטורה נוכחית

תאריך בדיקה: 20.12.2026. תיאור הקוד הקיים, ללא הנחה שהצעות התכנון כבר מומשו.

```mermaid
flowchart LR
    Browser[דפדפן: HTML ו-JavaScript] -->|HTTP localhost:3000| Nginx[Nginx: קבצים סטטיים]
    Browser -->|HTTP localhost:8000| API[FastAPI]
    API -->|Supabase SDK: HTTPS| DB[Supabase: infra_checks]
```

- `frontend/index.html`: ממשק עברי RTL, קריאה, הוספה וספירת בדיקות תשתית. כפתור האורח מוביל ל־`guest.html`; כפתור המארח עדיין placeholder.
- `backend/main.py`: `/health`, קריאה והוספה ב־`/checks`, וספירה מדויקת ב־`/checks/count`. הרשימה מוגבלת ל־20; הספירה נעשית בשרת המסד ללא טעינת הרשומות.
- `docker-compose.yml`: שני שירותים; הפורטים מפורסמים ב־localhost בלבד. כתובת ה־API מוגדרת כיום בקוד הדפדפן למחשב המקומי.
- מפתח השרת של Supabase נמצא בשרת בלבד. מסלולי התשתית המקוריים אינם מאומתים, ולכן הפרויקט נשאר ב־localhost. מסלולי האורחים החדשים נפרדים, מאמתים bearer דרך Supabase Auth ומשתמשים רק בזהות שחזרה מהאימות.
- בדיקות Python מחליפות את לקוח המסד ב־mock. CI בונה images, מריץ בדיקות ומוודא זמינות בסיסית. אין בכך הוכחה לשמירה או לקריאה מהענן.
- `demo_app` הוא אב טיפוס לעיון. אין להעתיק אותו כבסיס המימוש מחדש.

## גבולות ההמשך

מימוש TEST של הרשמת אורחים: `backend/guests.py` מגדיר מוסדות פעילים עם pagination, בדיקת פרופיל עצמי ויצירת פרופיל ללא בחירת מזהה משתמש מצד הלקוח. `guest.html` ו־`guest.js` מגדירים טופס RTL וזרימת Google באמצעות SDK רשמי עם PKCE. הדפדפן מקבל רק מפתח publishable שהוגדר במפורש; בהיעדרו ההרשמה אינה זמינה. הסכמה ב־`database/migrations/001_guest_registration.sql` מגבילה קריאה פרטית לפי בעלות ומונעת פרופיל כפול ומוסד לא פעיל. לא בוצעה הרצה בענן או הפעלת ספק OAuth.

ב־20.12.2026 המשתמש אישר למימוש TEST: שם, טלפון ומוסד חובה; יתר שדות הפרופיל אופציונליים; תמונה נדחתה. פירוט: [חוזה API](backend/GUEST_API.md), [מסד](database/GUEST_SCHEMA.md), [מסך](frontend/GUEST_SCREEN.md).

סיפור 217 דורש אימות שדות חובה ובחירת מוסד. קוד הבדיקות אינו תחליף ל־Google OAuth חי, לסביבת Supabase TEST עם migration מאושר ולרשימת מוסדות שהצוות מנהל. אין להוסיף פרופילים פרטיים למסלול התשתית הלא מאומת.

מקור תכנון: [UML sprint planning](https://dev.azure.com/hguedali/Anywhere_in_Israel/_wiki/wikis/Anywhere_in_Israel.wiki/10/UML-sprint-planning).
