#!/usr/bin/env node
// Explicit renderAt capture for self-contained Canvas scenes, not a HyperFrames clone.
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {spawnSync} from 'node:child_process';
const require = createRequire(import.meta.url);

function run(binary,args,timeout=120000) {
  const result=spawnSync(binary,args,{encoding:'utf8',maxBuffer:16*1024*1024,timeout,killSignal:'SIGKILL'});
  if(result.error || result.status!==0) throw new Error(`${binary}: ${result.error?.message || result.stderr || result.signal || result.status}`);
  return result.stdout;
}
async function exists(p) {try{await fs.access(p);return true;}catch{return false;}}
async function main() {
  const args=process.argv.slice(2);
  const input=args.shift();
  if(!input || input==='--help') {
    console.log('node render_html.mjs scene.html --out final.mp4 [--audio mix.wav] [--browser /path/to/chrome] [--keep-frames]');
    return;
  }
  let output,audio,executablePath,keep=false;
  while(args.length){const arg=args.shift();if(arg==='--out') output=args.shift();
    else if(arg==='--browser') {
      const requested=args.shift();
      if(!requested || requested.startsWith('--')) throw new Error('--browser needs an executable path');
      executablePath=await fs.realpath(requested);
      if(!(await fs.stat(executablePath)).isFile()) throw new Error('--browser must identify a file');
    }
    else if(arg==='--audio') audio=args.shift();else if(arg==='--keep-frames') keep=true;
    else throw new Error(`Unknown argument ${arg}`);}
  if(!output) throw new Error('--out is required');
  const source=await fs.realpath(input);output=path.resolve(output);
  if(audio) audio=await fs.realpath(audio);
  if(await exists(output)) throw new Error('Output exists; use a new version');
  run('ffmpeg',['-version']);
  let pw;
  try {pw=process.env.PLAYWRIGHT_MODULE?require(process.env.PLAYWRIGHT_MODULE):require('playwright');}
  catch {throw new Error('Playwright missing: install it locally or set PLAYWRIGHT_MODULE to an installed module');}
  await fs.mkdir(path.dirname(output),{recursive:true});
  const temp=await fs.mkdtemp(path.join(os.tmpdir(),'video-capture-'));
  let browser;
  try{
    browser=await pw.chromium.launch({headless:true,executablePath,args:['--allow-file-access-from-files']});
    const page=await browser.newPage();const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.route(/^https?:/,route=>{errors.push(`External dependency blocked: ${route.request().url()}`);return route.abort();});
    await page.goto(pathToFileURL(source).href,{waitUntil:'load'});
    await page.evaluate(()=>document.fonts.ready);
    const meta=await page.evaluate(()=>window.VIDEO);
    if(!meta || !['width','height','duration','fps'].every(k=>Number.isFinite(meta[k]))) throw new Error('Invalid window.VIDEO');
    const {width,height,duration,fps}=meta;
    if(!Number.isInteger(width)||!Number.isInteger(height)||width<2||height<2||width%2||height%2||width>7680||height>7680
      ||fps<1||fps>120||duration<=0||duration>600) throw new Error('Unsupported dimensions/duration/fps');
    const count=Math.round(duration*fps);
    if(Math.abs(count-duration*fps)>1e-6) throw new Error('duration × fps must be an integer');
    await page.setViewportSize({width,height});
    if(!await page.evaluate(()=>typeof window.renderAt==='function')) throw new Error('Missing renderAt(seconds)');
    const canvas=page.locator('#stage');
    if(await canvas.count()!==1) throw new Error('Exactly one #stage canvas required');
    const geometry=await canvas.evaluate(e=>({tag:e.tagName,width:e.width,height:e.height}));
    if(geometry.tag!=='CANVAS'||geometry.width!==width||geometry.height!==height) throw new Error('Canvas geometry mismatches VIDEO');
    const bounds=await canvas.boundingBox();
    if(!bounds||Math.abs(bounds.width-width)>.01||Math.abs(bounds.height-height)>.01) throw new Error('Canvas CSS size must equal VIDEO size');
    let audioRate='192k';
    if(audio){const info=JSON.parse(run('ffprobe',['-v','error','-show_streams','-show_format','-of','json',audio]));
      const stream=info.streams.find(s=>s.codec_type==='audio');
      // The native AAC encoder can stall on some mono signals at 192 kb/s.
      // Preserve the original channel layout and use a mono encoding rate.
      if(stream?.channels===1) audioRate='128k';
      if(!stream||Number(stream.duration??info.format.duration)+1/48000<duration) throw new Error('Audio missing or shorter than video');}
    for(let i=0;i<count;i++){
      await page.evaluate(t=>window.renderAt(t),i/fps);
      if(errors.length) throw new Error(errors.join('\n'));
      await canvas.screenshot({path:path.join(temp,`${String(i).padStart(6,'0')}.png`)});
    }
    await browser.close();browser=undefined;
    const target=path.join(temp,'master.mp4');
    const command=['-v','error','-framerate',String(fps),'-i',path.join(temp,'%06d.png')];
    if(audio) command.push('-i',audio);
    command.push('-map','0:v:0');if(audio)command.push('-map','1:a:0','-c:a','aac','-b:a',audioRate,'-ar','48000');
    command.push('-t',String(duration),'-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-threads','2','-movflags','+faststart',target);
    run('ffmpeg',command,Math.max(120000,duration*60000));
    const probe=JSON.parse(run('ffprobe',['-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=nb_read_frames,width,height','-of','json',target]));
    if(Number(probe.streams[0].nb_read_frames)!==count||probe.streams[0].width!==width||probe.streams[0].height!==height) throw new Error('Encoded frame count/geometry differs from plan');
    // copyFile works across filesystems and does not remove an older deliverable.
    await fs.copyFile(target,output,(await import('node:fs')).constants.COPYFILE_EXCL);
    console.log(JSON.stringify({output,frames:count,duration,fps,width,height,audio:audio??null,audioRate:audio?audioRate:null,frames_directory:keep?temp:null}));
  }finally{
    if(browser)await browser.close();
    if(!keep)await fs.rm(temp,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
