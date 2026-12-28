"""Self-contained, offline controls. No OpenCode account or configuration needed."""
import contextlib,io,json,sys,subprocess,tempfile,unittest
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import decisions as d

def tool(name,ok=True):
    return dict(type="tool", name=name, state={"status":"completed" if ok else "error"})
def msg(n,*parts):
    return dict(id=str(n), type="assistant", finish="tool-calls" if parts else "stop",
                content=list(parts))
def user():
    return dict(type="user",text="do-not-emit")
def export(*messages):
    return dict(info=dict(id="session-private-name",outcome="succeeded"),
                messages=[user(),*messages,dict(type="idle")])
def event(type,mid,**fields):
    return json.dumps(dict(type=type,sessionID="s",part=dict(
        type={"step_start":"step-start","step_finish":"step-finish","tool_use":"tool"}[type],
        messageID=mid,sessionID="s",**fields))).encode()
def valid_events():
    return [event("step_start","a"), event("tool_use","a",tool="read",state={"status":"completed"}),
            event("step_finish","a",reason="tool-calls"), event("step_start","b"),
            event("step_finish","b",reason="stop")]

class Tests(unittest.TestCase):
    def counts(self,*messages):
        return d.summarize([d.export_record(export(*messages))])["counts"]
    def test_batches(self):
        c=self.counts(msg(1,tool("read"),tool("glob")),msg(2,tool("patch")),msg(3))
        self.assertEqual((c["tool_events"],c["lookup_tool_events"],c["decisions"]),(3,2,3))
        self.assertEqual((c["additional_batched_lookups"],c["opening_lookup_only_then_edit_request"]),(1,1))
    def test_mixed(self):
        c=self.counts(msg(1,tool("read"),tool("bash"),tool("grep")),msg(2))
        self.assertEqual(c["completed_lookup_only_decisions"],0)
        self.assertEqual(c["lookup_events_batched_with_other_work_or_errors"],2)
    def test_failure(self):
        c=self.counts(msg(1,tool("read",False)),msg(2))
        self.assertEqual((c["tool_errors"],c["opening_lookup_only"]),(1,0))
    def test_unknown(self):
        c=self.counts(msg(1,tool("OTHER-PRIVATE-NAME")),msg(2))
        self.assertEqual(c["decisions_with_other_tool"],1)
        self.assertNotIn("PRIVATE",str(c))
    def test_boundary(self):
        c=self.counts(msg(1,tool("read")),user(),msg(2,tool("edit")),msg(3))
        self.assertEqual(c["sessions_with_multiple_user_entries"],1)
        self.assertEqual(c["opening_lookup_only_then_edit_request"],0)
        self.assertEqual(c["lookup_only_with_another_decision"],0)
    def test_cli(self):
        stream=b"\n".join(valid_events())
        result=subprocess.run([sys.executable,"-IB",str(root/"decisions.py"),"-"],input=stream,capture_output=True)
        self.assertEqual(result.returncode,0)
        self.assertEqual(json.loads(result.stdout)["counts"]["decisions"],2)
        self.assertEqual(result.stderr,b"")
    def test_weighting(self):
        a=d.events(valid_events())
        b=d.export_record(export(msg(1)))
        shares=d.summarize([a,b])["hypothetical_percent_of_decisions"]
        self.assertEqual(shares["one_per_session_equal_weight"],75)
        self.assertAlmostEqual(shares["one_per_session"],66.66667)
    def test_duplicate_session(self):
        a=d.events(valid_events())
        with self.assertRaises(d.Unsupported):d.summarize([a,a])
    def test_duplicate_message(self):
        with self.assertRaises(d.Unsupported):d.export_record(export(msg(1),msg(1)))
    def test_changed_identifier(self):
        stream=valid_events()
        stream[1]=stream[1].replace(b'"s"',b'"m"')
        with self.assertRaises(d.Unsupported):d.events(stream)
    def test_missing_start(self):
        with self.assertRaises(d.Unsupported):d.events(valid_events()[1:])
    def test_dropped_finish(self):
        with self.assertRaises(d.Unsupported):d.events(valid_events()[:-1])
    def test_incomplete(self):
        with self.assertRaises(d.Unsupported):d.export_record(export(msg(1,tool("read"))))
    def test_unsupported_message(self):
        with self.assertRaises(d.Unsupported):d.export_record(export(dict(type="unrecognized")))
    def test_no_file_echo(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"do-not-emit.json"
            p.write_text(json.dumps(export(msg(1)))+"error")
            result=subprocess.run([sys.executable,"-IB",str(root/"decisions.py"),str(p)],capture_output=True)
            self.assertEqual(result.returncode,2)
            self.assertEqual(result.stdout,b"")
            self.assertNotIn(b"do-not-emit",result.stderr)
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"tmp"
            p.symlink_to(root/"decisions.py")
            with self.assertRaises(d.Unsupported):d.read_source(p)
if __name__=="__main__":unittest.main()
