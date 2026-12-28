# חלוקת עבודה – Anywhere in Israel

עודכן: 27.12.2026

## עקרונות

- כל 55 סיפורי המשתמש מחולקים פעם אחת: 14 לטוביה, 14 לאיתן, 14 לעמיחי ו־13 לחגי.
- כל אחד אחראי על הקוד, הבדיקות והתיעוד של הסיפורים שלו.
- המערכת המלאה הקודמת שמורה בענף `reference/full-system` לשימוש כרפרנס בלבד. כל סיפור נבנה מחדש מול Supabase.
- שיוך קיים ב־Azure גובר על הטבלה עד שמתאמים אחרת.

## תחומים וסוקרים

| משתתף | תחום | סוקר |
| --- | --- | --- |
| טוביה ([tuviasu](https://github.com/tuviasu)) | שרת, זהות, מודל נתונים, הרשאות ופרטיות | איתן |
| איתן ([Eitan-Sheer](https://github.com/Eitan-Sheer)) | מסלול האורח, בקשות אירוח, מובייל ונגישות | עמיחי |
| עמיחי ([amichaimukades](https://github.com/amichaimukades)) | הצטרפות מארחים, התאמות וניהול אירוח | חגי |
| חגי ([HagaiGuedalia](https://github.com/HagaiGuedalia)) | ניהול, דוחות, מוסדות, התראות וביצועים | טוביה |

חגי, כראש הצוות, ממזג ל־main אחרי שהסוקר אישר. חגי מחזיק גם את פרויקט ה־Supabase ומגדיר בו את ההתחברות עם Google.

## חלוקה לפי סיפורים

### טוביה — tuviasu — 14 סיפורים

| סיפור | כותרת ב־Azure |
| --- | --- |
| [173](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/173) | Project setup |
| [178](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/178) | Backend server |
| [179](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/179) | Data model |
| [180](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/180) | Data API |
| [182](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/182) | Data permissions |
| [183](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/183) | Secure access to guest and host personal information |
| [209](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/209) | Build pipeline |
| [210](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/210) | Docker setup |
| [213](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/213) | Sign in and out |
| [214](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/214) | Role-based access |
| [217](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/217) | Guest sign-up |
| [219](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/219) | Delete account |
| [253](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/253) | Availability and backups |
| [255](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/255) | Privacy and personal data protection |

### איתן — Eitan-Sheer — 14 סיפורים

| סיפור | כותרת ב־Azure |
| --- | --- |
| [174](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/174) | Layout and navigation |
| [175](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/175) | Home page |
| [176](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/176) | Mobile experience |
| [194](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/194) | Submit hosting request |
| [195](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/195) | Meals and sleeping needs |
| [196](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/196) | Shabbat date picker |
| [197](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/197) | Multiple cities |
| [199](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/199) | Track my requests |
| [200](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/200) | Cancel request |
| [202](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/202) | Guest feedback |
| [215](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/215) | Profile photo |
| [218](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/218) | Edit guest profile |
| [242](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/242) | Contact support |
| [249](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/249) | Accessibility compliance |

### עמיחי — amichaimukades — 14 סיפורים

| סיפור | כותרת ב־Azure |
| --- | --- |
| [203](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/203) | Host feedback |
| [207](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/207) | End-to-end tests |
| [221](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/221) | Apply to host |
| [222](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/222) | Host profile |
| [223](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/223) | Host invitation link |
| [226](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/226) | View matching requests |
| [227](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/227) | Fit requests to my capacity |
| [228](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/228) | Hide request |
| [230](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/230) | Accept a guest |
| [231](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/231) | Hosting schedule |
| [233](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/233) | Hosts map |
| [236](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/236) | Manage hosts |
| [240](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/240) | Review applications |
| [254](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/254) | Logging and monitoring |

### חגי — HagaiGuedalia — 13 סיפורים

| סיפור | כותרת ב־Azure |
| --- | --- |
| [186](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/186) | Requests dashboard |
| [187](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/187) | Export to Excel |
| [189](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/189) | Usage statistics |
| [190](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/190) | Feedback review |
| [191](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/191) | Delivery tracking |
| [206](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/206) | Unit tests |
| [237](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/237) | Manage guests |
| [238](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/238) | Manage institutions |
| [243](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/243) | Handle support requests |
| [245](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/245) | Email notifications |
| [246](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/246) | WhatsApp notifications |
| [247](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/247) | Notification preferences |
| [252](https://dev.azure.com/hguedali/Anywhere_in_Israel/_workitems/edit/252) | Performance |

## נוהל עבודה

1. לפני שמתחילים: בודקים את קריטריוני הקבלה ואת Assigned To של הסיפור ב־Azure, ומסמנים את המשימה Active.
2. ענף נפרד לכל משימה: `feature/<TaskID>-<description>`.
3. כל commit כולל `AB#<TaskID>`. תיאור ה־PR כולל `Fixes AB#<TaskID>` ואת הבדיקות שבוצעו.
4. מיזוג רק אחרי approve של הסוקר ואחרי שבדיקת ה־CI `backend-tests` עברה. אין לאשר PR של עצמך.
5. שמות שדות, סטטוסים והרשאות משותפים מסכמים לפני המימוש: טוביה ואיתן על API הבקשות, איתן ועמיחי על צרכים וקיבולת, חגי וטוביה על הרשאות ניהול.
6. בסוף כל PR מעדכנים את `PROJECT_CONTEXT.md` אם משהו השתנה.
