# בדיקות

## המערכת המלאה בפיתוח — 20.12.2026

הבדיקות החדשות מפעילות את `full_main:app`, מסד SQLite אמיתי ותהליכי דפדפן מול API אמיתי. [דוח האימות](docs/FULL_VALIDATION.md) כולל תוצאות, עומס, נגישות, מודל AI ומגבלות. בדיקות ספקים ו־Google מחליפות רק את הגבול החיצוני; אין לראות בהן הוכחה לשליחה או OAuth חיים.

```powershell
docker compose -f compose.development.yml -p anywhereil-full up -d --build --wait
docker compose -f compose.development.yml -p anywhereil-full exec -T fullbackend python -m unittest discover -v -p "test_*.py"
docker build -f tests/full-browser/Dockerfile -t anywhereil-full-browser .
docker run --rm --shm-size=1g --network anywhereil-full_default -e BASE_URL=http://fullfrontend anywhereil-full-browser
```

בדיקות השרת יוצרות מסדים זמניים. בדיקות הדפדפן והעומס יוצרות נתונים סינתטיים ייחודיים רק בסביבת פיתוח עם `DEMO_MODE=true`. אין להפעיל אותן על מסד של משתמשים אמיתיים. מסייע ה־AI בבדיקות חייב להיות מקומי, כדי שלא ליצור קריאות חיצוניות או בתשלום. לפירוט: [בדיקות דפדפן](tests/full-browser/TEST_CASES.md), [עומס/ניטור/ביטול sessions בין תהליכים](tests/quality/README.md).

הסעיפים הבאים מתעדים את הבדיקות של סביבת התשתית והרשמת Supabase הקודמת, שנשמרה ללא שינוי.

## עדכון הרשמת אורחים — משימה 261

20.12.2026: לאחר שילוב בדיקות התשתית וההרשמה עברו **28 בדיקות Python**. בנוסף עברו **14 בדיקות Playwright** מול Chrome מקומי בפרופיל נפרד, וגם מול Chromium בקונטיינר מבודד ללא רשת. בדיקות PostgreSQL 17 לסכמה, הרשאות ובידוד בעלות עברו עם fixtures סינתטיים. בדיקות אלה מכסות רכיבים שונים ואינן 42 בדיקות מערכת חיות.

גם [הרצת GitHub Actions של PR 10](https://github.com/HagaiGuedalia/AnywhereIL-Class_project/actions/runs/50635736360) עברה: `backend-tests` ב־26 שניות, `guest-schema` ב־16 שניות ו־`guest-browser` ב־45 שניות. זו ראיה ל־commit שנבדק באותה הרצה; שינויים נוספים מקבלים הרצת CI חדשה.

הוראות ותרחישים עם צעדים ותוצאות צפויות: [בדיקות דפדפן](tests/browser/TEST_CASES.md). בדיקות API: `backend/test_guests.py`. בדיקות מסד: `database/tests/guest_registration.sql`. ה־CI מריץ כעת שלושה jobs: שרת ו־smoke, סכמה מקומית ודפדפן עם API ואימות מדומים. יש לבדוק את תוצאת הרצת ה־PR הנוכחי בנפרד.

הרצה ללא סודות משורש הפרויקט:

```powershell
docker build -t anywhereil-api-tests ./backend
docker run --rm --network none anywhereil-api-tests python -m unittest discover -v -p "test_*.py"
docker build -t anywhereil-browser-tests -f tests/browser/Dockerfile .
docker run --rm --network none --shm-size=1g anywhereil-browser-tests
```

נדרשת עדיין בדיקת קבלה בסביבת Supabase TEST מאושרת עם Google אמיתי, רשימת מוסדות ונתוני דמה. אין לטעון ששמירה בענן או Google OAuth נבדקו באמצעות ה־mocks.

## הרצה מבודדת

בדיקות ה־API משתמשות ב־FastAPI TestClient וב־mock ל־Supabase. הן אינן מוסיפות נתונים לענן ואינן דורשות מפתחות.

מתיקייה ראשית של עותק הפרויקט:

```powershell
docker build -t anywhereil-tests ./backend
docker run --rm --network none anywhereil-tests python -m unittest discover -v -p "test_*.py"
```

בדיקות CI משתמשות באותה פקודת גילוי בדיקות דרך Docker Compose, עם קובץ הגדרות ריק בסביבת CI. אין להחליף או לרוקן `.env` מקומי.

## היקף

| תחום | הבדיקה |
| --- | --- |
| זמינות | health עובד ללא לקוח מסד |
| קריאה | תוצאה תקינה, רשימה ריקה, מיון יורד והגבלה ל־20 |
| הוספה | העברת payload, הערת ברירת מחדל, דחיית מבנה קלט לא תקין לפני פנייה למסד |
| כשל | שגיאות קריאה וכתיבה אינן חושפות diagnostics; הגדרות חסרות אינן יוצרות לקוח |
| CORS | preflight ממקור מקומי מותר; מקור אחר נדחה |
| ספירה | 0, 1, 25, ספירה חסרה ותקלה |

אין כאן הבטחה לחסימת שמות ריקים, הגבלת אורך או הרשאות משתמש: התנהגויות אלו טרם הוגדרו או מומשו. CORS אינו מנגנון הרשאות ל־API.

## תוצאה שנצפתה

20.12.2026: 14 בדיקות עברו ב־Docker עם `--network none`, ללא הגדרות Supabase, תוך mount לקריאה בלבד של קוד הבדיקות. התקבלה אזהרת deprecation מ־Starlette בנוגע ל־httpx; היא לא הכשילה את הבדיקות. תוצאת GitHub Actions של PR זה יש לבדוק בנפרד.

## בדיקות המוצר בהמשך

מסמך הקורס דורש 10 בדיקות system/integration, עם צעדים ותוצאה צפויה לכל צעד, pre/post conditions ונתוני דמה, קישור לסיפורי המשתמש ותיעוד הרצות. 14 בדיקות ה־API המבודדות אינן מחליפות דרישה זו ואינן הוכחת השלמת סיפור 217.

ל־217 כבר הוצעו ב־Wiki: יצירת פרופיל תקין, שדה חובה חסר, מוסד לא תקף או לא פעיל, פרופיל קיים, משתמש לא מאומת וכשל רשת/מסד. יש להמיר את ההצעות ל־Test Cases לאחר אישור החוזה, ולממש בדיקות דפדפן ובדיקות מסד בסביבת בדיקות ייעודית. אין להריץ בדיקות כתיבה על נתוני הצוות המשותפים.
