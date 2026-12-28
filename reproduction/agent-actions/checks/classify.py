"""Lexical labels only. No shell interpretation, safety judgement or command dispatch."""
import re,shlex
VERBS=set('test tests build check run-tests lint typecheck type-check fmt format verify validate ci all vet clippy nextest test-unit unit test:unit test:ci integration-test'.split())
DIRECT=set('pytest pyright mypy eslint stylelint xcodebuild gofmt shellcheck tap jest vitest mocha javac swiftformat biome cargo-test cargo-nextest'.split())
FAMILY=set('cargo go make gmake zig swift npm pnpm yarn bun deno cmake gradle gradlew ./gradlew mvn mvnw ./mvnw dotnet mix bazel sbt ruff nx turbo uv just task tox'.split())
INSPECT=set('rg grep sed cat head tail wc ls find fd stat tree pwd which'.split())
REVIEW=set('status diff log branch show rev-parse worktree ls-tree remote blame grep ls-files'.split())
def command(s):
    if type(s)!=str or not s or len(s)>65536 or any(i in s for i in ('\0','\n','\r',';','$(',chr(96),'<','>','|','&')):return 'unknown'
    try:a=shlex.split(s,posix=True)
    except ValueError:return 'unknown'
    if not a:return 'unknown'
    if a[0]=='env':
        a=a[1:]
        while a and re.match(r'^[A-Za-z_][A-Za-z_0-9]*=',a[0]):a=a[1:]
    if a[:1]==['nova']:
        a=a[1:]
        while a and a[0] in ('--compact','--verbose','--quiet'):a=a[1:]
        if a[:2]==['run','--']:a=a[2:]
        if a[:1]==['history']:return 'history'
    if a[:2]==['nix','develop'] and '-c' in a:a=a[a.index('-c')+1:]
    if a[:2] in (['uv','run'],['uvx','run'],['bun','x']):a=a[2:]
    if a[:1]==['npx']:a=a[1:]
    if not a:return 'unknown'
    v,*args=a
    first=args[0] if args else ''
    if v=='git' and first=='diff' and '--check' in args[:args.index('--') if '--' in args else len(args)]:return 'whitespace'
    if v=='git' and first in REVIEW:return 'review'
    if v in INSPECT:return 'observe'
    if v in DIRECT:return 'check'
    if re.fullmatch(r'python(?:3(?:\.[0-9]+)?)?',v) and first=='-m' and len(args)>1 and args[1] in ('pytest','unittest','compileall','mypy','py_compile','ruff'):return 'check'
    if v=='cargo' and first.startswith('+'):args=args[1:]
    if v in ('npm','pnpm','yarn','bun') and args and args[0]=='run':args=args[1:]
    if v in ('npm','pnpm','yarn','bun') and args and args[0] in DIRECT:return 'check'
    if v=='npm' and args[:1]==['ci']:return 'unknown'
    if v in FAMILY and args and args[0] in VERBS:return 'check'
    if v=='cmake' and first=='--build':return 'check'
    if v=='tsc' and '--noEmit' in args:return 'check'
    return 'unknown'
def test():
    for t in ['nova --compact nix develop -c make check','nova run -- npm run build','nova cargo +stable test','nova uv run pytest -q','nova --compact make build','python3.13 -m pytest -q','swift test','cargo clippy --all-targets','go test ./...','npm run typecheck','env A=b pnpm test']:
        assert command(t)=='check',t
    for t in ['npm ci','npm install build','git diff -- --check','nova history','git status','test -s file','echo go test','./test.sh','pytest | tail','make check; exit','go test && make test','go test\nbuild','cargo build >file','pytest $(date)','go test &','git add file','runner --check','nova run -- sh -c "make check"','nova --builder machine make cli','nix develop -c echo check','echo "oops',None]:
        assert command(t)!='check'
    assert command('git diff --cached --check')=='whitespace'
    assert command('git diff -- --check')=='review'
    assert command('nova history logs 0')=='history'
    assert command('rg pattern')=='observe'
    assert command('nova run --')=='unknown'

if __name__=="__main__":
    if not __debug__:raise SystemExit(2)
    test()
    print("ok")
