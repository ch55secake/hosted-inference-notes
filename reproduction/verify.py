"""Run offline checks for the restored tools and numerical ledgers through paper 64."""
from pathlib import Path
from hashlib import sha256
import argparse, json, os, shutil, subprocess, sys

ROOT=Path(__file__).resolve().parent

def digests():
    seen=set()
    for entry in (ROOT/'SHA256SUMS').read_text().splitlines():
        old,relative=entry.split('  ',1)
        p=ROOT/relative
        assert p.resolve().is_relative_to(ROOT) and p.is_file() and not p.is_symlink()
        assert relative not in seen and sha256(p.read_bytes()).hexdigest()==old,relative
        seen.add(relative)
    assert {'verify.py','README.md','opencode/explore.html','engineering/scorecard.py'}<=seen
    print('Verified',len(seen),'files through paper 64')

def run(folder,argv,*,stdin=None,want=None,js=None):
    d=ROOT/folder
    payload=(d/stdin).read_bytes() if stdin else b''
    command=[js] if js else [sys.executable,'-ISB']
    result=subprocess.run([*command,*argv],cwd=d,input=payload,capture_output=True,timeout=240)
    if result.returncode:raise SystemExit(str(argv[:1])+' '+result.stderr.decode(errors='replace')[-750:])
    if want:assert json.loads(result.stdout)==json.loads((d/want).read_bytes()),(folder,want)
    print('OK',folder,argv[0],flush=True)
    return result.stdout

def main():
    if not __debug__ or sys.version_info<(3,11):raise SystemExit('Use Python 3.11+ with assertions enabled.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--node',metavar='EXECUTABLE',help='Also run generated tests in a local Node runtime')
    p.add_argument('--no-manifest',action='store_true',help='Skip the file inventory in an edited working copy')
    o=p.parse_args()
    if not o.no_manifest:digests()
    discover='import sys,unittest;sys.path.insert(0,".");unittest.main(module=None,argv=["cases","discover"])'
    for suite in ('earlier/address','earlier/usage','opencode/renderer'):
        run(suite,['-c',discover])
    counts=json.loads(run('earlier/instructions',['ledger.py'],stdin='example.jsonl'))
    assert counts['requests']==2 and counts['cli_turns']==3
    hint=run('.',['earlier/packages/hint.py','opencode/prototype/example/source/subtotal.py','--issue','subtotal units price'])
    assert b'subtotal_cents' in hint
    for args in ('recalculate.py','extensions.py','profile/test_decisions.py','pointers/check_receipts.py',
                 'guide/test_message.py','guide/stats.py --test','explorer/build.py --check'):
        run('opencode',args.split())
    run('opencode',['guide/stats.py','data/guide.csv'],want='guide/results.json')
    run('engineering',['scorecard.py','--check'])
    run('engineering',['explorer/create.py','--check'])
    for folder in ('live','verify','transfer'):
        args=['analyze.py']
        if folder=='live':args.append('../aggregate/continuations.json')
        run('engineering/'+folder,[*args,'--check'])
    run('engineering/advisor',['controls.py'],want='results.json')
    for name in ('test_core','test_budgets'):run('engineering/margins',[name+'.py','--check'])
    run('engineering/margins',['compile_patch.py'],stdin='example.json',want='example-result.json')
    for test in ('test','test_export'):run('engineering/clocks',[test+'.py'])
    run('engineering/clocks',['inspect_export.py'],stdin='example.json',want='example-report.json')
    run('engineering/receipts',['tests.py'],want='results.json')
    for mode,key in [('capture','sample'),('net','net'),('recover','example')]:
        run('engineering/receipts',['check.py',mode],stdin=key+'.json',want=key+'-out.json')
    if o.node:
        exe=shutil.which(o.node)
        if not exe:raise SystemExit('Specify an installed Node executable.')
        for test in ('opencode/local-title/test_policy','opencode/prototype/test_selector',
                    'opencode/prototype/test_preview','opencode/pointers/test_gate','engineering/retainer/checks/test'):
            run('.', [test+'.mjs'],js=str(Path(exe).resolve()))
    print('Earlier checks passed. The agent-actions, investigations, earlier-edits and coding-corrections directories have separate verifiers.')
if __name__=='__main__':main()
