const links=[...document.querySelectorAll('#groups a')];
const sections=[...document.querySelectorAll('.routine-group')];

function select(){
  const selected=links.find(a=>a.hash===location.hash)||links[0];
  for(const link of links)link.removeAttribute('aria-current');
  selected.setAttribute('aria-current','page');
  for(const section of sections)section.hidden=section.id!==selected.hash.slice(1);
}
for(const section of sections){
  const pick=section.querySelector('.sample-select');
  const examples=section.querySelectorAll('.example');
  pick.hidden=false;
  pick.onchange=()=>examples.forEach((element,index)=>element.hidden=index!==Number(pick.value));
  pick.onchange();
}
for(const link of links)link.onclick=e=>{
  if(e.metaKey||e.ctrlKey||e.altKey||e.shiftKey)return;
  e.preventDefault();
  history.pushState(null,'',link.hash);
  select();
};
window.addEventListener('hashchange',select);
select();
window.addEventListener('load',()=>{
  if(location.hash!=='#view-checks')requestAnimationFrame(()=>window.scrollTo(0,0));
});
