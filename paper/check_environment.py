"""Check that the installed software is the environment recorded for the experiments of the paper, and that a
reference execution gives the documented value.

    python paper/check_environment.py

Compares, with paper/requirements-complete.txt: the Python version (the first two numbers must agree; a
difference in the third is reported only), the version of every recorded package, and the commit of FIBlock-Python
where the installation recorded one. Then runs one execution. Exits with status 0 only if everything agrees.
"""
import importlib.metadata
import json
import platform
import sys
from pathlib import Path

RECORD = Path(__file__).resolve().parent / "requirements-complete.txt"


def recorded():
    """(python version, [(package, version or None, commit or None)]) from the record."""
    python, packages = None, []
    for line in RECORD.read_text().splitlines():
        if line.startswith("# python:"):
            python = line.split(":", 1)[1].strip()
        line = line.split("#")[0].strip()
        if not line:
            continue
        if " @ " in line:
            name, address = line.split(" @ ", 1)
            packages.append((name.strip(), None, address.rsplit("@", 1)[1].strip() if "@" in address else None))
        else:
            name, version = line.split("==")
            packages.append((name.strip(), version.strip(), None))
    return python, packages


def installed_commit(name):
    """The commit from which a package was installed, where the installation recorded it; otherwise None."""
    try:
        text = importlib.metadata.distribution(name).read_text("direct_url.json")
        return json.loads(text).get("vcs_info", {}).get("commit_id") if text else None
    except Exception:
        return None


def main() -> int:
    python, packages = recorded()
    here = platform.python_version()
    wrong = unverified = 0
    same_python = here.split(".")[:2] == (python or "").split(".")[:2]
    wrong += not same_python
    note = "" if here == python else ("   (third number differs: reported only)" if same_python else "   <-- differs")
    print(f"Python               recorded {python:44s} installed {here}{note}   [{platform.platform()}]")
    for name, version, commit in packages:
        try:
            installed = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            print(f"  {name:26s} recorded {version or 'commit ' + str(commit)[:12]:20s} NOT INSTALLED")
            wrong += 1
            continue
        if commit:
            found = installed_commit(name)
            if found is None:                       # installed in place from a working copy: there is no commit to compare
                unverified += 1
                print(f"  {name:26s} recorded {'commit ' + commit[:12]:20s} installed {installed}, in place from a working copy: its commit cannot be checked here")
                continue
            same = found.startswith(commit) or commit.startswith(found)
            shown = f"{installed}, commit {found[:12]}"
        else:
            same, shown = installed == version, installed
        wrong += not same
        print(f"  {name:26s} recorded {version or 'commit ' + commit[:12]:20s} installed {shown:36s} {'' if same else '<-- differs'}")
    import dependbench as dbench
    result = dbench.simulate(seed=1)
    value = result.metrics["water_removed_m3"]
    ok = abs(value - 48.57465536330982) < 1e-6
    print(f"dependbench {dbench.__version__}, model {result.provenance['model_profile']['id']} {result.provenance['model_profile']['version']}: "
          f"reference execution removes {value:.6f} m3 of water ({'as documented' if ok else 'DIFFERS from the documented 48.574655'})")
    if wrong:
        print(f"{wrong} item(s) differ from {RECORD.name}: this is not the recorded environment, and results may not repeat exactly.")
    else:
        print("environment check: passed" + (f" ({unverified} item could not be verified, see above)" if unverified else ""))
    return 0 if (ok and not wrong) else 1


if __name__ == "__main__":
    sys.exit(main())
