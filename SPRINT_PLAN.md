# תוכנית חלוקה ל-3 ספרינטים + תרשים תלויות (PERT) – Anywhere in Israel

עודכן: 28.12.2026 (מסונכרן 100% עם Azure DevOps)

מסמך זה מארגן את **כל 55 סיפורי המשתמש** ל-3 ספרינטים (`Sprint1`, `Sprint2`, `Sprint3`) בארכיטקטורת **מינימום תלויות בין אנשים** — כל מודול הדוק מרוכז אצל **בן אדם אחד בלבד** (ובנקודות מפגש — לכל היותר 2 אנשים, בלי התנגשויות של 3–4 אנשים), כולל תרשימי **PERT / Dependency Graph** שמראים לכל חבר צוות בדיוק עם מה הוא מתחיל ביום 1 ועל מה (אם בכלל) הוא ממתין.

---

## 1. סיכום החלוקה ואיזון Story Points (אמיתי מ-Azure DevOps)

| ספרינט | תאריכים | טוביה (`tuviasu`) | איתן (`Eitan-Sheer`) | עמיחי (`amichaimukades`) | חגי (`HagaiGuedalia`) | סה"כ ספרינט |
| --- | --- | :---: | :---: | :---: | :---: | :---: |
| **`Sprint1`** | 28.12.2026 – 03.01.2027 | 5 סיפורים (**23 SP**)* | 5 סיפורים (**19 SP**) | 5 סיפורים (**25 SP**) | 4 סיפורים (**12 SP**)** | **19 סיפורים (79 SP)** |
| **`Sprint2`** | 04.01.2027 – 10.01.2027 | 5 סיפורים (**26 SP**) | 5 סיפורים (**19 SP**) | 5 סיפורים (**20 SP**) | 4 סיפורים (**21 SP**) | **19 סיפורים (86 SP)** |
| **`Sprint3`** | 11.01.2027 – 17.01.2027 | 4 סיפורים (**11 SP** + `#183`) | 4 סיפורים (**13 SP**) | 4 סיפורים (**13 SP**) | 5 סיפורים (**23 SP**) | **17 סיפורים (60 SP + `#183`)** |
| **סה"כ** | 3 שבועות | **14 (60 SP + `#183`)** | **14 (51 SP)** | **14 (58 SP)** | **13 (56 SP)** | **55 סיפורים** |

*\*לטוביה ב-Sprint 1: `#209` (5 SP) כבר `Resolved` (18 SP בפועל). ל-`#183` חסר עדיין אומדן SP ב-Azure.*  
*\*\*לחגי ב-Sprint 1: 12 SP מאזן את עבודת ראש הצוות (הקמת Supabase/Google OAuth, הרצת SQL ומיזוגי PR).*

### מודולים מאוחדים (אפס פיצול מיותר)
- **תשתית, DB, אימות, אבטחה, לוגים וגיבויים — טוביה בלבד (14):** `#173, #209, #210, #178, #179 | #180, #213, #214, #217, #182 | #183, #254, #255, #253`
- **שלד UI, מסלול בקשות אורח, פרופיל ואיכות Frontend — איתן בלבד (14):** `#174, #175, #196, #194, #195 | #197, #199, #200, #218, #215 | #219, #176, #249, #252`
- **מארחים, התאמות, לוח אירוחים, מפה וכל מערכת המשובים — עמיחי בלבד (14):** `#221, #240, #222, #236, #223 | #226, #227, #228, #230, #231 | #233, #202, #203, #190`
- **תמיכה (מלאה!), התראות ומעקב מסירה, אדמין/דוחות ו-QA/E2E — חגי בלבד (13):** `#238, #206, #242, #243 | #245, #246, #247, #186 | #187, #189, #191, #237, #207`

---

## 2. חוזה זיהוי משתמש זמני ל-`Sprint1` ותלות ב-`#213` / `#214` (ב-`Sprint2`)

הסיפורים **`#222` (Host profile), `#236` (Manage hosts), `#240` (Review applications)** של עמיחי, **`#238` (Manage institutions), `#243` (Handle support)** של חגי ו-**`#174` (Layout & navigation)** של איתן דורשים זיהוי משתמש ותפקיד (`guest` / `host` / `admin`), בעוד אימות Google והרשאות מלאות (**`#213`**, **`#214`**) מתוכננים ל-**`Sprint2`** כדי לא לחסום את `Sprint1` על הגדרת Google OAuth ב-Supabase ולא להעמיס על טוביה 7 סיפורים (34 SP) בספרינט אחד.

**הפתרון המוסכם (Dev Auth Stub → החלפה שקופה ב-Sprint 2):**
1. **ב-`Sprint1` (`#178` Backend server + `#179` Data model):**
   - טוביה מגדיר פונקציית תלות אחת ב-FastAPI: `get_current_user()` + דקורטור/תלות `require_role("admin" | "host" | "guest")`.
   - במצב פיתוח מקומי בלבד (`DEV_AUTH_MODE=true` ב-`.env`, כבוי כברירת מחדל), השרת מזהה משתמש בדיקה זמני לפי Header (`X-Dev-Role` / `X-Dev-User-Id`) מתוך 3 משתמשי Seed בטבלת המשתמשים: `dev_guest`, `dev_host`, `dev_admin`.
   - ב-Frontend (`#174`), בורר התפקידים הזמני (`window.AII_AUTH`) מעביר את אותו תפקיד ומסונכרן מול אותו חוזה.
2. **ב-`Sprint2` (`#213` Sign in/out + `#214` Role-based access):**
   - מחליפים **רק את המימוש הפנימי** של `get_current_user()` ו-`window.AII_AUTH` לאימות JWT אמיתי של Supabase Google Auth ומכבים את `DEV_AUTH_MODE`.
   - כל מסכי `Sprint1` (`#174, #222, #236, #240, #238, #243`) מקבלים אימות והרשאות אמיתיים מיד, ובדיקת קבלה סופית לאבטחת תפקידים מתבצעת עם `#214` ו-`#182`.

---

## 3. שילוב AI במערכת (דרישת הקורס עמ' 5 + הנחיית המרצה)

| ספרינט | יכולת AI | סיפורים | בעלים |
| --- | --- | --- | --- |
| **Sprint 1** | עוזר כתיבה ב-AI להצגה עצמית של אורח | `#194` (ובהמשך `#218`) | איתן |
| **Sprint 2** | ציון והסבר התאמה ב-AI למארח | `#226`, `#227` | עמיחי |
| **Sprint 3** | סיכום תובנות משובי אורחים ומארחים ב-AI | `#190` (`#202`, `#203`) | עמיחי |

---

## 4. תרשימי PERT / תלויות (Dependency Graphs) — סדר התחלה והמתנה לכל איש צוות

> **מקרא חיצים בגרפים:**
> - **חץ מלא (`───►`)**: תלות פנימית אצל **אותו בן אדם** (ממשיך ברצף בלי לחכות לאף אחד).
> - **חץ מקווקו (`- - ►`)**: תלות חיצונית מול **חבר צוות אחד אחר** (צריך להמתין לסיום או לתיאום חוזה).
> - **משימות בצד שמאל של כל מסלול**: מתחילים **מיד ביום 1** בלי להמתין לאף אחד!

### תרשים 1: `Sprint1` (28.12 – 03.01) — `#179` Data model + `#178` Dev Auth משחררים את כל הצוות!

```mermaid
flowchart LR
    subgraph Tuvia1["טוביה - Sprint 1 (התחלה מיידית)"]
        S173["#173 Project setup"]
        S209["#209 CI - Resolved"]
        S210["#210 Docker setup"]
        S179["#179 Data model + Seed Users - עדיפות 1"]
        S178["#178 Backend + Dev Auth Stub - עדיפות 1"]
        S173 --> S210
        S179 --> S178
    end

    subgraph Eitan1["איתן - Sprint 1"]
        S174["#174 Layout & nav - יום 1"]
        S175["#175 Home page - יום 1"]
        S196["#196 Shabbat date picker - יום 1"]
        S194["#194 Submit request + AI"]
        S195["#195 Meals & sleeping"]
        S174 --> S175
        S196 --> S194
        S194 --> S195
    end

    subgraph Amichai1["עמיחי - Sprint 1"]
        S221["#221 Apply to host"]
        S240["#240 Review applications - dev_admin"]
        S222["#222 Host profile - dev_host"]
        S236["#236 Manage hosts - dev_admin"]
        S223["#223 Host invite link"]
        S221 --> S240
        S240 --> S222
        S222 --> S236
        S221 --> S223
    end

    subgraph Hagai1["חגי - Sprint 1"]
        S206["#206 Unit tests - יום 1"]
        S238["#238 Manage institutions - dev_admin"]
        S242["#242 Contact support - יום 1 UI"]
        S243["#243 Handle support - dev_admin"]
        S242 --> S243
    end

    S179 -. "טבלת requests" .-> S194
    S179 -. "טבלאות hosts" .-> S221
    S179 -. "טבלת institutions" .-> S238
    S179 -. "טבלת support" .-> S242
    S178 -. "Dev Auth: dev_admin/dev_host" .-> S240
    S178 -. "Dev Auth: dev_host" .-> S222
    S178 -. "Dev Auth: dev_admin" .-> S236
    S178 -. "Dev Auth: dev_admin" .-> S238
    S178 -. "Dev Auth: dev_admin" .-> S243
    S209 -. "חיבור CI" .-> S206
```

**סדר פעולה מומלץ ב-`Sprint1`:**
- **טוביה:** מתחיל מיד ב-`#179` Data model (כולל 3 משתמשי Seed) ו-`#178` Backend + `get_current_user()` זמני (ימים 1–2!), ואז אימות `#173/#210`.
- **איתן:** מתחיל מיד ביום 1 (בלי לחכות!) ב-`#174` Layout/Nav, `#175` Home page ו-`#196` Shabbat date picker; ברגע ש-`#179` מוכן — מחבר `#194` ← `#195`.
- **עמיחי:** מתחיל ב-UI/ולידציה של `#221`, וברגע ש-`#179` + `#178` Dev Auth מוכנים — רץ לבד ברצף `#221 → #240 → #222 → #236` ו-`#223` עם `dev_host`/`dev_admin`.
- **חגי:** מתחיל מיד ב-`#206` Unit tests וב-UI של `#242`, וברגע ש-`#179` + `#178` Dev Auth מוכנים — מחבר `#238` ו-`#242 → #243` עם `dev_admin`.

---

### תרשים 2: `Sprint2` (04.01 – 10.01) — החלפת Dev Auth לאימות אמיתי (`#213/#214`) + ליבת ההתאמות!

```mermaid
flowchart LR
    subgraph DoneS1["הושלם ב-Sprint 1 (בסיס מוכן)"]
        D179["#179 Data model - טוביה"]
        D194["#194/#195 Request - איתן"]
        D222["#222 Host profile - עמיחי"]
        D238["#238 Institutions - חגי"]
        DS1Auth["מסכי תפקיד מ-S1: #174 #222 #236 #240 #238 #243"]
    end

    subgraph Tuvia2["טוביה - Sprint 2"]
        S180["#180 Data API - יום 1"]
        S213["#213 Sign in & out - יום 1"]
        S214["#214 Role-based access"]
        S217["#217 Guest sign-up"]
        S182["#182 Data permissions"]
        S213 --> S214
        S213 --> S217
        S214 --> S182
    end

    subgraph Eitan2["איתן - Sprint 2"]
        S197["#197 Multiple cities - יום 1"]
        S199["#199 Track my requests"]
        S200["#200 Cancel request"]
        S218["#218 Edit guest profile"]
        S215["#215 Profile photo"]
        S197 --> S199
        S199 --> S200
        S218 --> S215
    end

    subgraph Amichai2["עמיחי - Sprint 2"]
        S226["#226 View matching + AI - יום 1"]
        S227["#227 Fit capacity"]
        S228["#228 Hide request"]
        S230["#230 Accept a guest"]
        S231["#231 Hosting schedule"]
        S226 --> S227
        S226 --> S228
        S227 --> S230
        S230 --> S231
    end

    subgraph Hagai2["חגי - Sprint 2"]
        S186["#186 Requests dashboard - יום 1"]
        S245["#245 Email notifications - יום 1"]
        S246["#246 WhatsApp notifications"]
        S247["#247 Notification prefs"]
        S245 --> S246
        S246 --> S247
    end

    D179 -.-> S180
    D179 -.-> S213
    D238 -. "רשימת מוסדות" .-> S217
    D194 -.-> S197
    D194 -.-> S226
    D222 -.-> S226
    D194 -.-> S186

    S214 -. "החלפת Dev Auth באימות אמיתי" .-> DS1Auth
    S217 -. "פרופיל אורח" .-> S218
    S197 -. "request_group_id" .-> S230
    S230 -. "חשיפת פרטי מארח" .-> S199
    S245 -. "התראת ביטול" .-> S200
    S245 -. "התראת אישור" .-> S230
```

**סדר פעולה מומלץ ב-`Sprint2`:**
- **טוביה:** מתחיל מיד ב-`#213` Sign in/out ו-`#214` Role-based access (שמחליפים שקוף את ה-Dev Auth בכל מסכי `Sprint1`: `#174, #222, #236, #240, #238, #243`!), ואז `#180`, `#217` ו-`#182`.
- **איתן:** מתחיל מיד ביום 1 ב-`#197` Multiple cities ואז `#199 → #200` (בתיאום `request_group_id` מול `#230` של עמיחי והתראת ביטול מול `#245` של חגי); במקביל כשטוביה מסיים `#217`, בונה `#218 → #215`.
- **עמיחי:** מתחיל מיד ביום 1 ב-`#226 → #227/#228 → #230 → #231`.
- **חגי:** מתחיל מיד ביום 1 ב-`#245 → #246 → #247` וב-`#186` Requests dashboard.

---

### תרשים 3: `Sprint3` (11.01 – 17.01) — סגירת מעגל עצמאית כמעט לגמרי + QA סופי!

```mermaid
flowchart LR
    subgraph DoneS2["הושלם ב-Sprints 1-2 (בסיס מוכן)"]
        D182["#182/#178 Auth & Server - טוביה"]
        D218["#218/#213 Profile & Auth - איתן/טוביה"]
        D230["#230/#231 Accept & Schedule - עמיחי"]
        D186["#186/#245 Dashboard & Notify - חגי"]
        D217["#217 Guest sign-up - טוביה"]
    end

    subgraph Tuvia3["טוביה - Sprint 3"]
        S183["#183 Secure PII - יום 1"]
        S255["#255 Privacy & GDPR"]
        S254["#254 Logging & monitoring - יום 1"]
        S253["#253 Availability & backups - יום 1"]
        S183 --> S255
    end

    subgraph Eitan3["איתן - Sprint 3"]
        S219["#219 Delete account - יום 1"]
        S176["#176 Mobile experience - יום 1"]
        S249["#249 Accessibility AA"]
        S252["#252 Performance <3s"]
        S176 --> S249
        S249 --> S252
    end

    subgraph Amichai3["עמיחי - Sprint 3 (0 תלויות חיצוניות!)"]
        S233["#233 Hosts map - יום 1"]
        S202["#202 Guest feedback - יום 1"]
        S203["#203 Host feedback - יום 1"]
        S190["#190 Feedback review + AI"]
        S202 --> S190
        S203 --> S190
    end

    subgraph Hagai3["חגי - Sprint 3"]
        S187["#187 Export Excel - יום 1"]
        S189["#189 Usage statistics - יום 1"]
        S191["#191 Delivery tracking - יום 1"]
        S237["#237 Manage guests - יום 1"]
        S207["#207 E2E tests - סוף ספרינט"]
        S187 --> S207
        S191 --> S207
        S237 --> S207
    end

    D182 -.-> S183
    D182 -.-> S254
    D218 -.-> S219
    D230 -.-> S202
    D230 -.-> S203
    D186 -.-> S187
    D186 -.-> S189
    D186 -.-> S191
    D217 -.-> S237
    S219 -. "מחיקת נתונים" .-> S255
    S252 -. "סיום ייצוב" .-> S207
    S190 -. "זרימת משוב" .-> S207
```

---

## 5. נהלי ספרינט חובה לפי מסמך הקורס (שלב ד', עמ' 15–19)

1. **תפקידי Agile**: מינוי **Scrum Master** (Daily Scrum + Retrospective) ו-**Product Owner** (Sprint Planning + Review).
2. **שמות ספרינטים ב-Azure DevOps**: `Sprint1`, `Sprint2`, `Sprint3` (כבר הוקמו וחוברו לצוות).
3. **UML לפני קידוד**: דף Wiki `UML sprint planning` (Use Case + Activity לכל Use Case).
4. **משימות ו-Effort Hours**: פירוק כל User Story ל-Tasks (1–2 שעות ביום לאיש צוות), `Active` בהתחלה, שעות בפועל + `Closed` בסיום משימה, `Resolved` בסיום הסיפור.
5. **שאילתות ב-`Shared Queries`**: `sprint1UserStory`, `sprint1Tasks` (וכן ל-2 ו-3) + לוח מעקב Sprint Dashboard.
6. **עבודה ב-Git**: ענף לכל משימה (`feature/<TaskID>-<short-description>`), `AB#<TaskID>` בכל commit, `Fixes AB#<TaskID>` בכל PR, אישור סוקר + CI `backend-tests`, מיזוג ע"י חגי, Release + דף Wiki `מסקנות הספרינט` בסיום כל ספרינט.
