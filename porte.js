/* Porte d'entrée : identifiant, mot de passe, puis code à 6 chiffres (TOTP).
   Le mot de passe ne quitte jamais le navigateur : il ouvre un petit coffre chiffré
   (PBKDF2 + AES-GCM) qui contient le secret de l'appli d'authentification et une clé
   privée RSA. Cette clé privée ouvre la clé des données, elles aussi chiffrées (coffre.py). */
(()=>{
if(top!==self){document.documentElement.style.display='none';throw Error('cadre refusé')}
const LIRE=['https://api.github.com/repos/G9G1/brawl-stars-suivi/contents/acces.json?ref=acces','https://raw.githubusercontent.com/G9G1/brawl-stars-suivi/acces/acces.json'];
const ECRIRE='https://api.github.com/repos/G9G1/brawl-stars-suivi/actions/workflows/acces.yml/dispatches';
const TOURS=1200000,MIN=14,DUREE=8*36e5,H=document.documentElement,calme=matchMedia('(prefers-reduced-motion:reduce)');
const lit=(k,s=localStorage)=>{try{return JSON.parse(s.getItem(k))}catch(_){return null}};
const met=(k,v,s=localStorage)=>{try{v===null?s.removeItem(k):s.setItem(k,JSON.stringify(v))}catch(_){}};
const dodo=ms=>new Promise(r=>setTimeout(r,ms));
let ouvre;window.porte=new Promise(r=>ouvre=r);
let O=null,coffre=lit('porte-coffre');

/* ---------- chiffrement ---------- */
const enc=new TextEncoder,dec=new TextDecoder,sub=window.crypto&&crypto.subtle;
const b64=u=>btoa(String.fromCharCode(...new Uint8Array(u))),oct=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
async function clef(id,mdp,sel,n){
  const base=await sub.importKey('raw',enc.encode(mdp.normalize('NFKC')),'PBKDF2',false,['deriveKey']);
  const s=new Uint8Array([...sel,...enc.encode(id.trim().toLowerCase().normalize('NFKC'))]);
  return sub.deriveKey({name:'PBKDF2',hash:'SHA-256',salt:s,iterations:n},base,{name:'AES-GCM',length:256},false,['encrypt','decrypt'])}
const OAEP={name:'RSA-OAEP',hash:'SHA-256'};
async function ferme(id,mdp,secret){
  const P=await sub.generateKey({...OAEP,modulusLength:3072,publicExponent:new Uint8Array([1,0,1])},true,['encrypt','decrypt']),prive=b64(await sub.exportKey('pkcs8',P.privateKey)),pub=b64(await sub.exportKey('spki',P.publicKey));
  const sel=crypto.getRandomValues(new Uint8Array(16)),iv=crypto.getRandomValues(new Uint8Array(12)),k=await clef(id,mdp,sel,TOURS);
  const C={v:2,n:TOURS,pub,sel:b64(sel),iv:b64(iv),c:b64(await sub.encrypt({name:'AES-GCM',iv},k,enc.encode(JSON.stringify({u:id.trim(),s:secret,p:prive}))))};Object.defineProperty(C,'p',{value:prive});return C}
async function decoffre(id,mdp){
  try{return JSON.parse(dec.decode(await sub.decrypt({name:'AES-GCM',iv:oct(coffre.iv)},await clef(id,mdp,oct(coffre.sel),coffre.n),oct(coffre.c))))}catch(_){return null}}
/* clé des données, en base64 */
async function cleDonnees(d,c){return b64(await sub.decrypt({name:'RSA-OAEP'},await sub.importKey('pkcs8',oct(d.p),OAEP,false,['decrypt']),oct(c.k)))}
let K=null,cleGH=null;
async function prendK(k){K=k?await sub.importKey('raw',oct(k),'AES-GCM',false,['encrypt','decrypt']):null;if(!K)return;
  /* la clé GitHub de cet appareil est rangée chiffrée : illisible une fois déconnecté */
  const clair=lit('brawl-cle'),x=lit('brawl-cle-x');
  if(clair)await rangeCle(clair);
  else if(x)try{cleGH=dec.decode(await sub.decrypt({name:'AES-GCM',iv:oct(x.iv)},K,oct(x.c)))}catch(_){met('brawl-cle-x',null)}}
async function rangeCle(v){cleGH=v;if(!K){met('brawl-cle',v);return}
  if(v){const iv=crypto.getRandomValues(new Uint8Array(12));met('brawl-cle-x',{iv:b64(iv),c:b64(await sub.encrypt({name:'AES-GCM',iv},K,enc.encode(v)))})}else met('brawl-cle-x',null);met('brawl-cle',null)}
const cleG=()=>cleGH||lit('brawl-cle');
window.porteCle={lit:cleG,met:rangeCle};
/* texte d'un fichier de données -> texte clair */
window.porteLis=async(t,nom)=>{let j;try{j=JSON.parse(t)}catch(_){return t}if(!j||j.x!==1)return t;if(!K)throw Error('données chiffrées');
  const z=await sub.decrypt({name:'AES-GCM',iv:oct(j.iv),additionalData:enc.encode(nom)},K,oct(j.c));return new Response(new Blob([z]).stream().pipeThrough(new DecompressionStream('gzip'))).text()};
const A32='ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
const nouveauSecret=()=>[...crypto.getRandomValues(new Uint8Array(32))].map(x=>A32[x&31]).join('');
function de32(s){let b=0,n=0;const o=[];for(const c of s){b=b<<5|A32.indexOf(c);n+=5;if(n>=8){n-=8;o.push(b>>n&255);b&=(1<<n)-1}}return new Uint8Array(o)}
async function codeA(secret,pas){
  const m=new Uint8Array(8);new DataView(m.buffer).setUint32(4,pas);
  const k=await sub.importKey('raw',de32(secret),{name:'HMAC',hash:'SHA-1'},false,['sign']),h=new Uint8Array(await sub.sign('HMAC',k,m)),o=h[19]&15;
  return String(((h[o]&127)<<24|h[o+1]<<16|h[o+2]<<8|h[o+3])%1e6).padStart(6,'0')}
async function bonCode(secret,c){const p=Math.floor(Date.now()/3e4);for(const d of[0,-1,1])if(await codeA(secret,p+d)===c)return true;return false}

/* ---------- lecture du coffre : objet, null (pas d'accès créé) ou undefined (pas de réponse) ---------- */
const rien=c=>c&&!Object.keys(c).length;
const valide=c=>c&&(c.v===1||c.v===2&&c.k&&c.pub)&&c.n>=6e5&&c.sel&&c.iv&&c.c;
async function cherche(){
  const cle=cleG();
  for(const h of[cle&&{Authorization:'Bearer '+cle},{}])if(h)try{
    const q=await fetch(LIRE[0],{headers:{Accept:'application/vnd.github.raw+json',...h},cache:'no-store'});
    if(q.ok){const j=await q.json();if(valide(j))return j;if(rien(j))return null}
    if(q.status===404)return null}catch(_){}
  try{const q=await fetch(LIRE[1],{cache:'no-store'});if(q.ok){const j=await q.json();if(valide(j))return j;if(rien(j))return null}if(q.status===404)return null}catch(_){}
}
/* ---------- session de l'appareil ---------- */
const passe=()=>{for(const s of[localStorage,sessionStorage]){const p=lit('porte-ok',s);if(p&&coffre&&p.id===coffre.sel&&p.fin>Date.now()&&p.fin<=Date.now()+DUREE&&(coffre.v===1||p.k))return p}return null};
const donne=async k=>{await prendK(k);met('porte-ok',{id:coffre.sel,fin:Date.now()+DUREE,...k&&{k}})};
const sort=()=>{met('porte-ok',null);met('porte-ok',null,sessionStorage);H.classList.add('po-f');location.reload()};

/* ---------- habillage ---------- */
const st=document.createElement('style');st.textContent=`
html.po-f,html.po-f body{overflow:hidden}
html.po-f body>:not(.coffrage):not(#ciel){visibility:hidden!important}
.coffrage{--px:72%;--py:50%;--d:min(76vh,44vw,600px);position:fixed;inset:0;z-index:900;color:#fff;font:500 17px/1.5 Texte,system-ui,sans-serif;transform-origin:var(--px) var(--py);overflow:hidden}
.po-m{position:absolute;inset:0;background:radial-gradient(circle at var(--px) var(--py),#5a34e0 0,#3b1ba6 34%,#1d0a66 100%)}
.po-m::before{content:"";position:absolute;inset:0;background:repeating-conic-gradient(from 4deg at var(--px) var(--py),#ffffff12 0 9deg,#0000 9deg 20deg)}
.po-t .po-m{-webkit-mask:radial-gradient(circle at var(--px) var(--py),#0000 calc(var(--d)*.372),#000 calc(var(--d)*.374));mask:radial-gradient(circle at var(--px) var(--py),#0000 calc(var(--d)*.372),#000 calc(var(--d)*.374))}
.po-v{position:absolute;left:var(--px);top:var(--py);width:var(--d);height:var(--d);margin:calc(var(--d)/-2) 0 0 calc(var(--d)/-2);perspective:1500px;pointer-events:none}
.po-v svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible;display:block}
.po-p{position:absolute;inset:0;transform-origin:13% 50%}
.po-b{transform-box:view-box;transform-origin:200px 200px;transition:transform .32s cubic-bezier(.3,1.7,.5,1)}
.po-b g{transition:transform .32s cubic-bezier(.3,1.7,.5,1)}.po-b path{fill:#ffc917;transition:fill .2s}
.po-b.in g{transform:translateY(33px)}.po-b.in path{fill:#3df5a0}
.po-r{transform-origin:200px 200px;transition:transform .5s cubic-bezier(.2,1.5,.4,1)}
.po-c{stroke:#ffc917;fill:none;stroke-width:11;stroke-linecap:round;transform:rotate(-90deg);transform-origin:200px 200px;opacity:0;transition:opacity .5s,stroke .3s}
.coffrage[data-e=code] .po-c,.coffrage[data-e=qr] .po-c{opacity:1}.po-c.fin{stroke:#ff8b7a}
.po-q{animation:po-q .9s linear infinite}@keyframes po-q{to{transform:rotate(360deg)}}
.po-non .po-v{animation:po-n .42s}@keyframes po-n{20%{transform:translateX(-14px) rotate(-1.6deg)}45%{transform:translateX(12px) rotate(1.4deg)}70%{transform:translateX(-7px)}}
.po-non .po-b path{fill:#ff8b7a}
.po-z{position:absolute;inset:0;overflow:auto;display:grid;align-items:center;padding:32px clamp(18px,8vw,190px)}
.po-f1{width:min(460px,36vw);transition:opacity .25s,transform .25s}
.coffrage h1{font:400 clamp(44px,5.4vw,80px)/.98 Titre,Impact,sans-serif;letter-spacing:-.02em;margin:0 0 16px;text-shadow:0 .055em 0 #12063f;transform:rotate(-2deg);transform-origin:0 100%;text-wrap:balance}
.po-f1.pt h1{font-size:clamp(34px,3.6vw,52px)}
.coffrage p{margin:0 0 18px;max-width:44ch;color:#ded5ff}.coffrage p.po-k{color:#ffb9ae;font-weight:700;min-height:1.5em;margin:12px 0 0}
.coffrage label{display:block;font-weight:700;margin-bottom:14px}
.coffrage input:not([type=checkbox]){display:block;width:100%;margin-top:6px;min-height:52px;padding:0 16px;font:600 18px/1 Texte,system-ui,sans-serif;color:#fff;background:#12063f;border:3px solid #6a49e8;border-radius:12px;outline:0;transition:border-color .15s}
.coffrage input:not([type=checkbox]):focus{border-color:#ffc917}
.po-o{border:0;border-radius:12px;background:#ffc917;color:#12063f;font:400 21px/1 Titre,Impact,sans-serif;padding:16px 26px 17px;min-height:54px;box-shadow:0 6px 0 #12063f;cursor:pointer;transition:transform .1s,box-shadow .1s;text-decoration:none;display:inline-block}
.po-o:active{transform:translateY(4px);box-shadow:0 2px 0 #12063f}.po-o:disabled{opacity:.55;cursor:default}
.po-l{border:0;background:none;color:#ded5ff;text-decoration:underline;text-underline-offset:3px;font:inherit;padding:10px 0;min-height:44px;cursor:pointer}
.po-a{display:flex;flex-wrap:wrap;align-items:center;gap:8px 22px}
.coffrage :focus-visible{outline:4px solid #ffc917;outline-offset:3px}
.po-6{position:relative;display:grid;grid-template-columns:repeat(3,1fr) 4px repeat(3,1fr);gap:8px;margin:4px 0 0}
.po-6 i{display:grid;place-items:center;height:74px;border-radius:12px;background:#12063f;border:3px solid #6a49e8;font:400 36px/1 Titre,Impact,sans-serif;transition:border-color .15s,background .15s,color .15s}
.po-6 i:nth-of-type(4){grid-column:5}
.po-6 i.v{background:#3df5a0;border-color:#3df5a0;color:#12063f;animation:po-i .28s cubic-bezier(.3,1.8,.5,1)}@keyframes po-i{0%{transform:translateY(-14px) scale(.7)}}
.po-6 i.ici{border-color:#ffc917}.po-non .po-6 i{background:#ff8b7a;border-color:#ff8b7a;color:#12063f}
.po-6 input:not([type=checkbox]){position:absolute;inset:0;width:100%;height:100%;margin:0;padding:0;opacity:0;cursor:text;font-size:20px}
.po-qr{display:flex;gap:18px;align-items:center;margin-bottom:18px}.po-qr svg{width:176px;height:176px;flex:none;background:#fff;border-radius:12px;padding:10px;display:block}
.coffrage code{font:600 15px/1.5 ui-monospace,Menlo,Consolas,monospace;overflow-wrap:anywhere;color:#fff;user-select:all;-webkit-user-select:all}
.po-mob{display:none}
.po-ex .po-z{opacity:0;transition:opacity .2s;pointer-events:none}
.po-ex .po-r{transition:transform .75s cubic-bezier(.5,0,.2,1)}
.po-ex .po-p{animation:po-p .95s .62s cubic-bezier(.5,0,.25,1) forwards}@keyframes po-p{to{transform:rotateY(-112deg)}}
.po-ex.po-t{animation:po-e .75s 1.28s cubic-bezier(.6,0,.9,.6) forwards}@keyframes po-e{70%{opacity:1}to{transform:scale(7);opacity:0}}
#po-dx{margin-bottom:70px}#po-dx:hover svg{transform:scale(1.12)}@media (min-width:1280px){#po-dx{margin-bottom:78px}}
@media (max-width:820px),(max-aspect-ratio:1/1){.coffrage{--px:50%;--d:min(62vw,31vh,360px);--py:calc(var(--d)*.5 + 26px + env(safe-area-inset-top))}
.po-z{align-items:start;justify-items:center;padding:calc(var(--d) + 50px + env(safe-area-inset-top)) 20px 28px}.po-f1{width:min(420px,100%)}.coffrage h1,.po-f1.pt h1{font-size:clamp(34px,10vw,52px);margin-bottom:12px}
.po-6{gap:6px}.po-6 i{height:62px;font-size:30px}.po-ls .po-v{opacity:.98}}
@media (max-width:820px) and (pointer:coarse){.po-mob{display:block}.po-qr svg{display:none}}
@media (max-height:640px) and (min-aspect-ratio:1/1){.po-z{padding-block:16px}.coffrage h1{font-size:38px}.po-6 i{height:56px}}
@media (prefers-reduced-motion:reduce){.coffrage *{animation:none!important;transition:none!important}.po-ex{opacity:0;transition:opacity .3s!important}}`;
document.head.append(st);

const verrou=k=>`<g class="po-b" style="transform:rotate(${k*60+30}deg)"><g><path d="M184 6h32a7 7 0 0 1 7 7v53h-46V13a7 7 0 0 1 7-7z"/><path d="M190 14h7v44h-7z" style="fill:#ffffff66"/></g></g>`;
const cadre=()=>`<svg viewBox="0 0 400 400" aria-hidden="true"><circle cx="200" cy="206" r="172" fill="none" stroke="#12063f" stroke-width="52"/><circle cx="200" cy="200" r="172" fill="none" stroke="#6a49e8" stroke-width="44"/><circle cx="200" cy="200" r="192" fill="none" stroke="#8d70ff" stroke-width="4"/><circle cx="200" cy="200" r="150" fill="none" stroke="#12063f" stroke-width="6"/>${[...Array(12)].map((_,i)=>`<circle cx="200" cy="28" r="6" fill="#12063f" transform="rotate(${i*30+15} 200 200)"/>`).join('')}</svg>`;
const battant=()=>`<svg viewBox="0 0 400 400" aria-hidden="true">${[0,1,2,3,4,5].map(verrou).join('')}<circle cx="200" cy="200" r="148" fill="#2b0f86"/><circle cx="200" cy="200" r="148" fill="none" stroke="#12063f" stroke-width="6"/><path d="M74 158a133 133 0 0 1 252 0" fill="none" stroke="#7d5cf5" stroke-width="7" stroke-linecap="round" opacity=".7"/><circle cx="200" cy="200" r="116" fill="#1d0a66" stroke="#12063f" stroke-width="5"/><circle class="po-c" cx="200" cy="200" r="104" pathLength="100" stroke-dasharray="100 100"/><g class="po-r">${[0,72,144,216,288].map(a=>`<g transform="rotate(${a} 200 200)"><path d="M191 200V124h18v76z" fill="#12063f" transform="translate(0 5)"/><path d="M191 200V122h18v78z" fill="#e0a800"/><circle cx="200" cy="121" r="17" fill="#ffc917" stroke="#12063f" stroke-width="5"/></g>`).join('')}<circle cx="200" cy="200" r="40" fill="#ffc917" stroke="#12063f" stroke-width="6"/><circle cx="200" cy="200" r="24" fill="#e0a800"/><path d="M189 187h22v6h5v4a8 8 0 0 1-7 7 9 9 0 0 1-6 4v4h6v6h-18v-6h6v-4a9 9 0 0 1-6-4 8 8 0 0 1-7-7v-4h5z" fill="#12063f"/></g></svg>`;

/* ---------- scène ---------- */
let tour=0,horloge=0;
const $=s=>O.querySelector(s),roue=d=>{tour+=d;$('.po-r').style.transform=`rotate(${tour}deg)`};
const verrous=n=>O.querySelectorAll('.po-b').forEach((b,i)=>b.classList.toggle('in',i<n));
const tourne=b=>$('.po-r').classList.toggle('po-q',b);
function dresse(){
  if(O)return;H.classList.add('po-f');
  O=document.createElement('div');O.className='coffrage';O.setAttribute('role','dialog');O.setAttribute('aria-modal','true');O.setAttribute('aria-label','Connexion');
  O.innerHTML=`<div class="po-m"></div><div class="po-v">${cadre()}<div class="po-p">${battant()}</div></div><div class="po-z"></div>`;
  O.addEventListener('keydown',v=>v.stopPropagation());document.body.append(O)}
function ecran(e,html){dresse();O.dataset.e=e;clearInterval(horloge);verrous(0);tourne(false);
  $('.po-z').innerHTML=`<form class="po-f1${e==='qr'||e==='neuf'?' pt':''}" novalidate>${html}<p class="po-k" role="alert"></p></form>`;$('.po-z').scrollTop=0;
  const f=$('form');f.onsubmit=v=>v.preventDefault();return f}
const dit=t=>{$('.po-k').textContent=t||''};
async function non(t){tourne(false);O.classList.add('po-non');dit(t);await dodo(calme.matches?0:430);O.classList.remove('po-non')}
function retire(){O&&O.remove();O=null;H.classList.remove('po-f')}
async function entre(){
  clearInterval(horloge);ouvre();verrous(6);O.classList.add('po-ex');tourne(false);roue(420);document.activeElement&&document.activeElement.blur();
  if(calme.matches){H.classList.remove('po-f');await dodo(300)}
  else{await dodo(620);O.classList.add('po-t');H.classList.remove('po-f');dispatchEvent(new Event('resize'));await dodo(1430)}
  retire();pied()}
/* anneau : temps restant avant que le code change */
function compte(){const c=$('.po-c');const g=()=>{const s=30-Date.now()/1e3%30;c.style.strokeDashoffset=100-s/30*100;c.classList.toggle('fin',s<6)};g();horloge=setInterval(g,200)}
/* six cases, un verrou par chiffre */
const CASES='<div class="po-6"><i></i><i></i><i></i><i></i><i></i><i></i><input id="po-code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" pattern="[0-9]*" aria-label="Code à 6 chiffres"></div>';
function cases(fini){const i=$('#po-code'),L=[...O.querySelectorAll('.po-6 i')];let pris=false,avant=0;
  const peint=()=>{const v=i.value;L.forEach((c,k)=>{c.textContent=v[k]||'';c.classList.toggle('v',k<v.length);c.classList.toggle('ici',k===Math.min(v.length,5)&&document.activeElement===i)});verrous(v.length);if(v.length!==avant)roue((v.length-avant)*30);avant=v.length};
  i.oninput=async()=>{i.value=i.value.replace(/\D/g,'').slice(0,6);if(i.value)dit('');peint();if(i.value.length===6&&!pris){pris=true;i.readOnly=true;tourne(true);await fini(i.value);if(O&&i.isConnected){i.readOnly=false;i.value='';peint();i.focus()}pris=false}};
  i.onfocus=i.onblur=peint;i.onclick=()=>i.setSelectionRange(6,6);i.focus();peint()}

/* ---------- connexion ---------- */
function attente(){const e=lit('porte-essais')||{n:0,t:0},r=e.n>=5?Math.ceil((e.t+3e4-Date.now())/1e3):0;return r>0?r:0}
const rate=()=>{const e=lit('porte-essais')||{n:0};met('porte-essais',{n:e.n+1,t:Date.now()})};
function connexion(mfa){mfa=mfa===true;
  const f=ecran('id',`${mfa?'<h1>C’est bien toi&nbsp;?</h1><p>Retape ton mot de passe, puis un code, pour afficher ta clé MFA.</p>':'<h1>Qui va là&nbsp;?</h1><p>Connecte-toi pour ouvrir ta route des trophées.</p>'}
<label>Identifiant<input id="po-u" name="username" autocomplete="username" autocapitalize="none" spellcheck="false" required></label>
<label>Mot de passe<input id="po-m" name="password" type="password" autocomplete="current-password" required></label>
<div class="po-a"><button class="po-o">Continuer</button>${mfa?'<button type="button" class="po-l">Annuler</button>':''}</div>`);
  if(mfa)$('.po-l').onclick=()=>retire();
  $('#po-u').focus();f.oninput=()=>roue(24);
  f.onsubmit=async v=>{v.preventDefault();const u=$('#po-u').value,m=$('#po-m').value,b=$('.po-o');
    if(!u.trim()||!m)return non('Remplis ton identifiant et ton mot de passe.');
    const a=attente();if(a)return non(`Trop d’essais. Réessaie dans ${a} secondes.`);
    b.disabled=true;dit('');tourne(true);const d=await decoffre(u,m);b.disabled=false;
    if(!d){rate();$('#po-m').value='';$('#po-m').focus();return non('Identifiant ou mot de passe incorrect.')}
    second(d,u,m,mfa)}}
function second(d,u,m,mfa){
  ecran('code',`<h1>Plus que 6&nbsp;chiffres</h1><p>Ouvre ton appli d’authentification et tape le code «&nbsp;Route des trophées&nbsp;». Chaque chiffre retire un verrou.</p>${CASES}<div class="po-a"><button type="button" class="po-l">Revenir au mot de passe</button></div>`);
  $('.po-l').onclick=()=>connexion(mfa);compte();
  cases(async c=>{const a=attente();if(a)return non(`Trop d’essais. Réessaie dans ${a} secondes.`);
    await dodo(calme.matches?0:350);
    if(await bonCode(d.s,c)){met('porte-essais',null);clearInterval(horloge);if(mfa)return montre(d);
      if(coffre.v===1&&cleG()){dit('Code bon. Je renforce ton accès, une seule fois. Garde la page ouverte.');const n=await ferme(u,m,d.s);if(!await enregistre(n)){await donne(await cleDonnees({p:n.p},coffre));return entre()}}
      await donne(coffre.v===2?await cleDonnees(d,coffre):null);await entre()}
    else{rate();await non('Ce code n’est pas bon. Prends celui affiché en ce moment.')}})}

/* ---------- création de l'accès ---------- */
function creation(){
  const change=!!coffre;
  const f=ecran('neuf',`<h1>${change?'Change ton accès':'Crée ton accès'}</h1><p>C’est lui qui chiffre tes données : prends une phrase de 4 ou 5 mots au hasard, que tu n’utilises nulle part ailleurs. Il ne quitte pas cet appareil.</p>
<label>Identifiant<input id="po-u" name="username" autocomplete="username" autocapitalize="none" spellcheck="false" maxlength="40"></label>
<label>Mot de passe, ${MIN} caractères au moins<input id="po-m" name="password" type="password" autocomplete="new-password"></label>
<label>Encore une fois<input id="po-m2" name="password2" type="password" autocomplete="new-password"></label>
<div class="po-a"><button class="po-o">Continuer</button><button type="button" class="po-l">${change?'Annuler':'Plus tard'}</button></div>`);
  $('#po-u').focus();f.oninput=()=>roue(24);$('.po-l').onclick=()=>{retire();ouvre();pied()};
  f.onsubmit=v=>{v.preventDefault();const u=$('#po-u').value.trim(),m=$('#po-m').value;
    if(!u)return non('Choisis un identifiant.');if(m.length<MIN)return non(`Il faut au moins ${MIN} caractères.`);if(new Set(m).size<7)return non('Ce mot de passe est trop simple.');
    if(m.toLowerCase().includes(u.toLowerCase())&&u.length>3)return non('Ne mets pas ton identifiant dans le mot de passe.');
    if(m!==$('#po-m2').value)return non('Les deux mots de passe sont différents.');appli(u,m)}}
const FICHE=s=>`<p class="po-mob"><a class="po-o">Ajouter à mon appli</a></p><div class="po-qr"><span class="po-qi"></span><div>Ou recopie cette clé&nbsp;:<br><code>${s.match(/.{4}/g).join(' ')}</code><br><button type="button" class="po-l" id="po-cp">Copier la clé</button></div></div>`;
async function fiche(u,s){
  const url=`otpauth://totp/${encodeURIComponent('Route des trophées')}:${encodeURIComponent(u)}?secret=${s}&issuer=${encodeURIComponent('Route des trophées')}&algorithm=SHA1&digits=6&period=30`;
  $('.po-mob a').href=url;
  $('#po-cp').onclick=async v=>{try{await navigator.clipboard.writeText(s);v.target.textContent='Clé copiée'}catch(_){v.target.textContent='Sélectionne-la à la main'}};
  if(!window.qrcode)await new Promise(r=>{const x=document.createElement('script');x.src='qr.js';x.onload=x.onerror=r;document.head.append(x)});
  if(O&&$('.po-qi')&&window.qrcode){const q=qrcode(0,'M');q.addData(url);q.make();$('.po-qi').innerHTML=q.createSvgTag({cellSize:4,margin:0,scalable:true})}}
/* même clé sur un autre appareil ; l'écran se referme seul au bout de 2 minutes */
function montre(d){
  const f=ecran('cle',`<h1>Ta clé MFA</h1><p>Colle-la dans ton gestionnaire de mots de passe, au champ «&nbsp;code à usage unique&nbsp;» ou «&nbsp;TOTP&nbsp;». Il donnera les mêmes codes que ton téléphone, qui continue de marcher.</p>${FICHE(d.s)}<div class="po-a"><button class="po-o">Terminé</button></div>`);
  f.classList.add('pt');verrous(6);fiche(d.u,d.s);const t=setTimeout(()=>f.isConnected&&retire(),12e4);f.onsubmit=v=>{v.preventDefault();clearTimeout(t);retire()}}
async function appli(u,m){
  const s=nouveauSecret();
  ecran('qr',`<h1>Relie ton téléphone</h1><p>Scanne ce code avec Mots de passe d’Apple, Google Authenticator ou Microsoft Authenticator, puis tape les 6 chiffres.</p>
${FICHE(s)}${CASES}<div class="po-a"><button type="button" class="po-l" id="po-re">Revenir</button></div>`);
  $('#po-re').onclick=creation;await fiche(u,s);
  compte();
  cases(async c=>{if(!await bonCode(s,c))return non('Ce code n’est pas bon. Prends celui affiché en ce moment.');
    clearInterval(horloge);dit('Code bon. J’enregistre ton accès, garde la page ouverte.');
    const n=await ferme(u,m,s),err=await enregistre(n);if(err)return non(err);await donne(await cleDonnees({p:n.p},coffre));await entre()})}
async function enregistre(C){
  const cle=cleG();if(!cle)return'Il manque ta clé GitHub sur cet appareil. Ajoute-la dans « Réglage du bouton actualiser ».';
  let q;try{q=await fetch(ECRIRE,{method:'POST',headers:{Authorization:'Bearer '+cle,Accept:'application/vnd.github+json'},body:JSON.stringify({ref:'main',inputs:{coffre:JSON.stringify(C)}})})}catch(_){return'GitHub ne répond pas. Vérifie ta connexion et retape un code.'}
  if(!q.ok)return[401,403,404].includes(q.status)?'GitHub refuse ta clé. Remplace-la dans « Réglage du bouton actualiser ».':`GitHub a répondu ${q.status}. Retape un code dans un instant.`;
  for(const fin=Date.now()+12e4;Date.now()<fin;){await dodo(3000);const r=await cherche();if(r&&r.sel===C.sel){coffre=r;met('porte-coffre',r);met('porte-abs',null);return''}}
  return'GitHub n’a pas confirmé l’enregistrement. Retape un code pour réessayer.'}

/* ---------- bas de page ---------- */
function pied(){let b=document.getElementById('po-dx');
  if(coffre&&!b){b=document.createElement('button');b.id='po-dx';b.className='raf';b.title='Me déconnecter';b.setAttribute('aria-label','Me déconnecter');b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 0 1 7 0v3"/></svg>';b.onclick=sort;document.body.append(b)}
  else if(!coffre&&b)b.remove();
  const p=document.getElementById('po-pied');if(!p)return;
  p.innerHTML=coffre?'<button class="lk" data-po="sort">Me déconnecter</button> <button class="lk" data-po="mfa">Afficher ma clé MFA</button> <button class="lk" data-po="neuf">Changer mon accès</button>':'<button class="lk" data-po="neuf">Protéger la page par un mot de passe</button>';
  p.onclick=v=>{const a=v.target.dataset.po;if(a==='sort')sort();if(a==='mfa')connexion(true)
    if(a==='neuf'){if(!cleG()&&window.reglage)return window.reglage('Il faut d’abord ta clé GitHub sur cet appareil.');creation()}}}

/* au bout de 8 heures, la porte se referme, même si la page est restée ouverte */
const garde=()=>{if(coffre&&!O&&!passe())sort()};setInterval(garde,20000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)garde()});
/* ---------- départ ---------- */
const pret=f=>document.body&&document.readyState!=='loading'?f():addEventListener('DOMContentLoaded',f,{once:true});
async function verifie(){const c=await cherche();if(c===undefined)return c;
  if(c){met('porte-coffre',c);met('porte-abs',null)}else{met('porte-coffre',null);met('porte-abs',Date.now())}
  return c}
function panne(){const f=ecran('id','<h1>Pas de réponse</h1><p>Je n’arrive pas à lire ton accès. Vérifie ta connexion.</p><div class="po-a"><button class="po-o">Réessayer</button></div>');
  f.onsubmit=async v=>{v.preventDefault();$('.po-o').disabled=true;tourne(true);suite(await verifie())}}
function suite(c){if(c===undefined)return panne();coffre=c;
  if(c){const p=passe();return p?prendK(p.k).then(()=>{retire();ouvre();pied()}):connexion()}
  if(cleG()&&!lit('porte-vu')){met('porte-vu',1);return creation()}
  retire();ouvre();pied()}
if(!sub){pret(()=>{ouvre()});return}
if(coffre&&passe()){prendK(passe().k).then(()=>{ouvre();pret(pied);const s=coffre.sel;return verifie().then(c=>{if(c===undefined||coffre.sel!==s)return;if(c&&c.sel!==s)return sort();coffre=c;pret(pied)})})}
else if(lit('porte-ok')){met('porte-ok',null);met('porte-ok',null,sessionStorage);depart()}
else depart();
function depart(){if(coffre){H.classList.add('po-f');pret(connexion);verifie().then(c=>{if(c===undefined||c&&c.sel===coffre.sel)return;pret(()=>suite(c))})}
else{H.classList.add('po-f');verifie().then(c=>pret(()=>suite(c)))}}
})();
