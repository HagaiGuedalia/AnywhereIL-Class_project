'use strict';
// Extended administration screens use the same authorization-enforced API as the
// core application. Filters live only in memory and are reused for CSV exports.
adminTabs.push(['hosts','משפחות מארחות'],['invitations','הזמנות'],['delivery','משלוח בבדיקה']);
const baseAdminPage=adminPage;
state.adminFilters={};
const queryOf=value=>{const query=new URLSearchParams();Object.entries(value||{}).forEach(([key,val])=>{if(val)query.set(key,val);});return query.size?'?'+query.toString():'';};
const adminFrame=(section,content)=>shell(`${head('מבט על הקהילה','כלי הניהול לשמירה על קהילה נעימה, פעילה ובטוחה.')}<nav class="tabs" aria-label="תחומי ניהול">${adminTabs.map(([id,label])=>`<a href="#admin/${id}" class="${id===section?'active':''}">${label}</a>`).join('')}</nav>${content}`);
const statusOptions=selected=>`<option value="">כל המצבים</option>${['open','accepted','cancelled'].map(s=>`<option value="${s}" ${s===selected?'selected':''}>${esc(statusName(s))}</option>`).join('')}`;
function userRows(items) {
 return items.map(u=>`<tr><td><strong>${esc(u.full_name)}</strong><small style="display:block" dir="ltr">${esc(u.email)}</small></td><td>${esc(roleName(u.role))}</td><td>${esc(u.city)}</td><td>${badge(u.status)}${u.disabled?'<span class="badge rejected">מושבת</span>':''}</td><td><div class="actions">${u.role==='host'?`<button class="btn small secondary" data-action="edit-host" data-id="${Number(u.id)}">עריכת משפחה</button>${u.status!=='approved'?`<button class="btn small" data-action="approve-host" data-id="${Number(u.id)}">אישור</button><button class="btn small secondary" data-action="reject-host" data-id="${Number(u.id)}">דחייה</button>`:''}`:''}${u.role!=='admin'?`<button class="btn small secondary" data-action="toggle-user" data-id="${Number(u.id)}" data-disabled="${u.disabled?'false':'true'}">${u.disabled?'הפעלה':'השבתה'}</button>`:''}</div></td></tr>`).join('');
}
function hostEditor() {
 return `<details class="card" id="hostEditor"><summary>＋ הוספה או עריכת משפחה מארחת</summary><h2 style="margin-top:20px" id="hostEditorTitle">הוספת משפחה</h2><p class="muted">יצירה מנהלית מתועדת בנפרד מהסכמת משתמש אישי. יש למסור סיסמה זמנית בערוץ פרטי ולהשלים את הפרופיל מול המשפחה.</p><form data-form="admin-host">${formError()}<div class="formgrid"><label>שם מלא<input name="full_name" required maxlength="120"></label><label>טלפון<input name="phone" type="tel" required maxlength="30"></label><label>אימייל<input name="email" type="email" required dir="ltr"></label><label>סיסמה זמנית<input name="password" type="password" required minlength="10" maxlength="128" autocomplete="new-password"></label><label>עיר<select name="city" required><option value="">בחרו עיר</option>${cityOptions()}</select></label><label>קיבולת<input name="capacity" type="number" min="1" max="30" value="1" required></label><label class="span2">כתובת פרטית<input name="address" maxlength="300"></label><label>כשרות<select name="kashrut_level"><option value="any">ללא העדפה</option><option value="kosher">כשר</option><option value="mehadrin">מהדרין</option></select></label></div><div class="formactions"><button class="btn">שמירת משפחה</button><button type="reset" class="btn secondary" data-action="reset-host">ניקוי טופס</button></div></form></details>`;
}
adminPage=async function(section='overview') {
 const filters=state.adminFilters[section]||{};
 if(section==='users'||section==='hosts') {
  const query={...filters};if(section==='hosts')query.role='host';
  const {items=[]}=await api('/admin/users'+queryOf(query));state.adminUsers=items;
  adminFrame(section,`<form data-form="admin-filter" data-section="${section}" class="filterbar">${formError()}<label>חיפוש<input id="adminSearch" name="search" value="${esc(filters.search)}" placeholder="שם או אימייל"></label>${section==='users'?`<label>תפקיד<select name="role"><option value="">כולם</option>${['guest','host','admin'].map(role=>`<option value="${role}" ${filters.role===role?'selected':''}>${roleName(role)}</option>`).join('')}</select></label><label>מוסד<select name="institution_id"><option value="">כל המוסדות</option>${state.institutions.map(i=>`<option value="${Number(i.id)}" ${String(filters.institution_id)===String(i.id)?'selected':''}>${esc(i.name)}</option>`).join('')}</select></label>`:''}<label>מצב אישור<select name="status"><option value="">כל המצבים</option>${['pending','approved','rejected'].map(status=>`<option value="${status}" ${filters.status===status?'selected':''}>${statusName(status)}</option>`).join('')}</select></label><button class="btn secondary">סינון</button></form>${section==='hosts'?hostEditor():''}<div class="card tablewrap" style="margin-top:20px"><p class="muted">${items.length} משתמשים בתוצאות</p><table><thead><tr><th>משתמש</th><th>תפקיד</th><th>עיר</th><th>מצב</th><th>פעולות</th></tr></thead><tbody id="adminUsers">${userRows(items)}</tbody></table>${!items.length?empty('לא נמצאו משתמשים','אפשר לשנות את המסננים ולנסות שוב.'):''}</div>`);return;
 }
 if(section==='requests') {
  const query=queryOf(filters),{items=[]}=await api('/admin/requests'+query);
  adminFrame(section,`<form data-form="admin-filter" data-section="requests" class="filterbar">${formError()}<label>מצב<select name="status">${statusOptions(filters.status)}</select></label><label>עיר<select name="city"><option value="">כל הערים</option>${cityOptions([filters.city])}</select></label><label>תאריך<input name="date" type="date" value="${esc(filters.date)}"></label><button class="btn secondary">סינון</button></form><div class="actions" style="margin-bottom:20px"><a class="btn secondary" href="/api/admin/export${esc(query)}" download>↓ ייצוא התוצאות ל־CSV</a><span class="muted">${items.length} תוצאות · הייצוא משתמש באותם מסננים.</span></div><div class="grid2">${items.map(r=>requestCard(r,'admin')).join('')}</div>${!items.length?empty('לא נמצאו בקשות','אפשר לשנות את המסננים.'):''}`);return;
 }
 if(section==='institutions') {
  const {items=[]}=await api('/admin/institutions');
  adminFrame(section,`<div class="grid2"><div class="card"><h2>מוסד חדש</h2><form data-form="institution">${formError()}<label>שם המוסד<input name="name" required maxlength="200"></label><button class="btn" style="margin-top:18px">הוספת מוסד</button></form></div><div class="card"><h2>מוסדות הקהילה</h2><p class="muted">הסרה מפסיקה הרשמות חדשות ומשמרת שיוך היסטורי של משתמשים קיימים.</p>${items.map(i=>`<article class="noticeitem"><div class="cardhead"><strong>${esc(i.name)}</strong><span class="badge">${i.active?'פעיל':'לא פעיל'}</span></div><form data-form="rename-institution" data-id="${Number(i.id)}">${formError()}<label>שם המוסד<input name="name" value="${esc(i.name)}" required maxlength="200"></label><div class="actions" style="margin-top:12px"><button class="btn small secondary">עדכון שם</button>${i.active?`<button type="button" class="btn small secondary" data-action="remove-institution" data-id="${Number(i.id)}">הסרת מוסד</button>`:`<button type="button" class="btn small secondary" data-action="institution-active" data-id="${Number(i.id)}" data-active="true">הפעלה מחדש</button>`}</div></form></article>`).join('')}${!items.length?empty('אין מוסדות','הוסיפו מוסד כדי לפתוח הרשמה.'):''}</div></div>`);return;
 }
 if(section==='overview') {
  await baseAdminPage(section);const stats=await api('/admin/stats');
  const groups=[['משתמשים לפי עיר',stats.by_city,'city'],['משתמשים לפי מוסד',stats.by_institution,'name']];
  $('#main').insertAdjacentHTML('beforeend',`<div class="grid2" style="margin-top:22px">${groups.map(([title,items,key])=>`<section class="card"><h2>${title}</h2>${arr(items).map(item=>`<div class="chartrow"><span style="min-width:110px">${esc(item[key])}</span><div class="bar"><i style="width:${Math.min(100,100*Number(item.total)/Math.max(1,...arr(items).map(i=>Number(i.total))))}%"></i></div><strong>${Number(item.total)}</strong></div>`).join('')||'<p class="muted">אין נתונים להצגה.</p>'}</section>`).join('')}</div>`);return;
 }
 if(section==='invitations') {
  const {items=[]}=await api('/admin/invitations');adminFrame(section,`<div class="card tablewrap"><h2>מעקב הזמנות חד פעמיות</h2><p class="muted">מוצגים נתוני שימוש בלבד. אסימוני ההזמנה אינם נחשפים.</p><table><thead><tr><th>מספר</th><th>נוצרה על ידי</th><th>נוצלה על ידי</th><th>מועד מימוש</th></tr></thead><tbody>${items.map(i=>`<tr><td>${Number(i.id)}</td><td>${Number(i.created_by)}</td><td>${i.used_by?Number(i.used_by):'טרם נוצלה'}</td><td>${esc(i.used_at||'—')}</td></tr>`).join('')}</tbody></table>${!items.length?empty('טרם נוצרו הזמנות',''):''}</div>`);return;
 }
 if(section==='delivery') {
  const {items=[]}=await api('/admin/delivery');const eventNames={submitted:'בקשה חדשה',matching:'נמצאה התאמה',accepted:'אירוח אושר',declined:'בקשה נדחתה',cancelled:'אירוח בוטל',reminder:'תזכורת'};adminFrame(section,`${notice('תצוגת בדיקה בלבד: הדמיית מסירה ותזכורות. הודעות חיצוניות אינן נשלחות.')}<button class="btn" data-action="simulate-delivery">הפעלת הדמיית מסירה</button><div class="card tablewrap" style="margin-top:20px"><table><thead><tr><th>מספר</th><th>בקשת אירוח</th><th>אירוע</th><th>ערוץ</th><th>מצב בהדמיה</th><th>ניסיונות</th></tr></thead><tbody>${items.map(i=>`<tr><td>${Number(i.id)}</td><td>${i.request_id?'#'+Number(i.request_id):'—'}</td><td>${esc(eventNames[i.event]||i.event||'—')}</td><td>${esc(i.channel)}</td><td>${esc(i.status)} <span class="badge">הדמיה</span></td><td>${Number(i.attempts)||0}</td></tr>`).join('')}</tbody></table>${!items.length?empty('אין פריטים בתור','הודעות יתווספו בהתאם לפעילות המערכת.'):''}</div>`);return;
 }
 return baseAdminPage(section);
};
const baseHandleSubmit=handleSubmit;
handleSubmit=async function(form) {
 const kind=form.dataset.form,data=Object.fromEntries(new FormData(form));
 if(kind==='admin-filter'){state.adminFilters[form.dataset.section]=data;await route();return;}
 if(kind==='rename-institution'){await api('/admin/institutions/'+Number(form.dataset.id),{method:'PATCH',body:data});await refreshLists();await route();toast('שם המוסד עודכן.');return;}
 if(kind==='admin-host') {
  const id=Number(form.dataset.id);data.capacity=Number(data.capacity);
  if(id){delete data.email;delete data.password;await api('/admin/hosts/'+id,{method:'PATCH',body:data});}
  else {const {capacity,address,kashrut_level,...registration}=data;const result=await api('/admin/hosts',{method:'POST',body:{...registration,role:'host',privacy_consent:true}});await api('/admin/hosts/'+result.user.id,{method:'PATCH',body:{capacity,address,kashrut_level}});}
  await route();toast('פרטי המשפחה נשמרו.');return;
 }
 return baseHandleSubmit(form);
};
document.addEventListener('click',async event=>{
 const button=event.target.closest('[data-action]');if(!button)return;
 const action=button.dataset.action,id=Number(button.dataset.id);
 if(action==='edit-host') {
  const host=arr(state.adminUsers).find(u=>Number(u.id)===id);if(!host)return;
  if(!$('#hostEditor')){location.hash='admin/hosts';return;}
  const editor=$('#hostEditor'),form=editor.querySelector('form');editor.open=true;form.dataset.id=String(id);
  ['full_name','phone','email','city','capacity','address','kashrut_level'].forEach(name=>{if(form.elements[name])form.elements[name].value=host[name]??(name==='capacity'?1:name==='kashrut_level'?'any':'');});
  form.elements.email.readOnly=true;form.elements.password.required=false;form.elements.password.disabled=true;$('#hostEditorTitle').textContent='עריכת '+host.full_name;editor.scrollIntoView({behavior:'smooth'});return;
 }
 if(action==='reset-host'){const form=button.closest('form');delete form.dataset.id;form.elements.email.readOnly=false;form.elements.password.required=true;form.elements.password.disabled=false;$('#hostEditorTitle').textContent='הוספת משפחה';return;}
 if(!['remove-institution','simulate-delivery'].includes(action))return;
 button.disabled=true;
 try{if(action==='remove-institution'){if(!confirm('להסיר את המוסד מהרשמה חדשה? השיוך של משתמשים קיימים יישמר.'))return;await api('/admin/institutions/'+id,{method:'DELETE'});await refreshLists();}else await api('/admin/delivery/simulate',{method:'POST'});await route();toast('הפעולה הושלמה.');}catch(error){toast(errorText(error),true);}finally{button.disabled=false;}
});
