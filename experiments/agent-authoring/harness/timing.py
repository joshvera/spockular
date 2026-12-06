import subprocess, time, os, json, re, statistics
out=[]
for r in sorted(os.listdir('/home/claude/exp/final')):
    d=f'/home/claude/exp/final/{r}'
    files=os.listdir(d)
    if any(f.endswith('.tla') for f in files):
        tla=[f for f in files if f.endswith('.tla')][0]; cfg=tla[:-4]+'.cfg'
        cmd=['java','-XX:+UseParallelGC','-cp','/home/claude/tools/tla2tools.jar','tlc2.TLC','-workers','1','-cleanup','-config',cfg,tla]
    else:
        sp=[f for f in files if f.endswith('.spock')][0]
        cmd=['/home/claude/tools/spock','check','--workers','1','--no-cache',sp]+(['--model','inbox'] if r=='s4' else [])
    ts=[];ds=None
    for i in range(3):
        t=time.time(); p=subprocess.run(cmd,cwd=d,capture_output=True,text=True); ts.append(time.time()-t)
        m=re.findall(r'(\d[\d,]*) distinct states',p.stdout+p.stderr); ds=m[-1] if m else None
        assert p.returncode==0,(r,p.stdout[-500:],p.stderr[-500:])
    out.append({'run':r,'median_s':round(statistics.median(ts),2),'times':[round(x,2) for x in ts],'distinct':ds})
    print(out[-1],flush=True)
json.dump(out,open('/home/claude/exp/timing.json','w'),indent=1)
