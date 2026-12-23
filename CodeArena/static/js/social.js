const csrf = window.CodeArena?.csrfToken || '';
async function postJSON(url, body) {
  const response = await fetch(url, { method:'POST', headers:{'Content-Type':'application/json','X-CSRFToken':csrf}, body:JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Request failed.');
  return data;
}
document.querySelectorAll('[data-friend-request]').forEach((button) => button.addEventListener('click', async () => {
  try { await postJSON('/api/friends/request', { user_id:Number(button.dataset.friendRequest) }); button.textContent='Request sent'; button.disabled=true; }
  catch (error) { button.textContent=error.message; }
}));
document.querySelectorAll('[data-friend-action]').forEach((button) => button.addEventListener('click', async () => {
  try { await postJSON(`/api/friends/${button.dataset.friendAction}/${button.dataset.action}`, {}); button.closest('.social-card')?.remove(); }
  catch (error) { button.textContent=error.message; }
}));
document.querySelectorAll('[data-create-room]').forEach((button) => button.addEventListener('click', async () => {
  button.disabled=true;
  try {
    const data=await postJSON('/api/battles',{match_type:button.dataset.createRoom});
    const result=document.querySelector('#room-result');
    if (result) result.innerHTML=`<span>ROOM CODE</span> <b>${data.room_code}</b> <a href="${data.url}">Open room ↗</a>`;
    else location.href=data.url;
  } catch(error) { const result=document.querySelector('#room-result'); if(result) result.textContent=error.message; }
  finally { button.disabled=false; }
}));
document.querySelector('#join-room-form')?.addEventListener('submit',async(event)=>{
  event.preventDefault(); const code=new FormData(event.currentTarget).get('room_code').trim().toUpperCase();
  const message=document.querySelector('#join-room-message'); message.textContent='Joining room…';
  try { const data=await postJSON('/api/battles/join',{room_code:code}); location.href=data.url; }
  catch(error){ message.textContent=error.message; }
});
document.querySelector('[data-create-team]')?.addEventListener('click',async()=>{
  const name=window.prompt('Choose a name for your team'); if(!name) return;
  try { const team=await postJSON('/api/teams',{name}); window.alert(`Team created. Share this join code with your teammate: ${team.invite_code}`); }
  catch(error){ window.alert(error.message); }
});
document.querySelectorAll('[data-create-invite]').forEach((button)=>button.addEventListener('click',async()=>{
  try {
    const room=await postJSON('/api/battles',{match_type:'1v1'});
    await postJSON(`/api/battles/${room.room_code}/invite`,{user_id:Number(button.dataset.createInvite)});
    button.textContent='Invited'; button.disabled=true;
  } catch(error){ button.textContent=error.message; }
}));
