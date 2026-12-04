const initialReports=[
 {id:'r1',type:'Blocked curb ramp',place:'Market St & 5th St',note:'Delivery van blocking the curb cut on the south side.',time:2,reporter:'A. Morgan',status:'active',severity:'High',lat:37.7837,lng:-122.4080,icon:'↗'},
 {id:'r2',type:'Broken elevator',place:'Powell St Station',note:'Elevator at the Powell entrance is out of service.',time:18,reporter:'R. Kim',status:'active',severity:'Critical',lat:37.7844,lng:-122.4079,icon:'↕'},
 {id:'r3',type:'Construction obstruction',place:'Van Ness Ave & Hayes St',note:'Sidewalk narrowed; temporary ramp is available.',time:37,reporter:'S. Patel',status:'active',severity:'Medium',lat:37.7770,lng:-122.4192,icon:'⚒'},
 {id:'r4',type:'Blocked curb ramp',place:'Embarcadero Station',note:'Ramp is clear again. Verified by a nearby commuter.',time:64,reporter:'J. Diaz',status:'verified',severity:'Low',lat:37.7929,lng:-122.3968,icon:'↗'},
 {id:'r5',type:'Missing tactile paving',place:'Union Square',note:'Tactile tiles at the east crossing are damaged.',time:89,reporter:'T. Chen',status:'active',severity:'Medium',lat:37.7879,lng:-122.4074,icon:'⠿'}
];
const key='accesspulse-reports-v1';
let reports;
try{reports=JSON.parse(localStorage.getItem(key))||initialReports}catch{reports=initialReports}
let filter='all',mapCat='all',showAll=false,realtimeConnected=false,leafMap=null,markerLayer=null,userMarker=null,userCoords=null;
const $=s=>document.querySelector(s);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function save(){localStorage.setItem(key,JSON.stringify(reports))}
function getMinutesAgo(r){
  if(typeof r.created_at==='number'){
    return Math.max(0,Math.floor((Date.now()/1000-r.created_at)/60));
  }
  return r.time||0;
}
function ago(n){return n<1?'just now':n<60?`${n} min ago`:`${Math.floor(n/60)} hr ago`}
function cls(r){return r.type.includes('elevator')?'elevator':r.type.includes('tactile')?'tactile':r.type.includes('construction')?'construction':''}
function catOf(r){
  const t=(r.type||'').toLowerCase();
  if(t.includes('elevator'))return 'elevator';
  if(t.includes('construction'))return 'construction';
  if(t.includes('tactile'))return 'tactile';
  return 'ramp';
}

function initMap(){
  const host=$('#leaflet-map');
  if(!host||typeof L==='undefined'||leafMap)return;
  leafMap=L.map(host,{zoomControl:true}).setView([37.7845,-122.4085],14);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
    attribution:'&copy; OpenStreetMap contributors',
    maxZoom:19
  }).addTo(leafMap);
  markerLayer=L.layerGroup().addTo(leafMap);
}

function renderMarkers(){
  initMap();
  if(!leafMap||!markerLayer)return;
  markerLayer.clearLayers();
  const visible=reports.filter(r=>mapCat==='all'||catOf(r)===mapCat);
  visible.forEach(r=>{
    const lat=r.lat||37.7837,lng=r.lng||-122.4080;
    const active=r.status==='active';
    const cat=catOf(r);
    const color=active?(cat==='elevator'?'#746da3':cat==='construction'?'#d8a844':cat==='tactile'?'#2b7a78':'#e1775c'):'#4f9b72';
    const marker=L.circleMarker([lat,lng],{
      radius:active?10:8,
      color:'#ffffff',
      weight:3,
      fillColor:color,
      fillOpacity:0.95
    });
    const sev=r.severity||'Medium';
    marker.bindPopup(`<strong>${esc(r.type)}</strong><br>${esc(r.place)}<br><small>${active?'Needs attention':'Resolved'} · ${esc(sev)} severity</small>${r.note?`<br><small>${esc(r.note)}</small>`:''}`);
    marker.on('click',()=>{
      const el=document.querySelector(`[data-aicheck="${r.id}"]`);
      if(el){
        const card=el.closest('.report-item');
        card.scrollIntoView({behavior:'smooth',block:'center'});
        card.style.background='#f3f8f3';
        setTimeout(()=>card.style.background='',1400);
      }
    });
    marker.addTo(markerLayer);
  });
}

function renderInsights(){
  const sevCounts={Critical:0,High:0,Medium:0,Low:0};
  const sevColors={Critical:'#dc2626',High:'#e1775c',Medium:'#d8a844',Low:'#4f9b72'};
  reports.forEach(r=>{
    const s=sevCounts[r.severity]!==undefined?r.severity:'Medium';
    sevCounts[s]++;
  });
  const total=Math.max(1,reports.length);
  const sevHost=$('#severity-bars');
  if(sevHost){
    sevHost.innerHTML=Object.entries(sevCounts).map(([label,count])=>{
      const pct=Math.round((count/total)*100);
      return `<div class="sev-row"><span>${label}</span><div class="sev-track"><div class="sev-fill" style="width:${pct}%;background:${sevColors[label]}"></div></div><strong>${count}</strong></div>`;
    }).join('');
  }

  const areas=[
    {name:'Powell St / Downtown',match:'Powell',note:'Transit elevator access'},
    {name:'Market St / SOMA',match:'Market',note:'Curb cuts & sidewalk flow'},
    {name:'Union Square',match:'Union',note:'Tactile paving & crossings'},
    {name:'Van Ness / Civic Center',match:'Van Ness',note:'Construction detours'},
    {name:'Embarcadero Waterfront',match:'Embarcadero',note:'Station ramps & paths'}
  ];
  const penalty={Critical:28,High:18,Medium:11,Low:5};
  let sumScore=0;
  const areaRows=areas.map(a=>{
    let score=92;
    const areaReports=reports.filter(r=>(r.place||'').includes(a.match));
    areaReports.forEach(r=>{
      if(r.status==='active')score-=penalty[r.severity||'Medium']||10;
      else score+=3;
    });
    score=Math.max(25,Math.min(98,score));
    sumScore+=score;
    const ringCls=score>=75?'':score>=55?'mid':'low';
    const activeIssue=areaReports.find(r=>r.status==='active');
    return `<div class="score-row"><span class="score-ring ${ringCls}">${score}</span><div class="score-info"><strong>${a.name}</strong><small>${activeIssue?esc(activeIssue.type):a.note}</small></div></div>`;
  });
  const scoreHost=$('#neighborhood-scores');
  if(scoreHost)scoreHost.innerHTML=areaRows.join('');
  const avgEl=$('#avg-score-stat');
  if(avgEl)avgEl.textContent=Math.round(sumScore/areas.length);
}

function render(){
  const active=reports.filter(r=>r.status==='active'),resolved=reports.filter(r=>r.status==='verified');
  $('#active-stat').textContent=active.length;
  $('#resolved-stat').textContent=resolved.length;
  if($('#total-stat'))$('#total-stat').textContent=reports.length;
  if($('#resolution-rate'))$('#resolution-rate').textContent=`${reports.length?Math.round((resolved.length/reports.length)*100):0}% rate`;

  const filtered=reports.filter(r=>filter==='all'||(filter==='active'?r.status==='active':r.status==='verified'));
  const visible=showAll?filtered:filtered.slice(0,5);
  $('#report-list').innerHTML=visible.map(r=>{
    const sev=r.severity||'Medium';
    return `<article class="report-item"><span class="type-icon ${cls(r)}">${r.icon||'◉'}</span><p class="report-title">${esc(r.type)} <span class="sev-pill sev-${esc(sev)}">${esc(sev)}</span></p><p class="report-place">${esc(r.place)}</p><div class="report-meta"><span class="status ${r.status==='verified'?'verified':''}">${r.status==='verified'?'RESOLVED':'NEEDS ATTENTION'}</span><span>·</span><span>${ago(getMinutesAgo(r))}</span><span>·</span><span>${esc(r.reporter)}</span>${r.status==='active'?`<button class="verify-button" data-verify="${r.id}">✓ Verify fixed</button>`:''}<button class="ai-check-btn" data-aicheck="${r.id}">✦ AI Check</button></div></article>`;
  }).join('')||'<p class="empty-state">No reports in this view yet.</p>';
  $('#showing-count').textContent=`Showing ${visible.length} of ${filtered.length} reports`;
  $('#show-more').textContent=showAll?'Show fewer ↑':'Show all reports →';
  renderMarkers();
  renderInsights();
  document.querySelectorAll('[data-verify]').forEach(b=>b.onclick=()=>verify(b.dataset.verify));
  document.querySelectorAll('[data-aicheck]').forEach(b=>b.onclick=()=>prefillAiCheck(b.dataset.aicheck));
}

function toast(s){
  const t=$('#toast');
  t.textContent=s;
  t.classList.add('visible');
  clearTimeout(window.toastTimer);
  window.toastTimer=setTimeout(()=>t.classList.remove('visible'),2600);
}
function applyServerReports(serverReports){
  if(!Array.isArray(serverReports))return;
  reports=serverReports;
  save();
  render();
  const foot=$('.map-foot span');
  if(foot)foot.innerHTML=`<b class="online-dot"></b> ${realtimeConnected?'Live sync · Updated just now':'Updated just now'}`;
}
async function loadReportsFromServer(){
  try{
    const res=await fetch('/api/reports');
    if(!res.ok)throw new Error('offline');
    const data=await res.json();
    if(data.ok&&Array.isArray(data.reports))applyServerReports(data.reports);
  }catch{}
}
function connectRealtimeStream(){
  if(typeof EventSource==='undefined')return;
  try{
    const es=new EventSource('/api/events');
    es.onopen=()=>{
      realtimeConnected=true;
      const foot=$('.map-foot span');
      if(foot)foot.innerHTML='<b class="online-dot"></b> Live sync connected';
    };
    es.addEventListener('reports',e=>{
      try{applyServerReports(JSON.parse(e.data))}catch{}
    });
    es.onerror=()=>{realtimeConnected=false};
  }catch{}
}
async function verify(id){
  try{
    const res=await fetch(`/api/reports/${encodeURIComponent(id)}/verify`,{method:'POST'});
    if(res.ok){
      const data=await res.json();
      if(data.reports)applyServerReports(data.reports);
      toast('Thanks for verifying! Synced in real time.');
      return;
    }
  }catch{}
  const r=reports.find(x=>x.id===id);
  if(!r)return;
  r.status='verified';r.time=0;r.created_at=Date.now()/1000;save();render();
  toast('Thanks for verifying! The route is marked clear.');
}

$('#report-form').addEventListener('submit',async e=>{
  e.preventDefault();
  const type=$('#issue-type').value,rawPlace=$('#issue-place').value,note=$('#issue-note').value.trim(),severity=$('#issue-severity')?.value||'Medium';
  const useGps=rawPlace==='Current location'&&userCoords;
  const place=useGps?`Current location (${userCoords.lat.toFixed(4)}, ${userCoords.lng.toFixed(4)})`:rawPlace;
  const payload={type,place,note,severity,reporter:getCurrentUser()?.name||'You'};
  if(useGps){payload.lat=userCoords.lat;payload.lng=userCoords.lng}
  try{
    const res=await fetch('/api/reports',{
      method:'POST',
      headers:{'Content-Type':'application/json',...(getAuthToken()?{Authorization:`Bearer ${getAuthToken()}`}:{})},
      body:JSON.stringify(payload)
    });
    if(res.ok){
      const data=await res.json();
      if(data.reports)applyServerReports(data.reports);
      $('#report-dialog').close();
      e.target.reset();
      toast('Report shared in real time. Everyone connected can see it now.');
      document.querySelector('#reports').scrollIntoView({behavior:'smooth'});
      return;
    }
  }catch{}
  const latlng={'Market St & 5th St':[37.7837,-122.4080],'Powell St Station':[37.7844,-122.4079],'Union Square':[37.7879,-122.4074],'Van Ness Ave & Hayes St':[37.7770,-122.4192],'Embarcadero Station':[37.7929,-122.3968],'Other nearby location':[37.7815,-122.4125]}[place]||[37.7815,-122.4125];
  reports.unshift({id:'r'+Date.now(),type,place,note,severity,lat:latlng[0],lng:latlng[1],time:0,created_at:Date.now()/1000,reporter:getCurrentUser()?.name||'You',status:'active',icon:type.includes('elevator')?'↕':type.includes('construction')?'⚒':type.includes('tactile')?'⠿':'↗'});
  save();render();$('#report-dialog').close();e.target.reset();
  toast('Report shared. Neighbors can see it now.');
  document.querySelector('#reports').scrollIntoView({behavior:'smooth'});
});

document.querySelectorAll('#map-cat-pills .cat-pill').forEach(btn=>{
  btn.onclick=()=>{
    mapCat=btn.dataset.cat||'all';
    document.querySelectorAll('#map-cat-pills .cat-pill').forEach(x=>x.classList.toggle('active',x===btn));
    renderMarkers();
  };
});

document.querySelectorAll('.report-open').forEach(b=>b.onclick=()=>$('#report-dialog').showModal());
$('#filter-button').onclick=()=>$('#filter-menu').classList.toggle('hidden');
$('#filter-menu').onclick=e=>{if(e.target.dataset.filter){filter=e.target.dataset.filter;$('#filter-button').innerHTML=`${e.target.textContent}<span>⌄</span>`;$('#filter-menu').classList.add('hidden');render()}};
$('#show-more').onclick=()=>{showAll=!showAll;render()};
$('#map-all').onclick=()=>$('#reports').scrollIntoView({behavior:'smooth'});
$('#locate').onclick=()=>{if(leafMap)leafMap.setView([37.7845,-122.4085],14)};
function relocateToCurrentPosition(onDone){
  if(!navigator.geolocation){
    toast('Geolocation is not supported by your browser.');
    return;
  }
  toast('Locating your current position…');
  navigator.geolocation.getCurrentPosition(pos=>{
    const lat=pos.coords.latitude,lng=pos.coords.longitude;
    userCoords={lat,lng};
    initMap();
    if(leafMap){
      leafMap.setView([lat,lng],15);
      if(userMarker)leafMap.removeLayer(userMarker);
      userMarker=L.circleMarker([lat,lng],{
        radius:9,color:'#ffffff',weight:3,fillColor:'#2563eb',fillOpacity:1
      }).addTo(leafMap).bindPopup('<strong>You are here</strong><br><small>Current GPS location</small>').openPopup();
    }
    const areaLabel=$('#area-label');
    if(areaLabel)areaLabel.textContent=`Near you (${lat.toFixed(3)}, ${lng.toFixed(3)})`;
    toast('Map centered on your current location.');
    if(typeof onDone==='function')onDone(userCoords);
  },err=>{
    toast(err.code===1?'Location permission denied. Allow location access in your browser.':'Could not determine your location.');
  },{enableHighAccuracy:true,timeout:10000});
}
$('#relocate-me').onclick=()=>relocateToCurrentPosition();
if($('#area-locate-btn'))$('#area-locate-btn').onclick=()=>relocateToCurrentPosition();
$('#issue-place').addEventListener('change',e=>{
  if(e.target.value==='Current location'&&!userCoords){
    relocateToCurrentPosition();
  }
});
$('#report-dialog').addEventListener('click',e=>{if(e.target.id==='report-dialog')e.target.close()});

$('#quick-ask-form').addEventListener('submit',e=>{
  e.preventDefault();
  const q=$('#quick-ask-input').value.trim();
  if(!q)return;
  $('#ai-route-question').value=q;
  $('#ai-tools').scrollIntoView({behavior:'smooth',block:'start'});
  $('#ai-route-form').dispatchEvent(new Event('submit',{cancelable:true,bubbles:true}));
});

async function checkAiHealth(){
  const badge=$('#ai-backend-status');
  if(!badge)return;
  try{
    const res=await fetch('/health');
    if(!res.ok)throw new Error('offline');
    const data=await res.json();
    if(data.gemini_configured){
      badge.textContent='Gemini ready';
      badge.className='ai-status-pill ready';
    }else{
      badge.textContent='API key needed (.env)';
      badge.className='ai-status-pill warn';
    }
  }catch{
    badge.textContent='Run uvicorn for AI';
    badge.className='ai-status-pill warn';
  }
}

function prefillAiCheck(id){
  const r=reports.find(x=>x.id===id);
  if(!r)return;
  $('#ai-verify-subject').value=`${r.type} — ${r.place}`;
  $('#ai-verify-claims').value=r.note||`${r.type} at ${r.place} (${r.status==='verified'?'marked resolved':'needs attention'})`;
  $('#ai-verify-card').scrollIntoView({behavior:'smooth',block:'center'});
  $('#ai-verify-source').focus();
  toast('Prefilled AI Evidence Check from report.');
}

function renderAiOutput(el,isError,badges,bodyText,noteText){
  el.classList.remove('hidden','error');
  if(isError)el.classList.add('error');
  const badgeHtml=badges.length?`<div class="ai-meta">${badges.map(b=>`<span class="ai-badge">${esc(b)}</span>`).join('')}</div>`:'';
  const noteHtml=noteText?`<p class="ai-note">${esc(noteText)}</p>`:'';
  el.innerHTML=`${badgeHtml}<p class="ai-text">${esc(bodyText)}</p>${noteHtml}`;
}

document.querySelectorAll('.chip-btn:not(#mode-login):not(#mode-register)').forEach(btn=>{
  btn.onclick=()=>{
    $('#ai-route-question').value=btn.dataset.prompt||'';
    $('#ai-route-question').focus();
  };
});

$('#ai-sample-btn').onclick=()=>{
  $('#ai-verify-subject').value='Broken elevator — Powell St Station';
  $('#ai-verify-claims').value='Elevator at the Powell entrance is out of service.';
  $('#ai-verify-source').value='BART Elevator Status Alert: Powell St Station street-to-concourse elevator is out of service until further notice due to mechanical repair. Passengers needing elevator access may use Montgomery St or Civic Center stations.';
  toast('Loaded sample transit alert.');
};

$('#ai-route-form').addEventListener('submit',async e=>{
  e.preventDefault();
  const question=$('#ai-route-question').value.trim();
  const btn=$('#ai-route-submit');
  const out=$('#ai-route-output');
  if(!question)return;
  btn.disabled=true;
  btn.textContent='Routing…';
  try{
    const res=await fetch('/api/route-assistant',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question,reports})
    });
    const data=await res.json();
    if(data.ok){
      renderAiOutput(out,false,[data.module||'EcoRoute',data.complexity,data.selected_model],data.answer,data.reason);
    }else{
      renderAiOutput(out,true,[data.complexity||'EcoRoute',data.selected_model||'unavailable'],data.error||'AI request failed.',data.reason||'');
    }
  }catch{
    renderAiOutput(out,true,[],'Could not reach the FastAPI backend. Start it with: uvicorn app.main:app --reload','');
  }finally{
    btn.disabled=false;
    btn.innerHTML='Ask EcoRoute AI <span>→</span>';
  }
});

$('#ai-verify-form').addEventListener('submit',async e=>{
  e.preventDefault();
  const subject=$('#ai-verify-subject').value.trim();
  const claims=$('#ai-verify-claims').value.trim();
  const source_text=$('#ai-verify-source').value.trim();
  const btn=$('#ai-verify-submit');
  const out=$('#ai-verify-output');
  btn.disabled=true;
  btn.textContent='Checking…';
  try{
    const res=await fetch('/api/verify-claim',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({subject,claims,source_text})
    });
    const data=await res.json();
    if(data.ok){
      renderAiOutput(out,false,[data.module||'TrustAI Guard',data.evidence_basis||'Evidence-only'],data.report,data.warning||'');
    }else{
      renderAiOutput(out,true,['TrustAI Guard'],data.error||'Verification failed.','');
    }
  }catch{
    renderAiOutput(out,true,[],'Could not reach the FastAPI backend. Start it with: uvicorn app.main:app --reload','');
  }finally{
    btn.disabled=false;
    btn.innerHTML='Verify evidence <span>→</span>';
  }
});

document.querySelectorAll('.india-chip').forEach(btn=>{
  btn.onclick=()=>{
    $('#india-question').value=btn.dataset.prompt||'';
    $('#india-question').focus();
  };
});

$('#india-report-btn').onclick=()=>{
  const corridor=$('#india-corridor').value;
  $('#issue-place').value='Other nearby location';
  $('#issue-note').value=`[India Tourist · ${corridor}] `;
  $('#report-dialog').showModal();
  $('#issue-note').focus();
};

$('#india-form').addEventListener('submit',async e=>{
  e.preventDefault();
  const corridor=$('#india-corridor').value;
  const travel_mode=$('#india-mode').value;
  const language=$('#india-lang').value;
  const question=$('#india-question').value.trim();
  const btn=$('#india-submit');
  const out=$('#india-output');
  if(!question)return;
  btn.disabled=true;
  btn.textContent='Planning…';
  try{
    const res=await fetch('/api/india-tourist',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({corridor,travel_mode,language,question})
    });
    const data=await res.json();
    if(data.ok){
      renderAiOutput(out,false,[data.module||'India Tourist',data.complexity,data.selected_model],data.answer,data.reason);
    }else{
      renderAiOutput(out,true,[data.complexity||'EcoRoute',data.selected_model||'unavailable'],data.error||'AI request failed.',data.reason||'');
    }
  }catch{
    renderAiOutput(out,true,[],'Could not reach the FastAPI backend. Start it with: uvicorn app.main:app --reload','');
  }finally{
    btn.disabled=false;
    btn.innerHTML='Plan India route <span>→</span>';
  }
});

const AUTH_TOKEN_KEY='accesspulse-auth-token';
const AUTH_USER_KEY='accesspulse-auth-user';
let authMode='login';

function getAuthToken(){return localStorage.getItem(AUTH_TOKEN_KEY)||''}
function getCurrentUser(){try{return JSON.parse(localStorage.getItem(AUTH_USER_KEY)||'null')}catch{return null}}
function setAuthSession(token,user){
  localStorage.setItem(AUTH_TOKEN_KEY,token);
  localStorage.setItem(AUTH_USER_KEY,JSON.stringify(user));
  updateAuthUI();
}
function clearAuthSession(){
  localStorage.removeItem(AUTH_TOKEN_KEY);
  localStorage.removeItem(AUTH_USER_KEY);
  updateAuthUI();
}
function updateAuthUI(){
  const btn=$('#auth-open-btn');
  const user=getCurrentUser();
  if(!btn)return;
  if(user&&user.name){
    btn.textContent=`● ${user.name.split(' ')[0]}`;
    $('#auth-signed-in').classList.remove('hidden');
    $('#auth-fields').classList.add('hidden');
    $('#auth-user-name').textContent=user.name;
    $('#auth-user-email').textContent=user.email;
    $('#auth-title').textContent='Your Account';
  }else{
    btn.textContent='Sign in';
    $('#auth-signed-in').classList.add('hidden');
    $('#auth-fields').classList.remove('hidden');
    $('#auth-title').textContent=authMode==='register'?'Create Account':'Sign in to AccessPulse';
  }
}
function setAuthMode(mode){
  authMode=mode;
  $('#mode-login').classList.toggle('active',mode==='login');
  $('#mode-register').classList.toggle('active',mode==='register');
  $('#auth-name-wrap').classList.toggle('hidden',mode==='login');
  $('#auth-name').required=(mode==='register');
  $('#auth-submit-btn').innerHTML=mode==='register'?'Create account <span>→</span>':'Sign in <span>→</span>';
  $('#auth-title').textContent=mode==='register'?'Create Account':'Sign in to AccessPulse';
  $('#auth-error').classList.add('hidden');
}

$('#auth-open-btn').onclick=()=>{updateAuthUI();$('#auth-dialog').showModal()};
$('#auth-close').onclick=()=>$('#auth-dialog').close();
$('#auth-dialog').addEventListener('click',e=>{if(e.target.id==='auth-dialog')e.target.close()});
$('#mode-login').onclick=()=>setAuthMode('login');
$('#mode-register').onclick=()=>setAuthMode('register');
$('#auth-logout-btn').onclick=()=>{clearAuthSession();$('#auth-dialog').close();toast('Signed out.')};

$('#auth-form').addEventListener('submit',async e=>{
  e.preventDefault();
  const errEl=$('#auth-error');
  errEl.classList.add('hidden');
  const email=$('#auth-email').value.trim();
  const password=$('#auth-password').value;
  const name=$('#auth-name').value.trim();
  const endpoint=authMode==='register'?'/api/auth/register':'/api/auth/login';
  const payload=authMode==='register'?{name,email,password}:{email,password};
  try{
    const res=await fetch(endpoint,{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify(payload)
    });
    const data=await res.json();
    if(data.ok&&data.token){
      setAuthSession(data.token,data.user);
      $('#auth-dialog').close();
      e.target.reset();
      toast(`Welcome, ${data.user.name}!`);
    }else{
      errEl.textContent=data.error||data.detail||'Authentication failed.';
      errEl.classList.remove('hidden');
    }
  }catch{
    errEl.textContent='Could not reach the authentication server.';
    errEl.classList.remove('hidden');
  }
});

async function verifyStoredSession(){
  const token=getAuthToken();
  if(!token){updateAuthUI();return}
  try{
    const res=await fetch('/api/auth/me',{headers:{Authorization:`Bearer ${token}`}});
    if(!res.ok){clearAuthSession();return}
    const data=await res.json();
    if(data.ok&&data.user){
      localStorage.setItem(AUTH_USER_KEY,JSON.stringify(data.user));
    }
  }catch{}
  updateAuthUI();
}

render();
loadReportsFromServer();
connectRealtimeStream();
checkAiHealth();
verifyStoredSession();
setInterval(()=>{render()},30000);
