'use strict';
// Optional TEST-only Supabase Google adapter. Official SDK documentation:
// https://supabase.com/docs/guides/auth/sessions/pkce-flow
// https://supabase.com/docs/reference/javascript/auth-exchangecodeforsession
// The local backend verifies identity and issues the application's HttpOnly cookie.
// The SDK is loaded only following an explicit Google action (or its same-tab callback).
const googleAuth=(()=>{
 const PREFIX='aiil-google-',PENDING=PREFIX+'pending',SDK='https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.1/dist/umd/supabase.js';
 const SRI='sha384-FwcSWLQVADltHPNUvAcFYVAWQOxfo21+ooyn1d4/w2k41CctUzs4Fn9o3nO11RE7';
 let config=null,client=null,sdkPromise=null,accessToken=null,verifiedProfile=null,callbackBusy=false;
 const storage={getItem:key=>sessionStorage.getItem(key),setItem:(key,value)=>sessionStorage.setItem(key,value),removeItem:key=>sessionStorage.removeItem(key)};
 function clearEphemeral(){accessToken=null;verifiedProfile=null;client=null;for(let i=sessionStorage.length-1;i>=0;i--){const key=sessionStorage.key(i);if(key?.startsWith(PREFIX))sessionStorage.removeItem(key);}}
 function stripCallback(){const url=new URL(location.href);['code','error','error_code','error_description','google_callback'].forEach(key=>url.searchParams.delete(key));history.replaceState(null,'',url.pathname+url.search+url.hash);}
 function safeConfig(value){try{const url=new URL(value.supabase_url);return value.enabled===true&&url.protocol==='https:'&&/^[a-z0-9-]+\.supabase\.co$/.test(url.hostname)&&!url.username&&!url.password&&!url.search&&!url.hash&&typeof value.supabase_anon_key==='string'&&value.supabase_anon_key.length>15;}catch{return false;}}
 const ready=api('/auth/google/config').then(value=>{if(safeConfig(value))config=value;installButtons();return config;}).catch(()=>null);
 function loadSDK(){
  if(sdkPromise)return sdkPromise;
  sdkPromise=new Promise((resolve,reject)=>{const script=document.createElement('script');script.src=SDK;script.integrity=SRI;script.crossOrigin='anonymous';script.referrerPolicy='no-referrer';script.onload=()=>window.supabase?.createClient?resolve(window.supabase):reject(new Error('SDK unavailable'));script.onerror=()=>reject(new Error('SDK unavailable'));document.head.append(script);});
  return sdkPromise;
 }
 async function getClient(){if(client)return client;const sdk=await loadSDK();client=sdk.createClient(config.supabase_url,config.supabase_anon_key,{auth:{flowType:'pkce',storageKey:PREFIX+'session',storage,persistSession:true,autoRefreshToken:false,detectSessionInUrl:false}});return client;}
 function installButtons(){
  installDeleteButton();
  if(!config||state.user)return;
  const form=document.querySelector('form[data-form=login],form[data-form=register]');if(!form||form.parentElement.querySelector('[data-google-login]'))return;
  const button=document.createElement('button');button.type='button';button.className='btn secondary';button.style.cssText='width:100%;margin-top:20px';button.dataset.googleLogin='true';button.textContent='המשך באמצעות Google · סביבת בדיקות';
  button.addEventListener('click',async()=>{
   button.disabled=true;
   try{
    clearEphemeral();sessionStorage.setItem(PENDING,'1');
    const role=form.querySelector('[name=role]')?.value;if(role==='host'||role==='guest')sessionStorage.setItem(PREFIX+'role',role);
    const invite=new URLSearchParams(location.search).get('invite');if(invite)sessionStorage.setItem(PREFIX+'invite',invite);
    const redirect=new URL('/',location.origin);redirect.searchParams.set('google_callback','1');redirect.hash='google-callback';
    const auth=await getClient();const {error}=await auth.auth.signInWithOAuth({provider:'google',options:{redirectTo:redirect.href,scopes:'openid email profile'}});if(error)throw error;
   }catch{clearEphemeral();toast('לא ניתן להתחיל כניסה עם Google. בדקו שהחיבור הוגדר בסביבת הבדיקות ונסו שוב.',true);button.disabled=false;}
  });form.after(button);
 }
 function installDeleteButton(){
  if(!state.user?.google_only)return;
  const panel=document.querySelector('.passworddanger');if(!panel||panel.querySelector('[data-google-delete]'))return;
  const passwordForm=panel.querySelector('form[data-form=delete-account]');if(passwordForm)passwordForm.hidden=true;
  const button=document.createElement('button');button.type='button';button.className='btn danger small';button.dataset.googleDelete='true';
  button.textContent=config?'אימות Google ומחיקת החשבון':'מחיקת Google דורשת חיבור פעיל בסביבת הבדיקות';button.disabled=!config;
  button.addEventListener('click',async()=>{
   button.disabled=true;
   try{
    const target=state.user.id;clearEphemeral();sessionStorage.setItem(PENDING,'1');sessionStorage.setItem(PREFIX+'mode','delete');sessionStorage.setItem(PREFIX+'target',String(target));
    const redirect=new URL('/',location.origin);redirect.searchParams.set('google_callback','1');redirect.hash='google-callback';
    const auth=await getClient();const {error}=await auth.auth.signInWithOAuth({provider:'google',options:{redirectTo:redirect.href,scopes:'openid email profile',queryParams:{prompt:'select_account'}}});if(error)throw error;
   }catch{clearEphemeral();toast('לא ניתן להתחיל אימות Google למחיקה. החשבון לא נמחק.',true);button.disabled=false;}
  });panel.append(button);
 }
 async function confirmGoogleDeletion(){
  const target=sessionStorage.getItem(PREFIX+'target');
  const {user}=await api('/auth/me');
  if(String(user.id)!==target)throw new Error('Account changed');
  shell(`${head('אישור מחיקת חשבון Google')}${notice('האימות ייבדק מול החשבון הנוכחי בשרת. המחיקה תסיר את החשבון המקומי והמידע בהתאם למדיניות המערכת; היא אינה מוחקת את חשבון Google.')}<button class="btn danger" data-google-confirm-delete>מחיקה סופית של החשבון שלי</button> <button class="btn secondary" data-google-cancel-delete>ביטול</button>`,true);
  $('[data-google-cancel-delete]').addEventListener('click',()=>{clearEphemeral();stripCallback();location.hash='profile';});
  $('[data-google-confirm-delete]').addEventListener('click',async event=>{
   event.target.disabled=true;
   try{await api('/auth/google/delete',{method:'POST',body:{access_token:accessToken,confirmed:true}});state.user=null;clearEphemeral();stripCallback();location.hash='home';toast('החשבון המקומי נמחק.');}
   catch{clearEphemeral();stripCallback();callbackError('המחיקה לא הושלמה. יש לאמת מחדש את אותו חשבון Google ולנסות שוב.');}
  });
 }
 function callbackError(message){shell(`${head('לא הצלחנו להשלים את כניסת Google')}${notice(esc(message),true)}<a class="btn" href="#login">חזרה לכניסה</a>`,true);}
 function roleFields(role){return role==='host'?`<label>עיר<select name="city" required><option value="">בחרו עיר</option>${cityOptions()}</select></label>${notice('משפחה חדשה ממתינה לאישור מנהל לפני קבלת בקשות אירוח.')}`:`<label>מוסד<select name="institution_id" required>${institutionOptions()}</select></label>`;}
 function profileForm(){
  const role=sessionStorage.getItem(PREFIX+'role')==='host'?'host':'guest';
  shell(`<section class="authwrap"><div class="card"><div class="eyebrow">עוד צעד קטן ומכירים</div><h1>השלמת חשבון Google</h1><p class="muted">הזהות אומתה בשרת. בחרו תפקיד והשלימו את הפרטים הדרושים לקהילה.</p><p dir="ltr">${esc(verifiedProfile.email)}</p><form data-google-profile>${formError()}<label>איך מצטרפים?<select name="role"><option value="guest" ${role==='guest'?'selected':''}>מחפשים אירוח</option><option value="host" ${role==='host'?'selected':''}>משפחה מארחת</option></select></label><label>שם מלא<input name="full_name" required maxlength="120" autocomplete="name" value="${esc(verifiedProfile.full_name)}"></label><label>טלפון<input name="phone" required minlength="7" maxlength="30" type="tel" autocomplete="tel" dir="ltr"></label><div id="googleRoleFields">${roleFields(role)}</div><label class="consent"><input type="checkbox" name="privacy_consent" required> קראתי ואני מסכים/ה ל<a href="#terms" target="_blank" rel="noopener">תנאי השימוש</a> ול<a href="#privacy" target="_blank" rel="noopener">מדיניות הפרטיות</a>.</label><button class="btn">יצירת חשבון</button><button class="btn secondary" type="button" data-google-cancel>ביטול</button></form></div></section>`,true);
  const form=$('[data-google-profile]');form.elements.role.addEventListener('change',()=>{$('#googleRoleFields').innerHTML=roleFields(form.elements.role.value);});
  form.querySelector('[data-google-cancel]').addEventListener('click',()=>{clearEphemeral();stripCallback();location.hash='login';});
  form.addEventListener('submit',async event=>{
   event.preventDefault();if(form.dataset.busy||!form.reportValidity())return;form.dataset.busy='true';const button=form.querySelector('button[type=submit],button:not([type])');button.disabled=true;const errorNode=form.querySelector('.formerror');errorNode.hidden=true;
   try{const profile=Object.fromEntries(new FormData(form));profile.privacy_consent=!!profile.privacy_consent;if(profile.institution_id)profile.institution_id=Number(profile.institution_id);const invite=sessionStorage.getItem(PREFIX+'invite');if(invite)profile.invitation_token=invite;const result=await api('/auth/google/exchange',{method:'POST',body:{access_token:accessToken,profile}});await finish(result);}
   catch(error){if(error.status===401||error.status===409){clearEphemeral();callbackError(error.status===409?'כבר קיים חשבון עם כתובת זו. לא בוצע חיבור אוטומטי; התחברו לחשבון הקיים.':'תוקף הכניסה פג. התחילו שוב מדף הכניסה.');}else{errorNode.textContent=errorText(error);errorNode.hidden=false;errorNode.focus();}}
   finally{delete form.dataset.busy;button.disabled=false;}
  });
 }
 async function finish(result){if(!result.user)throw new Error('No verified application account');state.user=result.user;clearEphemeral();stripCallback();await refreshLists();location.hash=state.returnTo||'dashboard';state.returnTo=null;toast('הכניסה באמצעות Google הושלמה.');}
 async function callback(){
  if(callbackBusy)return;callbackBusy=true;
  try{
   await ready;
   if(!config){clearEphemeral();stripCallback();callbackError('כניסת Google אינה פעילה בסביבה זו. אפשר להשתמש בכניסה הרגילה.');return;}
   if(sessionStorage.getItem(PENDING)!=='1'){clearEphemeral();stripCallback();callbackError('לא נמצאה כניסה שהתחילה בלשונית זו. התחילו שוב מדף הכניסה.');return;}
   if(verifiedProfile&&accessToken){profileForm();return;}
   const params=new URLSearchParams(location.search),code=params.get('code');
   if(params.has('error'))throw new Error('OAuth did not complete');
   shell(`${head('משלימים כניסה מאובטחת')}${notice('בודקים את הזהות בשרת ומכינים את החשבון…')}`,true);
   const auth=await getClient();if(location.hash!=='#google-callback'){clearEphemeral();return;}let session;
   if(code){const result=await auth.auth.exchangeCodeForSession(code);stripCallback();if(result.error)throw result.error;session=result.data?.session;}
   else {const result=await auth.auth.getSession();if(result.error)throw result.error;session=result.data?.session;}
   if(location.hash!=='#google-callback'){clearEphemeral();return;}
   if(!session?.access_token)throw new Error('No OAuth session');accessToken=session.access_token;
   if(sessionStorage.getItem(PREFIX+'mode')==='delete'){await confirmGoogleDeletion();return;}
   // Client session data is used only as a credential. Backend /exchange is authoritative.
   const result=await api('/auth/google/exchange',{method:'POST',body:{access_token:accessToken}});
   if(location.hash!=='#google-callback'){clearEphemeral();return;}
   if(result.needs_profile){verifiedProfile={full_name:result.full_name||'',email:result.email||''};await refreshLists();if(location.hash==='#google-callback')profileForm();else clearEphemeral();}else await finish(result);
  }catch(error){clearEphemeral();stripCallback();callbackError(error.status===409?'כבר קיים חשבון עם כתובת זו. לא בוצע חיבור אוטומטי; התחברו לחשבון הקיים.':'הכניסה לא הושלמה או שפג תוקפה. התחילו שוב מדף הכניסה.');}
  finally{callbackBusy=false;}
 }
 new MutationObserver(installButtons).observe(document.querySelector('#app'),{childList:true});
 // Leaving the OAuth screen after receiving a session discards its temporary credentials.
 window.addEventListener('hashchange',()=>{if(accessToken&&location.hash!=='#google-callback')clearEphemeral();});
 return {callback};
})();
async function googleCallbackPage(){return googleAuth.callback();}
