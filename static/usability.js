'use strict';
const Lab3=(()=>{
 const by=id=>document.getElementById(id), session=crypto.randomUUID?.()||`${Date.now()}-${Math.random()}`;
 const tasks={T1:'Выйдите из системы до начала задания. После старта войдите под bio@example.com / demo-password.',T2:'Войдите заранее, очистите поиск. Найдите SAMPLE-006, щёлкните строку образца, затем «Результаты QC» в меню.',T3:'Заранее выберите новое учебное исследование (CREATED или READY). После старта нажмите «Запустить QC-анализ». Конец — статус RUN.',T4:'Заранее выберите завершённое исследование. После старта нажмите «Сформировать отчёт CSV». Конец — инициирование скачивания.'};
 let active=null, events=[], seq=0;
 function status(s){by('labStatus').textContent=s;}
 function event(action,target=null,outcome='success',extra={}){
  if(!active)return;
  events.push({version:'lab3',source:'observed',timestamp:new Date().toISOString(),participant_id:active.participant,session_id:session,attempt_id:active.id,task_id:active.task,actor_role:user?.role||'guest',action,target_id:target,outcome,...extra});
  if(action==='search_input')active.searched=target==='target_match';
  if(action==='select_study')active.row=target==='SAMPLE-006';
 }
 function unlock(){active=null;by('labStart').disabled=false;by('labCancel').disabled=true;by('labTask').disabled=false;by('labParticipant').disabled=false;}
 function finish(task,target=null){if(!active||active.task!==task||(task==='T3'||task==='T4')&&active.target!==target)return;
  const elapsed=Math.round(performance.now()-active.started);event('task_end',null,'success',{elapsed_ms:elapsed,details:{completed:true}});status(`${task}: ${(elapsed/1000).toFixed(3)} с. Журнал можно скачать.`);unlock();}
 function finishMetrics(s,r){if(active?.task==='T2'&&active.searched&&active.row&&s?.sample_id==='SAMPLE-006'&&r?.mean_quality!=null)finish('T2');}
 function cancel(){if(active){event('task_cancel',null,'cancel',{elapsed_ms:Math.round(performance.now()-active.started)});unlock();status('Попытка отменена.');}}
 function start(){if(active)return;const p=by('labParticipant').value.trim(),task=by('labTask').value,s=selectedStudy(),r=s?resultFor(s.id):null;
  if(!/^[A-Za-z0-9_-]{1,32}$/.test(p))return status('Введите обезличенный код, например P02.');
  if(task==='T1'&&user)return status('Сначала выйдите из системы.');
  if(task!=='T1'&&!user)return status('Сначала войдите в систему.');
  if(task==='T2'&&by('search').value.trim())return status('Сначала очистите строку поиска.');
  if(task==='T3'&&(!s||!['created','ready'].includes(s.status)))return status('Выберите новое исследование.');
  if(task==='T4'&&(!r||!['PASS','WARN','FAIL'].includes(r.status)))return status('Выберите завершённое исследование.');
  by(task==='T1'?'login':task==='T2'?'research':'actions').scrollIntoView({behavior:'instant',block:'start'});
  active={participant:p,task,id:`${session}-${++seq}`,target:s?.id,started:performance.now(),searched:false,row:false};
  by('labStart').disabled=true;by('labCancel').disabled=false;by('labTask').disabled=true;by('labParticipant').disabled=true;status(`${task}: идёт измерение.`);event('task_start');
 }
 by('labTask').onchange=()=>by('labInstruction').textContent=tasks[by('labTask').value];by('labTask').onchange();
 by('labStart').onclick=start;by('labCancel').onclick=cancel;
 by('labDownload').onclick=()=>{if(!events.length)return status('Журнал пока пуст.');const blob=new Blob([events.map(e=>JSON.stringify(e)).join('\n')+'\n'],{type:'application/x-ndjson'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=`neoqc-lab3-${session}.jsonl`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
 by('labAnalyze').onclick=async()=>{try{let data=[];for(const f of by('labFiles').files){if(f.size>2e6)throw Error('Файл слишком большой');data.push(...(await f.text()).split(/\r?\n/).filter(x=>x.trim()).map(x=>JSON.parse(x)));}if(!data.length)data=events;const result=await api('/usability/analyze','POST',data);const tab=document.createElement('table');const fmt=x=>typeof x==='number'?x.toFixed(3):x??'—';for(const row of [['Задание','n','GOMS','Среднее','СКО','t','p','95% ДИ','Решение'],...result.statistics.map(x=>[x.task,x.n,x.goms,x.mean,x.sd,x.t,x.p,x.low===null?'—':`${fmt(x.low)} … ${fmt(x.high)}`,x.decision])]){const tr=document.createElement('tr');for(const v of row){const td=document.createElement('td');td.textContent=fmt(v);tr.append(td);}tab.append(tr);}by('labStats').replaceChildren(tab);}catch(e){status(e.message);}};
 window.addEventListener('beforeunload',e=>{if(active){e.preventDefault();e.returnValue='';}});
 return {event,finish,finishMetrics,cancel};
})();
