# חלוקת עבודה לצוות Anywhere in Israel

תאריך: 20.12.2026. תוכנית אחריות להשלמה, סקירה וקבלה, שהוכנה לבקשת טוביה. בסבב המימוש החדש נכתב קוד רוחבי בסיוע סוכני Codex; אחריות עתידית בטבלה אינה ייחוס של כתיבת הקוד לאחרים. ארבעת החשבונות אומתו ברשימת התורמים ב־GitHub. זו אינה תיעוד של הסכמה או ישיבת צוות שכבר התקיימה. שיוכים קיימים ב־Azure לא שונו.

## עקרון השוויון

כל 55 סיפורי המשתמש שנמצאו בייצוא המלא משויכים כאן פעם אחת בלבד: 14 לטוביה, 14 לאיתן, 14 לעמיחי ו־13 לחגי. התוכנית מחלקת אחריות על תחומי מוצר שלמים, עם קוד, בדיקות ותיעוד לכל משתתף. פער של סיפור אחד אינו מדד לפער מאמץ; התראות, הרשאות והתאמות עשויות להיות כבדות ממסך פשוט.

לכן עובדים בשני מדדים: כיסוי מלא של רשימת הסיפורים, וקיבולת שווה לכל מקטע עבודה. ברירת מחדל תכנונית למקטע הקרוב היא **8 שעות לכל אדם**, ורק אם זמינות הצוות מאפשרת זאת: 4 למימוש או השלמה, 2 לבדיקות, שעה לסקירה ושעה לתכנון/תיעוד. אלה אומדני תכנון בלבד, לא שעות שבוצעו ולא הבטחה אישית של חבר צוות. בישיבת התכנון כל אחד מאשר זמינות, מפרקים סיפורים גדולים ומחליפים חבילות כך שאף אחד לא חורג מהקיבולת שאישר. אין להמציא Story Points בשם הצוות.

עבודה שכבר קיימת אינה נכתבת מחדש כדי ליצור מראית עין של שוויון. טוביה קידם את תשתיות ה־CI והרשמת האורחים בסיוע Codex; יתר הסיפורים המשויכים אליו כאן הם אחריות להמשך ולהשלמת קבלה, לא בקשה לייחס את הקוד הקיים לאחרים. גם מספר commits אינו מדד לאיכות, לשעות או לקושי.

## תחומים ותוצרים

| משתתף | אחריות מרכזית | תוצר שהאחריות כוללת | סוקר עמית מוצע |
| --- | --- | --- | --- |
| טוביה / [tuviasu](https://github.com/tuviasu) | שרת, זהות, מודל נתונים, הרשאות ופרטיות | API מאומת, מיגרציות ובדיקות הרשאות; השלמת הרשמת אורחים ובדיקת הסביבה | איתן |
| איתן / [Eitan-Sheer](https://github.com/Eitan-Sheer) | מסלול האורח, בקשות אירוח, מובייל ונגישות | מימוש מקצה לקצה של מסכי האורח וה־API הנדרש להם, ולידציה ובדיקות דפדפן | עמיחי |
| עמיחי / [amichaimukades](https://github.com/amichaimukades) | הצטרפות מארחים, התאמות וניהול אירוח | מסכי/API מארחים, כללי קיבולת וסטטוסים, בדיקות לוגיקה ותצפיתיות | חגי |
| חגי / [HagaiGuedalia](https://github.com/HagaiGuedalia) | ניהול, דוחות, מוסדות, התראות וביצועים | מסכי/API מנהל, ניהול מוסדות, ספקי התראות מאושרים ובדיקות ביצועים | טוביה |

חגי הוא בעל המאגר שאומת ב־GitHub, ולכן פעולות בעלים כגון Branch Protection ותצורת גישה למאגר תלויות בו. לא מניחים שיש לו בעלות גם ב־Supabase או ב־Google; את הגדרות הסביבה מבצע בעל ההרשאה המתאים. זמן ניהול וסקירה נספר בתוך הקיבולת, ובמקרה של עומס מחליפים סיפור מימוש עם חבר אחר. ראש הצוות נדרש לאשר מיזוג בהתאם לנוהל; אין לאשר PR בשם אדם אחר או לאשר סקירה עצמית.

## חלוקה מלאה לפי סיפורים

הכותרות והמזהים הגיעו מה־Backlog; החלוקה אינה משנה קריטריוני קבלה. בסבב החדש נקראו ויוצאו קריטריוני כל 55 הסיפורים ל־[קובץ הדרישות](https://github.com/HagaiGuedalia/AnywhereIL-Class_project/blob/reference/full-system/docs/STORY_ACCEPTANCE_CRITERIA.json), ונוסף [מיפוי קוד ובדיקות](https://github.com/HagaiGuedalia/AnywhereIL-Class_project/blob/reference/full-system/docs/FULL_STORY_AUDIT.md). המשתמש התיר מימוש מקומי לפי הנחות הפיכות ומתועדות; קבלה עסקית וסביבת ענן עדיין נבדקות בנפרד. שיוך קיים ומוסכם ב־Azure גובר על ההצעה שבטבלה עד לתיאום מפורש. בפרט: 217 ו־257–261 נשארו משויכים לטוביה בעת הבדיקה.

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

## המקטע הקרוב — קיבולת זהה, עבודה שאפשר לבדוק

| אדם | חבילת העבודה הראשונה | תנאי התחלה ותלות | תוצאת קבלה |
| --- | --- | --- | --- |
| טוביה | להשלים ולידציה של 213/217 בסביבת TEST, ולרכז חוזה זהות ופרטיות לשאר המסלולים | בעל סביבה מספק OAuth ומיגרציה מאושרת; עד אז סקירת אבטחה ובדיקות מבודדות | ראיות התחברות אמיתית, שמירה, מניעת כפילות ובעלות; ללא הדפסת סודות |
| איתן | להגדיר עם הצוות את חוזה 194–197 ולבנות מסלול בקשת אירוח בענף נפרד | שדות תאריך/ערים/צרכים ומעברי מסך מוסכמים; API זהות משותף | תרחיש בקשה תקינה, שגיאות שדות ואי־זמינות בבדיקות דמה; אין כתיבה בענן בלי אישור |
| עמיחי | להגדיר את מסלול 221/222 ואת כללי 226/227 ולממש יחידה עצמאית עם fixtures | קריטריוני הצטרפות וקיבולת מוסכמים, וחוזה בקשת אירוח מתואם עם איתן | מסך/לוגיקה שניתנים לבדיקה ללא תלות בנתונים אמיתיים; ללא כללי התאמה מומצאים |
| חגי | להסדיר ניהול מוסדות 238 ותכנון ביקורת מנהל, ולהשלים הגנת main כבעל המאגר | הרשאות מנהל מוסכמות וסביבת TEST; פעולות הרשאה דורשות טיפול בעל ההרשאה | מוסד פעיל/לא פעיל נבדק, ללא גישה אנונימית לניהול; בדיקות נדרשות לפני מיזוג |

אלו חבילות פתיחה לתכנון, ולא טענה שניתן לסיים את כל המימוש המלא ב־8 שעות. לכל חבילה יש לקחת רק תת־משימות שיכולות להיכנס לקיבולת. התלויות מסודרות כך שאפשר לעבוד במקביל עם fixtures וחוזים מוסכמים, בלי להמתין לקוד סופי של אדם אחר.

## תיאום שמונע דריסות

1. כל אחד בודק את קריטריוני הסיפור ואת Assigned To לפני תחילת עבודה. אין לפתוח משימה כפולה או לשנות שיוך קיים ללא תיאום.
2. בחוזים משותפים מסכימים על שמות שדות, סטטוסים, שגיאות והרשאות לפני מימוש. טוביה ואיתן מסכמים API בקשות; איתן ועמיחי מסכמים צרכים וקיבולת; חגי וטוביה מסכמים הרשאות ניהול ומוסדות.
3. ענף נפרד לכל משימה: `feature/<TaskID>-<description>`. כל commit כולל `AB#TaskID`; PR כולל קישורי משימות, בדיקות ומגבלות. הסוקר בודק בפועל לפני אישור.
4. לכל אדם קוד, בדיקות ותיעוד בתחום שלו. אין להפוך אדם אחד לאחראי לכל הבדיקות או לכל התיעוד של הצוות. גם 206/207 הן תשתיות/איכות רוחביות באחריות בעל התחום, ולא פטור לאחרים מבדיקות.
5. בסיום המקטע משווים עומס צפוי מול עבודה בפועל, מעדכנים אומדנים בתיאום ומעבירים תת־משימות עתידיות בעת הצורך. שעות בפועל נרשמות רק אחרי ביצוע.
6. סטטוס סגור מחייב קבלה לפי ה־Definition of Done. mock, commit או PR פתוח אינם קבלה מלאה. את שמות הסוקרים, המבצעים והאחראים מתעדים בתפקיד הנכון.

## אחריות להשלמת הפרויקט כולו

היעד הוא השלמת כל הפרויקט, ולא רק מקטע מה־Backlog. התוכנית מכסה את כל 55 הסיפורים שנמצאו, וכל משתתף אחראי להביא את הסיפורים בתחום שלו עד למימוש, בדיקות וקבלה לפי Definition of Done. החלוקה לספרינטים ולגרסאות ביניים אינה מבטלת תכולה: למשל, תמונת פרופיל שנדחתה מגרסת ההרשמה הראשונית עדיין מופיעה כסיפור 215 באחריות איתן. יש להשלים גם אינטגרציה בין התחומים, בדיקות חיות, תיעוד והוראות שימוש. שינוי תכולה מחייב החלטה מתועדת. [תמונת ה־Backlog](https://github.com/HagaiGuedalia/AnywhereIL-Class_project/blob/reference/full-system/docs/BACKLOG_SNAPSHOT.md) ו־[דוח ההתקדמות](https://github.com/HagaiGuedalia/AnywhereIL-Class_project/blob/reference/full-system/PROGRESS_REPORT.md) מתעדים את הראיות הקיימות, ואינם טענה שהפרויקט כבר הושלם.
