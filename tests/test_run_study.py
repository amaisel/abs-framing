import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_study.py"


def _run_study():
    spec = importlib.util.spec_from_file_location("run_study", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_synthetic_run_does_not_write_over_the_real_results(monkeypatch, tmp_path):
    """Run main() up to its first step and see which folder it made."""
    mod = _run_study()

    class Stop(Exception):
        pass

    def stop(args):
        raise Stop

    monkeypatch.setattr(mod, "load", stop)

    def folder(name, *argv):
        cwd = tmp_path / name
        cwd.mkdir()
        monkeypatch.chdir(cwd)
        monkeypatch.setattr("sys.argv", ["run_study.py", *argv])
        try:
            mod.main()
        except Stop:
            pass
        return sorted(str(p.relative_to(cwd)) for p in cwd.rglob("*") if not any(p.iterdir()))

    assert folder("a", "--synthetic") == ["results/synthetic"]
    assert folder("b") == ["results"]
    assert folder("c", "--synthetic", "--out", "elsewhere") == ["elsewhere"]
