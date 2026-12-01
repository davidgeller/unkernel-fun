"""Offline tests for ux: python3 -m unittest discover tests"""
import importlib.machinery, importlib.util, io, os, sys, unittest
from contextlib import redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("ux", os.path.join(HERE, "..", "ux"))
spec = importlib.util.spec_from_loader("ux", loader)
ux = importlib.util.module_from_spec(spec)
loader.exec_module(ux)


def run(argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        a = ux.build_parser().parse_args(argv)
        a.fn(a)
    return buf.getvalue()


class Parsing(unittest.TestCase):
    def test_hostport(self):
        self.assertEqual(ux.split_hostport("example.com", 443), ("example.com", 443))
        self.assertEqual(ux.split_hostport("example.com:8080", 443), ("example.com", 8080))
        self.assertEqual(ux.split_hostport("http://example.com/x", 443), ("example.com", 80))
        self.assertEqual(ux.split_hostport("[::1]:22", 443), ("::1", 22))

    def test_ports(self):
        self.assertEqual(ux.parse_ports("22, 80,8000-8002"), [22, 80, 8000, 8001, 8002])
        with self.assertRaises(ValueError):
            ux.parse_ports("70000")

    def test_placeholder(self):
        self.assertTrue(ux.is_placeholder("198.18.0.4"))
        self.assertTrue(ux.is_placeholder("198.19.255.1"))
        self.assertFalse(ux.is_placeholder("93.184.216.34"))


class Catalog(unittest.TestCase):
    def test_catalog_shape(self):
        cats = ux.load_catalog()
        names = [c[0] for c in cats]
        self.assertIn("Network Diagnostics", names)
        self.assertIn("Games", names)
        sub = ux.build_parser()._subparsers._group_actions[0].choices
        for _, _, items in cats:
            for it in items:
                self.assertTrue(it["name"] and it["desc"])
                if it["kind"] == "builtin":
                    self.assertIn(it["cmd"][0], sub, it["name"])
                    # every built-in must parse with its default prompt values
                    argv = ux.build_argv(it, [d for _, d, _ in it["args"]])[2:]
                    ux.build_parser().parse_args(argv)
                else:
                    self.assertTrue(it.get("apk") or it.get("apt"), it["name"])

    def test_build_argv_flags(self):
        it = ux.B("x", ["ping"], "d", [("Host", "h", None), ("Port", "443", "-p"), ("Count", "", "-c")])
        self.assertEqual(ux.build_argv(it, ["a.com", "80", ""])[2:], ["ping", "a.com", "-p", "80"])
        it = ux.P("nc", "d", apk="netcat-openbsd", args=[("Args", "", "")])
        self.assertEqual(ux.build_argv(it, ["-zv 'a b' 1"]), ["nc", "-zv", "a b", "1"])

    def test_install_argv(self):
        it = ux.P("htop", "d", apk="htop", apt="htop")
        with mock.patch.object(ux, "pkg_manager", return_value="apk"), \
             mock.patch.object(ux, "sudo_prefix", return_value=["sudo"]):
            self.assertEqual(ux.install_argv(it), ["sudo", "apk", "add", "htop"])
        it = ux.P("robots", "d", apt="bsdgames")
        with mock.patch.object(ux, "pkg_manager", return_value="apk"):
            self.assertIsNone(ux.install_argv(it))


class Offline(unittest.TestCase):
    def test_ipcalc(self):
        out = run(["ipcalc", "192.168.1.10/24"])
        self.assertIn("192.168.1.255", out)
        self.assertIn("254", out)

    def test_dns_doh(self):
        fake = {"Status": 0, "Answer": [{"name": "example.com", "type": 1, "TTL": 60, "data": "93.184.215.14"}]}
        with mock.patch.object(ux, "http_json", return_value=fake), \
             mock.patch.object(ux, "resolve", return_value=("198.18.0.7", 0.001)):
            out = run(["dns", "example.com", "-t", "A"])
        self.assertIn("93.184.215.14", out)
        self.assertIn("placeholder", out)

    def test_world_ping_table(self):
        m = {"status": "finished", "results": [
            {"probe": {"city": "Paris", "country": "FR"}, "result": {"stats": {"min": 1.0, "avg": 2.0, "max": 3.0, "loss": 0}}},
            {"probe": {"city": "Tokyo", "country": "JP"}, "result": {"stats": {"min": 9.0, "avg": 9.5, "max": 10.0, "loss": 0}}}]}
        calls = []

        def fake(url, data=None, **kw):
            calls.append((url, data))
            return {"id": "abc"} if data else m

        with mock.patch.object(ux, "http_json", side_effect=fake), mock.patch.object(ux.time, "sleep"):
            out = run(["world", "ping", "example.com", "--limit", "2", "--from", "Europe"])
        self.assertIn("Tokyo", out)
        self.assertEqual(calls[0][1]["locations"], [{"magic": "Europe"}])
        self.assertEqual(calls[0][1]["measurementOptions"], {"packets": 3})

    def test_whois_referral(self):
        replies = {"whois.iana.org": "refer: whois.example-registry.net\n",
                   "whois.example-registry.net": "Domain Name: EXAMPLE.COM\nRegistrar: Test\nJunk: x\n"}
        with mock.patch.object(ux, "whois_query", side_effect=lambda s, q: replies[s]):
            out = run(["whois", "example.com"])
        self.assertIn("Registrar: Test", out)
        self.assertNotIn("Junk", out)


TUI_SCRIPT = r"""
import importlib.machinery, importlib.util, os, sys
loader = importlib.machinery.SourceFileLoader("ux", sys.argv[1])
spec = importlib.util.spec_from_loader("ux", loader); ux = importlib.util.module_from_spec(spec)
loader.exec_module(ux)
bindir = sys.argv[2]; os.environ["PATH"] = bindir + ":" + os.environ["PATH"]
fake = os.path.join(bindir, "fakeprog")
ux.CATALOG[:] = [("Test", "t", [ux.P("fakeprog", "fake", apk="fakeprog", apt="fakeprog", pause=True)])]
ux.install_argv = lambda it: ["sh", "-c", "printf '#!/bin/sh\\necho FAKEPROG-RAN\\n' > %s && chmod +x %s" % (fake, fake)]
ux.main([])
"""


@unittest.skipUnless(sys.platform.startswith("linux"), "needs a Linux pty")
class TuiInstallThenRun(unittest.TestCase):
    """Regression: installing a package then running it crashed with endwin() returned ERR."""

    def test_install_then_run(self):
        import pty, select, struct, fcntl, termios, tempfile, time
        tmp = tempfile.mkdtemp()
        script = os.path.join(tmp, "drive.py")
        with open(script, "w") as f:
            f.write(TUI_SCRIPT)
        pid, fd = pty.fork()
        if pid == 0:
            os.environ.update(TERM="xterm-256color", LANG="C.UTF-8", UX_NO_SPLASH="1",
                              HOME=tmp)
            os.execv(sys.executable, [sys.executable, script,
                                      os.path.join(HERE, "..", "ux"), tmp])
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        out = b""

        def pump(t):
            nonlocal out
            end = time.time() + t
            while time.time() < end:
                r, _, _ = select.select([fd], [], [], 0.05)
                if r:
                    try:
                        out += os.read(fd, 65536)
                    except OSError:
                        return
        pump(1.0)
        # Enter (install prompt) -> y (install, then run) -> Enter (back) -> Enter (run again) -> Enter -> q
        for key in (b"\r", b"y", b"\r", b"\r", b"\r", b"q"):
            os.write(fd, key)
            pump(0.6)
        _, status = os.waitpid(pid, 0)
        text = out.decode("utf-8", "replace")
        self.assertNotIn("Traceback", text)
        self.assertGreaterEqual(text.count("FAKEPROG-RAN"), 2)
        self.assertEqual(os.waitstatus_to_exitcode(status), 0)


if __name__ == "__main__":
    unittest.main()
