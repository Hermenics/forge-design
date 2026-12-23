// Exercise bundled starter loading independently of any generated design.
const {readFileSync, writeFileSync, mkdirSync} = require('node:fs');
const {resolve, join} = require('node:path');
const {createRequire} = require('node:module');
const snapshot = resolve(process.argv[2]), round = resolve(process.argv[3]);
const load = createRequire(join(round, '../package.json'));
const {chromium} = load('playwright');
const {transformSync} = load('esbuild');
const chrome = process.env.FORGE_CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const source = file => readFileSync(join(snapshot, 'starter-components', file), 'utf8');
const out = join(round, '_starters');
mkdirSync(out, {recursive:true});
const results = [];
async function probe(browser, name, html, test) {
  const page = await browser.newPage({viewport:{width:1280,height:950}});
  const errors = [];
  page.on('pageerror', e => errors.push(e.message.slice(0,200)));
  await page.route('**/*', r => r.abort());
  try {
    await page.setContent(html);
    const observation = await test(page);
    results.push({name, passed:!!observation && !errors.length, observation, errors});
  } catch(error) {
    results.push({name, passed:false, errors:[...errors, String(error).slice(0,300)]});
  } finally { await page.close(); }
}
async function run(){
  const browser = await chromium.launch({executablePath:chrome});
  try {
    for(const name of ['doc-page','deck-stage','image-slot','three-d-stage']){
      const body = source(name+'.js');
      const check = p => p.evaluate(tag => !!customElements.get(tag), name);
      await probe(browser,name+' external', '<!doctype html>',async p=>{
        await p.addScriptTag({content:body});
        return check(p);
      });
      await probe(browser,name+' inline', '<!doctype html><script>'+body+'</script>',check);
    }
    const globals = {
      'ios-frame':'IOSDevice','android-frame':'AndroidDevice',
      'browser-window':'ChromeWindow','macos-window':'MacWindow',
      'tweaks-panel':'TweaksPanel','animations-v3':'CompositionStage'
    };
    for(const [file,component] of Object.entries(globals)){
      await probe(browser,file,'<!doctype html><div id="app"></div>',async p=>{
        for(const [pkg,f] of [['react','react'],['react-dom','react-dom']]){
          await p.addScriptTag({path:join(round,'../node_modules',pkg,'umd',f+'.production.min.js')});
        }
        const compiled = transformSync(source(file+'.jsx'), {loader:'jsx',format:'iife'}).code;
        await p.addScriptTag({content:compiled});
        if(!await p.evaluate(n=>typeof window[n]==='function',component)) return false;
        if(file==='tweaks-panel'||file==='animations-v3') return 'compiled and registered';
        await p.evaluate(n=>{
          const root = ReactDOM.createRoot(document.getElementById('app'));
          ReactDOM.flushSync(()=>root.render(React.createElement(window[n],{},'Sample content')));
        },component);
        await p.screenshot({path:join(out,file+'.png')});
        return (await p.locator('#app').innerText()).includes('Sample content');
      });
    }
  } finally {
    await browser.close();
    writeFileSync(join(out,'checks.json'),JSON.stringify(results,null,2));
    console.table(results.map(({name,passed,errors})=>({name,passed,error:errors[0]})));
    if(results.some(r=>!r.passed)) process.exitCode=1;
  }
}
run().catch(e=>{console.error(e);process.exitCode=1});
