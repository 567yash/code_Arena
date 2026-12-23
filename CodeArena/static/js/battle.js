import { createArenaRunner } from './arenaInterpreter.js';
const root=document.querySelector('#battle-workspace');
if(root) init();

async function init(){
  const room=root.dataset.room; const csrf=window.CodeArena?.csrfToken||'';
  const status=document.querySelector('#battle-status'); const timer=document.querySelector('#battle-clock b');
  const roster=document.querySelector('#battle-player-list'); const readyButton=document.querySelector('[data-battle-ready]');
  const editor=document.querySelector('#battle-code'); const output=document.querySelector('#battle-output');
  let endsAt=null; let lastState=null; let socket=null;
  const runner=createArenaRunner(({ready,message})=>{
    const node=document.querySelector('#battle-python-status');
    node.classList.toggle('ready',ready); node.classList.toggle('unavailable',!ready);
    node.innerHTML=`<i></i>${ready?'Python Ready':message.slice(0,60)}`;
  });
  const request=async(url,body)=>{
    const response=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':csrf},body:JSON.stringify(body)});
    const data=await response.json(); if(!response.ok) throw new Error(data.error||'Request failed.'); return data;
  };
  const refresh=async()=>{
    const response=await fetch(`/api/battles/${room}/state`); const data=await response.json();
    if(!response.ok) throw new Error(data.error||'Could not read room.');
    lastState=data; const match=data.match;
    status.textContent=match.status.toUpperCase(); document.querySelector('.battle-live-status').classList.toggle('active',match.status==='active');
    endsAt=match.ends_at?Date.parse(match.ends_at):null;
    roster.replaceChildren();
    data.players.forEach((player)=>{
      const row=document.createElement('div'); row.className='battle-player';
      const avatar=document.createElement('span'); avatar.className='player-avatar'; avatar.textContent=player.username.slice(0,1).toUpperCase();
      const name=document.createElement('b'); name.textContent=player.username+(String(player.id)===document.body.dataset.userId?' YOU':'');
      const team=document.createElement('span'); team.className='team-label'; team.textContent=`TEAM ${player.team_number}`;
      const ready=document.createElement('span'); ready.className=`ready-state ${player.ready?'ready':''}`; ready.textContent=player.ready?'READY':'JOINED';
      row.append(avatar,name,team,ready); roster.append(row);
    });
    readyButton.disabled=match.status!=='waiting';
    if(match.status==='completed'){
      timer.textContent=match.winner_team?`Team ${match.winner_team} wins`:'Draw';
      readyButton.textContent='Match complete';
    }else if(match.status==='expired'){timer.textContent='Room expired';readyButton.disabled=true;}
    else if(match.status==='active'){readyButton.textContent='Match is live';readyButton.disabled=true;}
    else{readyButton.textContent='I’m ready ↗';}
  };
  readyButton.addEventListener('click',async()=>{
    readyButton.disabled=true;
    try { await request(`/api/battles/${room}/ready`,{}); await refresh(); }
    catch(error){ output.textContent=error.message; readyButton.disabled=false; }
  });
  document.querySelector('[data-battle-run]').addEventListener('click',async()=>{
    output.textContent='Running in browser…';
    try{const result=await runner.run(editor.value,'',6000);output.textContent=result.error||result.output||'(no output)';}
    catch(error){output.textContent=error.message;}
  });
  document.querySelector('[data-battle-submit]').addEventListener('click',async(event)=>{
    event.currentTarget.disabled=true; output.textContent='Checking solution with the server evaluator…';
    try{
      const result=await request(`/api/battles/${room}/submit`,{code:editor.value});
      output.textContent=result.accepted?`Accepted · ${result.passed}/${result.total} cases · score ${result.score}`:`Not accepted · ${result.passed}/${result.total} cases passed`;
      document.querySelector('#battle-results').textContent=result.accepted?'Solution accepted. Waiting for other players to finish.':'Keep working and submit again when ready.';
      await refresh();
    }catch(error){output.textContent=error.message;}
    finally{event.currentTarget.disabled=false;}
  });
  document.querySelector('[data-copy-room]')?.addEventListener('click',async(event)=>{
    try{await navigator.clipboard.writeText(event.currentTarget.dataset.copyRoom);event.currentTarget.textContent='Copied';setTimeout(()=>event.currentTarget.textContent='Copy',1300);}catch(_){event.currentTarget.textContent=room;}
  });
  setInterval(()=>{
    if(!endsAt||!lastState||lastState.match.status!=='active')return;
    const remain=Math.max(0,Math.floor((endsAt-Date.now())/1000));
    timer.textContent=`${String(Math.floor(remain/60)).padStart(2,'0')}:${String(remain%60).padStart(2,'0')}`;
  },500);
  if(window.io){
    try{socket=window.io({transports:['websocket','polling']});socket.on('connect',()=>socket.emit('subscribe_battle',{room_code:room}));socket.on('battle_changed',refresh);socket.on('battle_state',refresh);}
    catch(_){socket=null;}
  }
  setInterval(()=>refresh().catch(()=>{}),3000);
  await refresh().catch((error)=>{output.textContent=error.message;});
}
