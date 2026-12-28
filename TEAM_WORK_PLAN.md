# חלוקת עבודה – Anywhere in Israel

עודכן: 28.12.2026

## עקרונות

- כל 55 סיפורי המשתמש מחולקים פעם אחת: 14 לטוביה, 14 לאיתן, 14 לעמיחי ו־13 לחגי.
- כל מודול הדוק מרוכז אצל אדם אחד כדי למנוע תלויות מרובות בין חברי הצוות (פירוט ספרינטים ותרשימי PERT ב-[SPRINT_PLAN.md](SPRINT_PLAN.md)).
- כל אחד אחראי על הקוד, הבדיקות והתיעוד של הסיפורים שלו.
- המערכת המלאה הקודמת שמורה בענף `reference/full-system` לשימוש כרפרנס בלבד. כל סיפור נבנה מחדש מול Supabase.
- שיוך קיים ב־Azure גובר על הטבלה עד שמתאמים אחרת.

## תחומים וסוקרים

| משתתף | תחום | סוקר |
| --- | --- | --- |
| טוביה ([tuviasu](https://github.com/tuviasu)) | תשתית, שרת, זהות, מודל נתונים, הרשאות, אבטחה, לוגים וגיבויים | איתן |
| איתן ([Eitan-Sheer](https://github.com/Eitan-Sheer)) | שלד UI, מסלול בקשות אורח, פרופיל אורח, מובייל, נגישות וביצועים | עמיחי |
| עמיחי ([amichaimukades](https://github.com/amichaimukades)) | הצטרפות מארחים, התאמות, ניהול אירוח, מפה ומערכת המשובים (+ AI) | חגי |
| חגי ([HagaiGuedalia](https://github.com/HagaiGuedalia)) | אדמין, דוחות, מוסדות, תמיכה, התראות, יוניט ו-E2E | טוביה |

חגי, כראש הצוות, ממזג ל־main אחרי שהסוקר אישר. חגי מחזיק גם את פרויקט ה־Supabase ומגדיר בו את ההתחברות עם Google.

## חלוקה לפי סיפורים

### טוביה — tuviasu — 14 סיפורים

| סיפור | ספרינט | כותרת ב־Azure |
| --- | :---: | --- |
| [173](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/173) | Sprint1 | Project setup |
| [178](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/178) | Sprint1 | Backend server |
| [179](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/179) | Sprint1 | Data model |
| [209](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/209) | Sprint1 | Build pipeline |
| [210](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/210) | Sprint1 | Docker setup |
| [180](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/180) | Sprint2 | Data API |
| [182](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/182) | Sprint2 | Data permissions |
| [213](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/213) | Sprint2 | Sign in and out |
| [214](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/214) | Sprint2 | Role-based access |
| [217](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/217) | Sprint2 | Guest sign-up |
| [183](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/183) | Sprint3 | Secure access to guest and host personal information |
| [253](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/253) | Sprint3 | Availability and backups |
| [254](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/254) | Sprint3 | Logging and monitoring |
| [255](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/255) | Sprint3 | Privacy and personal data protection |

### איתן — Eitan-Sheer — 14 סיפורים

| סיפור | ספרינט | כותרת ב־Azure |
| --- | :---: | --- |
| [174](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/174) | Sprint1 | Layout and navigation |
| [175](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/175) | Sprint1 | Home page |
| [194](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/194) | Sprint1 | Submit hosting request |
| [195](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/195) | Sprint1 | Meals and sleeping needs |
| [196](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/196) | Sprint1 | Shabbat date picker |
| [197](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/197) | Sprint2 | Multiple cities |
| [199](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/199) | Sprint2 | Track my requests |
| [200](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/200) | Sprint2 | Cancel request |
| [215](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/215) | Sprint2 | Profile photo |
| [218](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/218) | Sprint2 | Edit guest profile |
| [176](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/176) | Sprint3 | Mobile experience |
| [219](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/219) | Sprint3 | Delete account |
| [249](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/249) | Sprint3 | Accessibility compliance |
| [252](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/252) | Sprint3 | Performance |

### עמיחי — amichaimukades — 14 סיפורים

| סיפור | ספרינט | כותרת ב־Azure |
| --- | :---: | --- |
| [221](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/221) | Sprint1 | Apply to host |
| [222](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/222) | Sprint1 | Host profile |
| [223](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/223) | Sprint1 | Host invitation link |
| [236](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/236) | Sprint1 | Manage hosts |
| [240](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/240) | Sprint1 | Review applications |
| [226](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/226) | Sprint2 | View matching requests |
| [227](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/227) | Sprint2 | Fit requests to my capacity |
| [228](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/228) | Sprint2 | Hide request |
| [230](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/230) | Sprint2 | Accept a guest |
| [231](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/231) | Sprint2 | Hosting schedule |
| [190](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/190) | Sprint3 | Feedback review |
| [202](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/202) | Sprint3 | Guest feedback |
| [203](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/203) | Sprint3 | Host feedback |
| [233](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/233) | Sprint3 | Hosts map |

### חגי — HagaiGuedalia — 13 סיפורים

| סיפור | ספרינט | כותרת ב־Azure |
| --- | :---: | --- |
| [206](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/206) | Sprint1 | Unit tests |
| [238](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/238) | Sprint1 | Manage institutions |
| [242](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/242) | Sprint1 | Contact support |
| [243](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/243) | Sprint1 | Handle support requests |
| [186](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/186) | Sprint2 | Requests dashboard |
| [245](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/245) | Sprint2 | Email notifications |
| [246](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/246) | Sprint2 | WhatsApp notifications |
| [247](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/247) | Sprint2 | Notification preferences |
| [187](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/187) | Sprint3 | Export to Excel |
| [189](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/189) | Sprint3 | Usage statistics |
| [191](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/191) | Sprint3 | Delivery tracking |
| [207](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/207) | Sprint3 | End-to-end tests |
| [237](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/237) | Sprint3 | Manage guests |

## נוהל עבודה

1. לפני שמתחילים: בודקים את קריטריוני הקבלה ואת Assigned To של הסיפור ב־Azure, ומסמנים את המשימה Active.
2. ענף נפרד לכל משימה: `feature/<TaskID>-<description>`.
3. כל commit כולל `AB#<TaskID>`. תיאור ה־PR כולל `Fixes AB#<TaskID>` ואת הבדיקות שבוצעו.
4. מיזוג רק אחרי approve של הסוקר ואחרי שבדיקת ה־CI `backend-tests` עברה. אין לאשר PR של עצמך.
5. שמות שדות, סטטוסים והרשאות משותפים מסכמים לפני המימוש: טוביה עם הצוות על `database/001_core_tables.sql`, איתן ועמיחי על `request_group_id` וצרכי אירוח, חגי עם איתן/עמיחי על טריגרי התראות.
6. בסוף כל PR מעדכנים את `PROJECT_CONTEXT.md` אם משהו השתנה.
