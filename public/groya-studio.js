'use strict';
(() => {
    const $ = (id) => document.getElementById(id);
    const root = $('studio');
    if (!root) return;
    const api = document.querySelector('meta[name="groya-api"]').content.replace(/\/$/, '');
    const csrf = document.querySelector('meta[name="csrf-token"]').content;
    const entitled = root.dataset.entitled === 'yes';
    const storageKey = 'groya-pending-' + root.dataset.user;
    const activeStates = new Set(['PENDING','SUBMITTING','IN_QUEUE','IN_PROGRESS']);
    const terminalStates = new Set(['COMPLETED','FAILED','EXPIRED','INVALID_OUTPUT','CANCELLED','TIMED_OUT','TIMEOUT']);
    let kind = 'text', image = '', voice = '', imageURL = '', voiceURL = '', busy = false, connected = false, paid = false, timer = null, trackedId = '', retryBody = null, readVersion = {image:0,voice:0};
    let pendingKey = '';
    try { pendingKey = sessionStorage.getItem(storageKey) || ''; } catch {}
    const drafts = {
        jewellery: 'Premium Indian jewellery advertisement for handcrafted gold earrings, elegant neutral boutique, natural daylight, realistic product detail, no text',
        product: 'Premium product launch on a clean studio background, soft directional lighting, slow camera movement, realistic texture, no text',
        festival: 'Festive business promotion, tasteful golden decor and warm lights, close-up of featured product, clean elegant composition, no text'
    };
    const titles = {create:'Create video',history:'My videos',templates:'Templates',features:'Studio features'};
    function showView(v) {
        if (!(v in titles)) v = 'create';
        document.querySelectorAll('.view').forEach(e => e.classList.toggle('active',e.id === 'view-'+v));
        document.querySelectorAll('[data-view]').forEach(e => e.classList.toggle('active',e.dataset.view===v));
        $('viewTitle').textContent=titles[v];
        if(v==='history') refreshHistory();
        window.scrollTo(0,0);
    }
    function message(text, error=false) {
        $('statusMessage').hidden=false; $('statusMessage').textContent=text;
        $('statusMessage').classList.toggle('error',error);
    }
    function saveKey(key) {
        // Only a request identifier, never user prompts or media, is stored in the browser.
        if(key) sessionStorage.setItem(storageKey,key); else sessionStorage.removeItem(storageKey);
        pendingKey=key;
    }
    function clearKey() {
        pendingKey=''; retryBody=null;
        try { sessionStorage.removeItem(storageKey); } catch {}
        $('recover').hidden=true;
    }
    function buttons() {
        $('validate').disabled=!connected || busy;
        $('generate').disabled=!connected || !paid || busy;
        $('generate').textContent=busy?'Processing…':'✦ Generate video';
        $('recover').hidden=!pendingKey;
    }
    function setBusy(value) { busy=value; buttons(); }
    function setMode(v) {
        kind=v;
        document.querySelectorAll('[data-mode]').forEach(e=>{
            const selected=e.dataset.mode===v;
            e.classList.toggle('selected',selected); e.setAttribute('aria-pressed',String(selected));
        });
        $('imageBox').hidden=v!=='image';
    }
    function outline() {
        const idea=$('idea').value.trim();
        if(idea.length<3){message('Enter a video idea before preparing scenes.',true);return false;}
        const suffixes=['Opening: establish context, wide or medium shot, gentle camera movement.','Product focus: close-up, natural reflections and stable framing.','Closing hero shot: smooth pull-back, consistent product appearance and lighting.'];
        suffixes.forEach((s,i)=>$('scene'+i).value=idea+'. '+s);
        $('outlineNote').textContent='Editable rule-based scene draft prepared. Review every scene before generating.';
        return true;
    }
    function clearAsset(type, preserveInput=false) {
        readVersion[type]++;
        if(type==='image'){
            image='';if(imageURL)URL.revokeObjectURL(imageURL);imageURL='';if(!preserveInput)$('imageFile').value='';$('imagePreview').removeAttribute('src');$('imagePreview').hidden=true;$('removeImage').hidden=true;
        }else{
            voice='';if(voiceURL)URL.revokeObjectURL(voiceURL);voiceURL='';if(!preserveInput)$('voiceFile').value='';$('audioPreview').removeAttribute('src');$('audioPreview').hidden=true;$('removeVoice').hidden=true;
        }
    }
    async function readAsset(file,type) {
        clearAsset(type,true);
        if(!file)return;
        const current=readVersion[type], limit=type==='image'?2000000:500000;
        if(!file.size||file.size>limit|| (type==='image'?!['image/png','image/jpeg'].includes(file.type):!file.name.toLowerCase().endsWith('.ogg'))){
            message(type==='image'?'Choose a JPG/PNG up to 2 MB.':'Choose an OGG audio file up to 500 KB.',true);return;
        }
        if(type==='voice'){
            const head=new Uint8Array(await file.slice(0,4).arrayBuffer());
            if(String.fromCharCode(...head)!=='OggS'){message('Invalid OGG file.',true);return;}
        }
        const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onerror=reject;reader.onload=()=>resolve(reader.result.split(',')[1]);reader.readAsDataURL(file);});
        if(current!==readVersion[type])return;
        if(type==='image'){image=data;imageURL=URL.createObjectURL(file);$('imagePreview').src=imageURL;$('imagePreview').hidden=false;$('removeImage').hidden=false;}
        else{voice=data;voiceURL=URL.createObjectURL(file);$('audioPreview').src=voiceURL;$('audioPreview').hidden=false;$('removeVoice').hidden=false;}
    }
    function body() {
        const scenes=[0,1,2].map(i=>$('scene'+i).value.trim());
        if(scenes.some(s=>s.length<3||s.length>1400)){message('Enter all three valid scene prompts.',true);return null;}
        if(kind==='image'&&!image){message('Attach a reference image.',true);return null;}
        if(!voice){message('Upload matching 15-second OGG narration.',true);return null;}
        return JSON.stringify({kind,scenes,voice,reference:kind==='image'?image:null,duration:15,resolution:'720p',aspect:'9:16',fps:24,format:'mp4',preset:'v22-a'});
    }
    async function request(path,options={}) {
        const headers={Accept:'application/json','X-CSRF-TOKEN':csrf,...(options.headers||{})};
        if(options.body)headers['Content-Type']='application/json';
        const res=await fetch(api+path,{credentials:'same-origin',redirect:'error',...options,headers});
        let data;
        try{data=await res.json();}catch{throw Object.assign(new Error('Unexpected response. Sign in again or contact support.'),{status:res.status});}
        if(!res.ok)throw Object.assign(new Error(data.detail||data.message||'Request failed.'),{status:res.status});
        return data;
    }
    function showJob(job) {
        $('resultTag').textContent=job.status.replaceAll('_',' ');
        const item=job.status;
        if(item==='COMPLETED'){
            if(!/^[a-f0-9]{32}$/.test(job.id)){message('Invalid result ID.',true);return;}
            $('emptyPreview').hidden=true;$('video').hidden=false;$('video').src=api+'/jobs/'+job.id+'/media';
            const link=$('download');link.href=api+'/jobs/'+job.id+'/download';link.hidden=false;
            const cost=job.execution_cost_usd==null?'—':'$'+Number(job.execution_cost_usd).toFixed(4);
            $('jobMetrics').textContent='Queue '+(job.delay_seconds??'—')+'s · GPU '+(job.execution_seconds??'—')+'s · execution estimate '+cost+' (not full bill)';
            $('jobMetrics').hidden=false;
            message('Video ready. Review product fidelity and narration before sharing.');
        }else{
            $('video').pause();$('video').removeAttribute('src');$('video').hidden=true;$('emptyPreview').hidden=false;$('download').hidden=true;$('jobMetrics').hidden=true;
            message(item.replaceAll('_',' ')+(job.error?' — '+job.error:''),item==='SUBMIT_UNCONFIRMED'||terminalStates.has(item));
        }
    }
    async function watch(id) {
        clearTimeout(timer);trackedId=id;setBusy(true);
        try {
            const j=await request('/jobs/'+id);
            showJob(j);
            if(activeStates.has(j.status)){timer=setTimeout(()=>watch(id),document.hidden?8000:3000);}
            else if(j.status==='SUBMIT_UNCONFIRMED'){setBusy(false);paid=false;buttons();message('Submission uncertain. Operator must reconcile in RunPod; do not start another paid request.',true);}
            else{trackedId='';setBusy(false);}
        } catch(e){message('Status unavailable. No new paid request sent. '+e.message,true);timer=setTimeout(()=>watch(id),6000);}
    }
    async function recover() {
        if(!pendingKey)return;
        setBusy(true);
        try{
            const j=await request('/jobs/by-request',{headers:{'Idempotency-Key':pendingKey}});
            clearKey();showView('create');await watch(j.id);
        }catch(e){
            setBusy(false);message(e.status===404?'No recorded job found yet. Retry ONLY with the same original inputs and request key, or ask operator to verify.':e.message,true);
        }
    }
    async function validate() {
        if(!connected||busy)return;
        const data=body();if(!data)return;
        setBusy(true);
        try{const r=await request('/validate',{method:'POST',body:data});message(r.valid?'Inputs verified. No paid job was submitted.':'Input validation failed.',!r.valid);}
        catch(e){message(e.message,true);}finally{setBusy(false);}
    }
    async function generate() {
        if(!connected||!paid||busy)return;
        const data=body();if(!data)return;
        if(retryBody&&retryBody!==data){message('Unconfirmed request exists. Restore the identical original inputs or contact operator.',true);return;}
        if(pendingKey&&!retryBody){
            message('Recover the previous request first. If lookup found no job, re-enter the original exact input before confirming a same-key retry.',true);
            if(!confirm('Retry only if these are the exact original inputs. Reuse the pending request key?'))return;
        }else if(!confirm('Submit one paid V22-A generation with the reviewed scenes and narration?'))return;
        if(!pendingKey){
            try {saveKey(crypto.randomUUID());}
            catch{message('Cannot safely persist a request key. Use HTTPS and enable browser session storage.',true);return;}
        }
        retryBody=data;
        setBusy(true);
        try{
            const j=await request('/jobs',{method:'POST',body:data,headers:{'Idempotency-Key':pendingKey}});
            clearKey();showJob(j);await watch(j.id);
        }catch(e){
            if([400,413,415,422].includes(e.status)){clearKey();message(e.message,true);}
            else{message('Submission not confirmed. Recover with the same key; no automatic retry. '+e.message,true);}
            setBusy(false);
        }
    }
    async function refreshHistory() {
        const list=$('historyList');list.replaceChildren();
        if(!entitled){list.textContent='Your account is not currently enabled for beta.';return;}
        try{
            const data=await request('/jobs');
            if(!data.jobs.length){list.textContent='No video requests yet.';return;}
            for(const j of data.jobs){
                const row=document.createElement('div');row.className='history-row';
                const info=document.createElement('div'),title=document.createElement('strong'),meta=document.createElement('p');title.textContent=(j.kind==='image'?'Image to video':'Text to video')+' · '+j.status.replaceAll('_',' ');meta.textContent=new Date(j.created_at*1000).toLocaleString()+' · '+j.id.slice(0,12);info.append(title,meta);
                const b=document.createElement('button');b.type='button';b.className='secondary';b.textContent=j.status==='COMPLETED'?'Open video':'Check status';b.onclick=()=>{showView('create');if(activeStates.has(j.status)||j.status==='SUBMIT_UNCONFIRMED')watch(j.id);else showJob(j);};row.append(info,b);list.append(row);
            }
        }catch(e){list.textContent=e.message;}
    }
    async function init() {
        if(!entitled){$('connection').textContent='Beta access required';buttons();return;}
        try{
            const caps=await request('/capabilities');
            connected=true;paid=!!caps.paid_enabled;
            $('connection').textContent=paid?'V22-A enabled':'Paid generation off';
            $('connection').classList.toggle('ready',paid);
            buttons();
            if(pendingKey){message('Previous request key found. Recover before starting another video.');await recover();return;}
            const history=await request('/jobs');
            const active=history.jobs.find(j=>activeStates.has(j.status)||j.status==='SUBMIT_UNCONFIRMED');
            if(active)watch(active.id);
        }catch(e){$('connection').textContent='Service unavailable';message(e.message,true);buttons();}
    }
    document.querySelectorAll('[data-view]').forEach(e=>e.addEventListener('click',event=>{event.preventDefault();showView(e.dataset.view);}));
    document.querySelectorAll('[data-mode]').forEach(e=>e.addEventListener('click',()=>setMode(e.dataset.mode)));
    document.querySelectorAll('[data-template]').forEach(e=>e.addEventListener('click',()=>{showView('create');$('idea').value=drafts[e.dataset.template];outline();}));
    $('outline').onclick=outline;
    $('attachPhoto').onclick=()=>{setMode('image');$('imageFile').click();};
    $('imageFile').onchange=e=>readAsset(e.target.files[0],'image').catch(()=>message('Could not read image.',true));
    $('voiceFile').onchange=e=>readAsset(e.target.files[0],'voice').catch(()=>message('Could not read audio.',true));
    $('removeImage').onclick=()=>clearAsset('image');$('removeVoice').onclick=()=>clearAsset('voice');
    $('validate').onclick=validate;$('generate').onclick=generate;$('recover').onclick=recover;$('refreshHistory').onclick=refreshHistory;
    $('newVideo').onclick=()=>{
        if(busy||pendingKey||trackedId){showView('create');message('Finish or recover the active request first.',true);return;}
        showView('create');$('idea').value='';[0,1,2].forEach(i=>$('scene'+i).value='');clearAsset('image');clearAsset('voice');setMode('text');$('statusMessage').hidden=true;
    };
    const hash=location.hash.slice(1);if(hash in titles)showView(hash);
    init();
})();
