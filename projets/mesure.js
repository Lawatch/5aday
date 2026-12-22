// Mesure sans compte ni cookie, partagée par toutes les pages : <script src="../mesure.js" data-test="mon-test"></script>
// Compteurs : <test>-visite (page ouverte), <test>-usage (première saisie), et ceux envoyés par mesurer('nom').
// Lecture : WebFetch sur https://abacus.jasoncameron.dev/get/5aday-relais/<test>-usage (404 = zéro).
// N'importe qui peut gonfler ces compteurs : ce sont des indices, pas des preuves.
{
 const test=document.currentScript.dataset.test;
 const actif=location.hostname==='lawatch.github.io'&&!navigator.webdriver;
 window.mesurer=async nom=>{
  if(!actif)return false;
  try{return (await fetch('https://abacus.jasoncameron.dev/hit/5aday-relais/'+test+'-'+nom,{referrerPolicy:'no-referrer',credentials:'omit'})).ok}catch{return false}
 };
 window.visiteMesuree=window.mesurer('visite');
 document.addEventListener('input',()=>window.mesurer('usage'),{once:true});
}
