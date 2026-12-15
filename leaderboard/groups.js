const links = [...document.querySelectorAll('#groups a')];
const sections = [...document.querySelectorAll('.group-results')];
const nav = [...document.querySelectorAll('nav a')];
function route(){
  const hash=location.hash;
  const tab=nav.find(a=>a.hash===hash)||nav[0];
  const match=links.find(a=>a.hash===hash)||links[0];
  for(const link of links.concat(nav))link.removeAttribute('aria-current');
  match.setAttribute('aria-current','page');
  tab.setAttribute('aria-current','page');
  document.querySelector('#controls').hidden=tab.hash!=='#controls';
  document.querySelector('#clicks').hidden=tab.hash!=='#clicks';
  document.querySelector('#model-results').hidden=tab!==nav[0];
  for(const section of sections)section.hidden=section.id!==match.hash.substring(1);
}
window.addEventListener('hashchange',route);
document.addEventListener('click',e=>{
  const link=e.target.closest('nav a,#groups a');
  if(!link||e.metaKey||e.ctrlKey||e.altKey||e.shiftKey)return;
  e.preventDefault();
  history.pushState(null,'',link.hash);
  route();
});
route();
window.addEventListener('load',()=>requestAnimationFrame(()=>window.scrollTo(0,0)));
