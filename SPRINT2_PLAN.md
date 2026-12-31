# תוכנית Sprint 2 – Anywhere in Israel

עודכן: 31.12.2026 · תאריכי הספרינט: 04.01.2027 – 10.01.2027 · **הצעה לאישור הצוות**

המסמך ממשיך את [SPRINT_PLAN.md](SPRINT_PLAN.md). אותם 19 סיפורים שתוכננו ל-Sprint 2 נשארים בו. מה שמשתנה הוא החלוקה בין חברי הצוות, כדי שסיפורים תלויים יהיו אצל אותו אדם, ולפי העומס ב-Sprint 1 ומה שכבר קיים בקוד.

**מטרת הספרינט:** אורח נכנס עם Google, נרשם ומבקש אירוח. מארח רואה בקשות מתאימות ומאשר אורח. האורח רואה את פרטי המארח, ושניהם מקבלים הודעה.

---

## 1. החלוקה

| מי | רצף העבודה | סיפורים (SP) | Sprint 2 | תוכנן ב-Sprint 1 | מצטבר |
| --- | --- | --- | :---: | :---: | :---: |
| **טוביה** | כניסה והרשאות | `#213` Sign in and out (8) · `#214` Role-based access (3) · `#182` Data permissions (5) | **16** | 23 | 39 |
| **איתן** | הבקשה, מהשליחה ועד האירוח | `#197` Multiple cities (5) · `#230` Accept a guest (5) · `#199` Track my requests (5) · `#200` Cancel request (3) · `#231` Hosting schedule (5) | **23** | 19 | 42 |
| **עמיחי** | בקשות מתאימות למארח | `#226` View matching requests + AI (5) · `#227` Fit to capacity (3) · `#228` Hide request (2) · `#180` Data API (5) | **15** | 25 | 40 |
| **חגי** | פרופיל אורח, התראות | `#217` Guest sign-up (5) · `#218` Edit guest profile (3) · `#215` Profile photo (3) · `#245` Email notifications (5) · `#246` WhatsApp notifications (8) · `#247` Notification preferences (3) · `#186` Requests dashboard (5) | **32** | 12 | 44 |
| **סה"כ** | | **19 סיפורים** | **86** | **79** | **165** |

**העיקרון:** סיפורים שתלויים זה בזה נמצאים אצל אותו אדם, ואחרי שני ספרינטים כל אחד מגיע ל-39–44 SP. כל הנקודות הושוו ל-Azure ב-31.12.2026.

המסמך כולל רק סיפורים ומשימות של Sprint 2. העמודה "תוכנן ב-Sprint 1" משמשת רק לחישוב האיזון.

### שישה סיפורים מחליפים בעלים

| סיפור | מעבר | למה |
| --- | --- | --- |
| `#230` Accept a guest, `#231` Hosting schedule | מעמיחי לאיתן | מעקב, ביטול ולוח אירוחים תלויים באישור. איתן גם כתב את `requests_router.py` |
| `#217` Guest sign-up | מטוביה לחגי | הרשמה, עריכת פרופיל ותמונה הן רצף אחד, ותלויות ברשימת המוסדות של חגי. קוד קודם של טוביה נמצא ב-`reference/full-system` |
| `#218` Edit guest profile, `#215` Profile photo | מאיתן לחגי | ממשיכים את `#217` |
| `#180` Data API | מטוביה לעמיחי | לא תלוי בסיפור אחר. עמיחי כתב את רוב ה-API של המארחים |

### צפי ל-Sprint 3

מוצע להעביר רק את `#189` (5) מחגי לעמיחי. `#191` ו-`#237` נשארים אצל חגי, כי הם ממשיכים את ההתראות ואת פרופיל האורח. מחליטים על זה בתכנון Sprint 3.

| | טוביה | איתן | עמיחי | חגי | סה"כ |
| --- | :---: | :---: | :---: | :---: | :---: |
| Sprint 3 | 16 | 13 | 18 | 18 | 65 |
| כל הפרויקט | 55 | 55 | 58 | 62 | 230 |

הסכום כולל את `#183`, שקיבל ב-31.12.2026 אומדן של 5 SP.

---

## 2. פירוק למשימות

שמות המשימות באנגלית, כמו ב-Azure. כל המשימות פתוחות ב-Azure תחת הסיפורים שלהן. מספר המשימה הוא המספר לענף ול-commits.

### טוביה

| סיפור | מספר משימה | משימה |
| --- | :---: | --- |
| `#213` | 294 | Add Google sign-in and sign-out through Supabase Auth to the site |
| `#213` | 297 | Replace the development identity in `get_current_user()` with verified Supabase tokens |
| `#213` | 296 | Return to the previous page after sign-in, with tests |
| `#214` | 295 | Load the signed-in user's real role into the menus |
| `#214` | 298 | Redirect unauthorized pages to the right place, with tests |
| `#182` | 299 | Check every endpoint by role and close permission gaps |
| `#182` | 300 | Test that users cannot read others' data and that admin actions are admin-only |

### איתן

| סיפור | מספר משימה | משימה |
| --- | :---: | --- |
| `#197` | 302 | Allow choosing several cities in the request form |
| `#197` | 301 | Show all requested cities and test that one acceptance closes the others |
| `#230` | 303 | Implement atomic accept with capacity check |
| `#230` | 304 | Add accept button and mark the request as taken |
| `#199` | 305 | Extend the requests API with host contact details after acceptance only |
| `#199` | 306 | Build the "my requests" screen with statuses |
| `#200` | 308 | Implement cancel request API that frees the host |
| `#200` | 307 | Add cancel button with confirmation |
| `#231` | 309 | Implement hosting schedule API for upcoming and past hostings |
| `#231` | 310 | Build the hosting schedule screen |

### עמיחי

| סיפור | מספר משימה | משימה |
| --- | :---: | --- |
| `#226` | 311 | Implement matching requests API by host city, sorted by date |
| `#226` | 312 | Build the matching requests screen |
| `#226` | 313 | Add AI match explanation with a fixed fallback |
| `#227` | 315 | Filter requests by hosting capacity and kashrut level, with tests |
| `#228` | 314 | Implement hiding a request for one host, API and button |
| `#180` | 316 | Map create, read, update and delete per entity and complete what is missing |
| `#180` | 317 | Unify API error messages, with tests |

### חגי

| סיפור | מספר משימה | משימה |
| --- | :---: | --- |
| `#217` | 257 | Define guest sign-up flow and UML diagrams |
| `#217` | 259 | Implement guest registration API and validation |
| `#217` | 260 | Implement guest sign-up screen and integration |
| `#217` | 261 | Test guest registration and document CI evidence |
| `#218` | 320 | Implement guest profile read and update API |
| `#218` | 321 | Build guest profile edit screen with a message next to each field |
| `#215` | 322 | Implement private photo upload and removal with resizing |
| `#215` | 323 | Add photo upload and removal to the profile screen |
| `#245` | 324 | Implement email sending service with failure log and retry |
| `#245` | 325 | Send emails when a request is submitted or changes status, and on new matching requests |
| `#245` | 326 | Send the Thursday reminder to guests and hosts |
| `#246` | 327 | Set up WhatsApp Business account and submit message templates for approval |
| `#246` | 328 | Send WhatsApp messages to opted-in users, with email fallback |
| `#246` | 329 | Log failed WhatsApp sends and add tests |
| `#247` | 330 | Store notification preferences with defaults and API |
| `#247` | 331 | Build preferences screen and unsubscribe link |
| `#186` | 332 | Implement admin requests API with status, city and date filters |
| `#186` | 333 | Build requests dashboard with a details view |

משימות `#217` התחילו במערכת הקודמת. ב-257 יש טיוטה ב-Wiki (`UML sprint planning`) שמחכה לאישור הצוות. 259 ו-260 נפתחו מחדש, כי הקוד שלהן קיים רק ב-`reference/full-system` וצריך לבנות אותו מול Supabase. 259 כוללת גם את ה-API של רשימת המוסדות.

---

## 3. מה כבר קיים בקוד

| סיפור | כבר קיים | מה נשאר |
| --- | --- | --- |
| `#213` | `backend/host_admin.py` מאמת token של Supabase עבור מנהל, כבוי כברירת מחדל. הזהות מרוכזת ב-`get_current_user()` | כניסה ויציאה במסך, אימות לכל המשתמשים |
| `#214` | `require_role()` בשרת, ותפריטים לפי תפקיד ב-`layout.js` | תפקיד אמיתי מ-`user_roles`, והפניה |
| `#182` | הרשאות קריאה (RLS) לטבלאות ב-`database/` | בדיקת ה-API, כי השרת עוקף את ה-RLS |
| `#217`, `#218`, `#215` | טבלאות `guest_profiles` ו-`institutions`, ושדה לתמונה. קוד הרשמה קודם בענף הרפרנס | API ומסכים מול Supabase |
| `#197` | השרת והטבלה מקבלים כמה ערים. לבקשה סטטוס אחד, ולכן אישור סוגר את כל הערים | בחירת כמה ערים בטופס |
| `#199`, `#200` | `GET /requests` מחזיר לאורח את הבקשות שלו | מסך, פרטי מארח, ביטול |
| `#226`–`#228` | `GET /requests` מחזיר למארח את **כל** הבקשות הפתוחות. טבלאות `matches` ו-`hidden_requests` | סינון, מיון, הסתרה, הסבר AI, מסך |
| `#230` | בדיקות במסד: מארח מאושר, עיר מתאימה, אורח אחד לתאריך | אישור אטומי עם בדיקת קיבולת, מסך |
| `#231`, `#186` | טבלת `requests`, ומקום למסכים בתפריט | API ומסכים |
| `#180` | API לבקשות אירוח, למארחים, לבקשות הצטרפות ולהזמנות | השלמת החסר לכל ישות |
| `#245`–`#247` | הודעה בתוך האתר על החלטה בבקשת מארח | שליחה, יומן, תזכורת, העדפות |

---

## 4. תלויות

```mermaid
flowchart LR
    subgraph H0["לפני הספרינט - חגי"]
        SB["Supabase: migrations + Google OAuth"]
    end

    subgraph T["טוביה - 16 SP"]
        S213["#213 Sign in and out"] --> S214["#214 Role-based access"] --> S182["#182 Data permissions"]
    end

    subgraph A["עמיחי - 15 SP"]
        S226["#226 Matching + AI"] --> S227["#227 Capacity"]
        S226 --> S228["#228 Hide request"]
        S180["#180 Data API"]
    end

    subgraph E["איתן - 23 SP"]
        S230["#230 Accept a guest"] --> S199["#199 Track my requests"] --> S200["#200 Cancel request"]
        S230 --> S231["#231 Hosting schedule"]
        S230 --> S200
        S197["#197 Multiple cities"] --> S199
    end

    subgraph H["חגי - 32 SP"]
        S217["#217 Guest sign-up"] --> S218["#218 Edit guest profile"] --> S215["#215 Profile photo"]
        S245["#245 Email"] --> S246["#246 WhatsApp"] --> S247["#247 Preferences"]
        S186["#186 Dashboard"]
    end

    SB -.-> S213
    S213 -. "משתמש מחובר" .-> S217
    S226 -. "מסך הבקשות" .-> S230
    S227 -. "כללי ההתאמה" .-> S245
    S230 -. "סטטוס accepted" .-> S245
    S200 -. "סטטוס cancelled" .-> S245
```

חץ מלא: אותו אדם ממשיך ברצף. חץ מקווקו: תלות באדם אחר.

### במי תלוי כל סיפור

| סיפור | אחראי | צריך קודם את | אצל מי |
| --- | --- | --- | --- |
| `#213` Sign in and out | טוביה | הגדרת Supabase ו-Google | **חגי** |
| `#214` Role-based access | טוביה | `#213` | טוביה |
| `#182` Data permissions | טוביה | `#214` | טוביה |
| `#197` Multiple cities | איתן | – | – |
| `#230` Accept a guest | איתן | `#226` | **עמיחי** |
| `#199` Track my requests | איתן | `#197`, `#230` | איתן |
| `#200` Cancel request | איתן | `#199`, `#230` | איתן |
| `#231` Hosting schedule | איתן | `#230` | איתן |
| `#226` View matching requests | עמיחי | – | – |
| `#227` Fit to capacity | עמיחי | `#226` | עמיחי |
| `#228` Hide request | עמיחי | `#226` | עמיחי |
| `#180` Data API | עמיחי | – | – |
| `#217` Guest sign-up | חגי | `#213` | **טוביה** |
| `#218` Edit guest profile | חגי | `#217` | חגי |
| `#215` Profile photo | חגי | `#218` | חגי |
| `#245` Email notifications | חגי | `#227`, `#230`, `#200` | **עמיחי** (`#227`), **איתן** (`#230`, `#200`) |
| `#246` WhatsApp notifications | חגי | `#245`, ואישור חיצוני לתבניות | חגי |
| `#247` Notification preferences | חגי | `#246` | חגי |
| `#186` Requests dashboard | חגי | – | – |

### תלויות בין אנשים

**מתוך 18 תלויות בין סיפורים, 13 נמצאות אצל אותו אדם.** נשארו חמש, ולכולן יש דרך להתחיל בלי לחכות:

| מי מחכה | למי | איך לא נתקעים |
| --- | --- | --- |
| איתן, `#230` | עמיחי, `#226` | המסך של `#226` מוכן עד 05.01. איתן בונה קודם את ה-API של האישור, ומוסיף את הכפתור ב-06.01 |
| חגי, `#245` | עמיחי, `#227` | המייל על בקשה מתאימה חדשה משתמש בפונקציית הסינון של `#227`. חגי עושה אותו אחרון ב-`#245` |
| חגי, `#217` | טוביה, `#213` | עובדים עם `dev_applicant`, שכבר קיים ב-`backend/auth.py`, ומחברים כניסה אמיתית בסוף |
| חגי, `#245` | איתן, `#230` | המייל נשלח לפי שינוי הסטטוס בטבלת `requests`. הסטטוס כבר קיים, ואיתן לא קורא לקוד של חגי |
| חגי, `#245` | איתן, `#200` | אותו פתרון, עם הסטטוס `cancelled` |

**למה לא אפס?** יותר מדי סיפורים קשורים זה לזה. כדי להוריד את התלויות לשלוש ולשמור על האיזון, צריך לרכז אצל חגי את ההתאמות, האישור, המעקב והביטול, ולהעביר קוד ממי שכתב אותו.

מי שמוסיף migration מתאם את המספר עם טוביה. המספר הפנוי הבא הוא 009.

---

## 5. סדר העבודה

**לפני 04.01**
- **חגי:** הרצת ה-migrations ב-Supabase (כולל 007 ו-008), הגדרת Google, והגשת הבקשה ל-WhatsApp. אישור התבניות תלוי בגורם חיצוני.
- **כולם:** אישור החלוקה, ובדיקת המשימות ב-Azure.

| ימים | טוביה | איתן | עמיחי | חגי |
| --- | --- | --- | --- | --- |
| 04–05.01 | `#213` | `#197`, ה-API של `#230` | `#226`, `#227` | `#217`, `#245` |
| 06–07.01 | `#214` | כפתור `#230`, `#199` | `#228`, `#180` | `#218`, `#246`, `#186` |
| 08–09.01 | `#182` | `#200`, `#231` | `#180`, עזרה בחיבורים | `#247`, `#215`, חיבור `#217` לכניסה אמיתית |
| 10.01 | בדיקת המסלול המלא יחד, תיקונים, Review ו-Retrospective | | | |

**סוקרים**, כמו ב-[TEAM_WORK_PLAN.md](TEAM_WORK_PLAN.md): איתן סוקר את טוביה, עמיחי את איתן, חגי את עמיחי, וטוביה את חגי. אם PR מחכה יותר מיום, כל חבר צוות אחר יכול לסקור.

---

## 6. AI בספרינט

`#226` ו-`#227` (עמיחי): הסבר קצר למארח למה הבקשה מתאימה לו. הסינון עצמו נעשה לפי כללים קבועים ולא לפי AI. אם שירות ה-AI לא זמין, מוצג הסבר קבוע מראש, כמו ב-`POST /ai/draft-bio`.

---

## 7. מתי הספרינט הסתיים

- המסלול שבמטרת הספרינט עובד מקצה לקצה עם משתמשים אמיתיים בסביבת בדיקה.
- כל סיפור עומד בקריטריוני הקבלה ב-Azure, עם בדיקות ו-CI ירוק.
- `DEV_AUTH_MODE` כבוי מחוץ לפיתוח מקומי.
- לכל משימה יש ענף משלה, `AB#<TaskID>` ב-commits ו-`Fixes AB#<TaskID>` ב-PR.
- כל משימה שהסתיימה סגורה ב-Azure עם השעות בפועל, והסיפור שלה מעודכן.
- השאילתות `sprint2UserStory` ו-`sprint2Tasks`, Release ודף Wiki "מסקנות הספרינט" מוכנים.

---

## 8. להחלטת הצוות

1. האם החלוקה מקובלת, כולל ששת הסיפורים שמחליפים בעלים?
2. מי Scrum Master ומי Product Owner ב-Sprint 2?
3. `#245` דורש מייל לאורח כשבקשה **נדחית**, אבל מארח יכול רק להסתיר בקשה, והאורח לא אמור לדעת על כך. מתי נחשבת בקשה לדחויה?
