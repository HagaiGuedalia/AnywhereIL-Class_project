'use strict';
if ('serviceWorker' in navigator && window.isSecureContext) navigator.serviceWorker.register('/sw.js').catch(() => {});
let installPrompt;
window.addEventListener('beforeinstallprompt', event => {
 event.preventDefault(); installPrompt=event;
});
function addInstallButton() {
 const footer=document.querySelector('.footer');if(!footer||footer.querySelector('[data-install-app]'))return;
 const button=document.createElement('button');button.className='linkbtn';button.dataset.installApp='true';button.textContent='הוספה למסך הבית';
 button.addEventListener('click',async()=>{
  if(installPrompt){await installPrompt.prompt();await installPrompt.userChoice;installPrompt=null;return;}
  document.querySelector('#installHelp')?.remove();const dialog=document.createElement('dialog');dialog.id='installHelp';dialog.className='card';dialog.style.maxWidth='500px';dialog.setAttribute('aria-labelledby','installTitle');
  dialog.innerHTML='<h2 id="installTitle">הוספה למסך הבית</h2><p>ב־Chrome או Edge: פתחו את תפריט הדפדפן ⋮ ובחרו ״התקנה״ או ״הוספה למסך הבית״, אם האפשרות זמינה.</p><p>ב־iPhone או iPad: פתחו ב־Safari, לחצו על שיתוף ובחרו ״הוסף למסך הבית״.</p><p class="muted">השימוש במערכת דורש חיבור לשרת. מידע אישי אינו נשמר לעבודה ללא חיבור.</p><form method="dialog"><button class="btn">סגירה</button></form>';document.body.append(dialog);dialog.showModal();
 });footer.append(button);
}
new MutationObserver(addInstallButton).observe(document.querySelector('#app'),{childList:true,subtree:false});
addInstallButton();
// A deliberate pull from the top refreshes server state, without storing API data.
let pullStart=null;
window.addEventListener('touchstart',event=>{pullStart=window.scrollY===0&&event.touches.length===1?event.touches[0].clientY:null;},{passive:true});
window.addEventListener('touchend',event=>{if(pullStart!==null&&event.changedTouches[0].clientY-pullStart>140){route();toast('המידע מתעדכן…');}pullStart=null;},{passive:true});
