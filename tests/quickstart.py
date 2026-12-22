"""Run the README against a local release or GitHub in a fresh Linux home."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def check(game, source, runtime):
    with tempfile.TemporaryDirectory(prefix="liangyi-smoke-", dir="/var/tmp") as home:
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("PVZ_", "XDG_", "LIANGYI_")) and k != "GAME_ZIP"}
        env["HOME"] = home
        if source:
            env["LIANGYI_SOURCE"] = str(source.resolve())
            env["PVZ_ASSETS"] = str(runtime.resolve())
        readme = (ROOT / "README.md").read_text()
        install = next(line for line in readme.splitlines() if line.startswith("curl "))
        if source:
            install = 'cat "$LIANGYI_SOURCE/install.sh" | bash'
        for _ in range(2):
            subprocess.run(["bash", "-eo", "pipefail", "-c", install],
                           env=env, cwd=home, check=True)
        app = Path(home) / "pvz-games/fe-liangyi-2022"

        def cli(*args):
            proc = subprocess.run(["./pvz", *args], env=env, cwd=app,
                                  capture_output=True, text=True, timeout=180)
            if proc.returncode:
                raise RuntimeError((args[0], proc.stdout, proc.stderr))
            data = json.loads(proc.stdout)
            assert data["ok"] and "lease" not in data
            return data

        version = cli("version")
        assert version["version"] == "0.3.1" and version["worker_image"] == "pvz-worker-wine:0.3.1"
        start = cli("play", "--game", str(game.resolve()), "--scenario",
                    "scenarios/2022/scenario.json", "--seed", "random")
        try:
            assert start["flags"] == 2022 and start["boundary"]["phase"] == "fight"
            first = cli("observe", "--brief")
            assert first["phase"] == "fight" and first["flags"] == 2022 and first["sun"] == 9990
            before = cli("advance", "1100")
            cp = cli("checkpoint", "capture", "--name", "opening")
            cli("plant", "1", "1", "4")
            cli("advance", "300")
            back = cli("checkout", "opening")
            assert back["state_hash"] == cp["state_hash"] == before["state_hash"]
            cli("branch", "list")
            cli("checkpoint", "release", "opening")
        finally:
            assert cli("close")["closed"]
        assert cli("session", "list")["sessions"] == []
        print(json.dumps(dict(seed=start["seed"], flags=first["flags"], sun=first["sun"],
                              restored=True, closed=True)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("--source", type=Path, help="local scene repository")
    parser.add_argument("--runtime", type=Path, help="offline PvZ API directory")
    args = parser.parse_args()
    if bool(args.source) != bool(args.runtime):
        parser.error("supply both offline directories or neither")
    check(args.game, args.source, args.runtime)
