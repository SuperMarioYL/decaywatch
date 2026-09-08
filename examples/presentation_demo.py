"""Compare a constructed healthy and decayed transcript with the real CLI."""
import json,subprocess,sys,tempfile
from pathlib import Path

def trace(path,failures):
    rows=[]
    for i in range(40):
        rows.append({'type':'assistant','message':{'content':[{'type':'tool_use','id':f'call-{i}','name':'Bash','input':{'command':'ls'}}]}})
        rows.append({'type':'user','message':{'content':[{'type':'tool_result','tool_use_id':f'call-{i}','is_error':failures and i>=20,'content':'sample result'}]}})
    path.write_text(''.join(json.dumps(row)+'\n' for row in rows))
with tempfile.TemporaryDirectory(prefix='decaywatch-demo-') as directory:
    summaries=[]
    for name,failures in [('healthy',False),('decayed',True)]:
        path=Path(directory)/(name+'.jsonl');trace(path,failures)
        result=subprocess.run([sys.executable,'-m','decaywatch','watch',str(path),'--json'],capture_output=True,text=True)
        payload=json.loads(result.stdout)
        summaries.append({'input':name,'exit_code':result.returncode,'alerts':payload['alerts']})
        assert result.returncode==(1 if failures else 0),result.stderr
    print(json.dumps(summaries,ensure_ascii=False,indent=2))
