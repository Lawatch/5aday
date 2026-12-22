// Lancer : node projets/calcul-precompte/test.js (nécessite Playwright)
const {chromium}=require('playwright'),assert=require('assert'),fs=require('fs'),path=require('path');
const fichier=path.join(__dirname,'index.html');
(async()=>{
 const b=await chromium.launch(),p=await b.newPage({viewport:{width:375,height:800}}),err=[];
 p.on('pageerror',e=>err.push(e.message));
 await p.goto('file://'+fichier);
 const lire=async()=>Object.fromEntries(await p.$$eval('dd',d=>d.map(x=>[x.id.slice(2),parseFloat(x.textContent.replace(/[^\d,−-]/g,'').replace('−','-').replace(',','.'))])));
 const cas=async(v,attendu)=>{
  await p.reload();
  for(const [k,x] of Object.entries(v)) ['act','acre'].includes(k)?await p.selectOption('#'+k,x):k==='vl'?await p.check('#vl'):await p.fill('#'+k,x);
  const r=await lire();
  for(const k in attendu) assert.strictEqual(r[k],attendu[k],JSON.stringify(v)+' '+k+' : '+r[k]);
 };
 // Montants attendus calculés à la main : ventes x (cotisations + formation + taxe de chambre + impôt).
 await cas({},{com:100,cot:213.44,net:686.56,avant:900,hors:0});
 await cas({act:'svc-art'},{cot:219.8,net:680.2});
 await cas({act:'lib',vl:1,hors:'500'},{cot:280,net:620,hors:140});
 await cas({act:'cipav'},{cot:234,net:666});
 await cas({act:'vente-com'},{cot:124.15,net:775.85});
 await cas({act:'vente-art',acre:'25'},{cot:98.2,net:801.8});
 await cas({acre:'50',com:'0'},{cot:107.44,net:892.56});
 await cas({taux:'21.2',ca:'600',com:'16.6666667',hors:'100'},{com:100,cot:127.2,net:372.8,hors:21.34});
 await cas({ca:''},{com:0,cot:0,net:0});
 await cas({ca:'-5',com:'500'},{com:0,net:0});
 await cas({com:'95'},{net:-163.44});
 assert(await p.isVisible('#alerte'));
 assert(!await p.isVisible('#interet'),'bouton masqué sans compteur');
 assert(await p.evaluate(()=>document.documentElement.scrollWidth)<=375,'défilement horizontal');
 // En ligne, le clic, la visite et la première saisie sont comptés une fois chacun. Si le compteur tombe, le bouton reste masqué.
 const ouvrir=async ok=>{
  const c=await b.newContext(),q=await c.newPage(),recu=[];
  await c.addInitScript(()=>Object.defineProperty(navigator,'webdriver',{get:()=>false}));
  await c.route('**/*',r=>{
   const u=new URL(r.request().url());
   if(u.hostname==='abacus.jasoncameron.dev'){recu.push(u.pathname.split('/').pop());return ok?r.fulfill({json:{value:1},headers:{'access-control-allow-origin':'*'}}):r.abort()}
   if(u.hostname==='gc.zgo.at'){recu.push('goatcounter');return r.fulfill({contentType:'text/javascript',body:''})}
   const js=u.pathname.endsWith('.js');
   return r.fulfill({contentType:(js?'text/javascript':'text/html')+'; charset=utf-8',body:fs.readFileSync(js?path.join(__dirname,'../mesure.js'):fichier)});
  });
  await q.goto('https://lawatch.github.io/5aday/projets/calcul-precompte/');
  return {q,recu};
 };
 const {q,recu}=await ouvrir(true);
 await q.click('#oui');await q.waitForFunction(()=>document.getElementById('merci').textContent.startsWith('Merci'));
 await q.fill('#ca','50');await q.fill('#ca','60');
 assert.deepStrictEqual(recu.sort(),['calcul-precompte-interet','calcul-precompte-usage','calcul-precompte-visite','goatcounter']);
 assert(await q.isDisabled('#oui'));
 const panne=await ouvrir(false);await panne.q.evaluate(()=>visiteMesuree);
 assert(!await panne.q.isVisible('#interet'));
 assert.deepStrictEqual(err,[]);
 await b.close();console.log('Tous les tests passent');
})().catch(e=>{console.error(e);process.exit(1)});
