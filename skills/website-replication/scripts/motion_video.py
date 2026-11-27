#!/usr/bin/env python3
"""Optional offline comparison of authorized local recordings using FFmpeg.
Samples decoded frames at requested times and records their actual timestamps.
No rescaling, no inferred synchronization, no continuous-motion certification.
"""
from __future__ import annotations
import argparse, re, shutil, subprocess, sys
from pathlib import Path
from motion import motion_delta, number, MAX_FRAMES
from replication import dump, new_dir, visual_pair


def extract_frame(video, ms, output, ffmpeg):
    # Use a relative presentation timeline. Select the first decoded frame at or after the target.
    cmd=[ffmpeg,'-nostdin','-hide_banner','-loglevel','info','-protocol_whitelist','file,pipe','-i',str(video),'-map','0:v:0','-an','-sn','-vf',f'setpts=PTS-STARTPTS,select=gte(t\\,{ms/1000:.6f}),showinfo','-frames:v','1','-threads','1','-update','1',str(output)]
    p=subprocess.run(cmd,capture_output=True,text=True,timeout=45)
    times=re.findall(r'\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:\s*(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)',p.stderr,re.I)
    if p.returncode or not output.is_file() or not times: raise RuntimeError('Frame unavailable or timestamp missing (check video length/codec)')
    return round(float(times[0])*1000,3)


def compare_videos(reference,replica,out,samples,ref_start=0,rep_start=0,tolerance=80,threshold=24,ffmpeg='ffmpeg'):
    for file in (reference,replica):
        if not file.is_file() or file.suffix.lower() not in ('.mp4','.webm','.mov','.mkv','.avi') or file.stat().st_size>1_000_000_000: raise ValueError('Use an existing local recording (MP4/WebM/MOV/MKV/AVI, <=1 GB)')
    if reference.resolve()==replica.resolve(): raise ValueError('Use two distinct recording files')
    if not samples or len(samples)>MAX_FRAMES or samples!=sorted(set(samples)): raise ValueError('Samples must be increasing, unique and bounded')
    for v in samples: number(v,0,30000)
    for v in (ref_start,rep_start): number(v,0,60000)
    number(tolerance,0,1000);number(threshold,0,255)
    if not shutil.which(ffmpeg): raise ValueError('FFmpeg is not installed; use browser motion capture or manual recordings')
    report={'schema':1,'status':'blocked','reference':reference.name,'replica':replica.name,'start_offsets_ms':[ref_start,rep_start],'tolerance_ms':tolerance,'frames':[],'warnings':[],'note':'Video sample diagnostics only. Start offsets must be independently aligned to the same visible trigger; compression and FPS may affect pixels. Audio is not compared.'}
    previous=None;flags=False
    for i,ms in enumerate(samples):
        folder=out/f'frames/{i:03d}';folder.mkdir(parents=True);a=folder/'reference.png';b=folder/'replica.png'
        try:
            x=extract_frame(reference.resolve(),ref_start+ms,a,ffmpeg)-ref_start
            y=extract_frame(replica.resolve(),rep_start+ms,b,ffmpeg)-rep_start
            visual=visual_pair(a,b,folder,threshold)
        except (RuntimeError,subprocess.TimeoutExpired) as e:
            report['warnings'].append(f'{ms} ms: {e}');previous=None;continue
        row={'requested_ms':ms,'actual_relative_ms':[x,y],'skew_ms':round(abs(x-y),3),'visual':visual,'directory':str(folder.relative_to(out))}
        if max(abs(x-ms),abs(y-ms),abs(x-y))>tolerance: report['warnings'].append(f'{ms} ms: decoded timestamps outside tolerance; not equivalent frames')
        if previous: row['movement_from_previous']=motion_delta(previous[0],a,previous[1],b,threshold)
        previous=(a,b)
        flags |= not visual['comparable'] or visual.get('changed_pct',0)>0 or (row.get('movement_from_previous') or {}).get('change_map_changed_pct',0)>0
        report['frames'].append(row)
    report['status']='blocked' if not report['frames'] else 'partial' if report['warnings'] else 'review_required' if flags else 'compared_no_flagged_difference'
    dump(out/'video-comparison.json',report)
    lines=['# Recording comparison','',f"Status: {report['status']}",report['note'],'']+['- '+w for w in report['warnings']]+['']
    for r in report['frames']: lines.append(f"- {r['requested_ms']} ms → {r['actual_relative_ms']} ms: {r['visual'].get('changed_pct','not comparable')}% changed pixels; {r['directory']}/")
    (out/'video-triage.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');return report


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('reference',type=Path);p.add_argument('replica',type=Path);p.add_argument('out',type=Path);p.add_argument('--samples-ms',nargs='+',type=int,default=[0,250,500,750,1000]);p.add_argument('--reference-start-ms',type=int,default=0);p.add_argument('--replica-start-ms',type=int,default=0);p.add_argument('--tolerance-ms',type=int,default=80);p.add_argument('--threshold',type=int,default=24);p.add_argument('--ffmpeg',default='ffmpeg');args=p.parse_args()
    try:
        r=compare_videos(args.reference,args.replica,new_dir(args.out),args.samples_ms,args.reference_start_ms,args.replica_start_ms,args.tolerance_ms,args.threshold,args.ffmpeg);print(r['status']);return {'compared_no_flagged_difference':0,'review_required':3}.get(r['status'],2)
    except Exception as e: print(f'motion video: {e}',file=sys.stderr);return 2

if __name__=='__main__':sys.exit(main())
