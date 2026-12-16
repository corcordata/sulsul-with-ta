"""Mac 版的字库语言：Mac 的游戏包里所有语言的字库都在（Windows 只装选的那种），
光数「哪种语言的表最多」会选错（真机上选成了捷克语）。这里摆一个所有语言都在、
而且捷克语表最多的假游戏，看小转发程序怎么选：

  ① SulSulBridge.cfg 写了 "language": "CHS_CN" → 用简体中文
  ② 没写，EA app 日志里启动游戏那行是 locale[zh_CN] → 也用简体中文
  ③ 两样都没有 → 照旧数表（这里会选成捷克语，只证明退路还在）
  ④ 接着③（存下了捷克语的名字）再写 CHS_CN → 存下的旧名字不能再用

不用游戏、不用服务器：直接问小转发程序的 /local/names。
用法（在仓库根目录）：server/.venv/bin/python tests/e2e_locale.py   （本机要有 dotnet）
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from e2e import build_bridge  # noqa: E402
from make_strings import key, package, stbl  # noqa: E402

PORT = 47939            # 不跟真在跑的那个（47931）撞
WORD = "mixer_social_Kiss_targeted_romance"


def fake_game(root: Path) -> tuple[Path, Path]:
    game, sims = root / "game", root / "The Sims 4"
    (sims / "Mods").mkdir(parents=True)
    client = game / "Data" / "Client"
    package(str(client / "Strings_ENG_US.package"), [(0x00000000, 1, stbl([(key(WORD), "Kiss")]), True)])
    package(str(client / "Strings_CHS_CN.package"), [(0x02000000, 1, stbl([(key(WORD), "亲吻")]), True)])
    package(str(client / "Strings_CZE_CZ.package"), [(0x03000000, 1, stbl([(key(WORD), "Políbit")]), True),
                                                     (0x03000000, 2, stbl([(key("x"), "x")]), True)])
    return game, sims


def ask(sims: Path) -> str:
    body = json.dumps({"dir": str(sims), "keys": [key(WORD)]}).encode()
    for _ in range(40):
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{PORT}/local/names", data=body,
                                         headers={"Content-Type": "application/json"})
            out = json.loads(urllib.request.urlopen(req, timeout=15).read())
            if out.get("ready"):
                return out["names"].get(str(key(WORD)), "")
        except OSError:
            pass
        time.sleep(0.25)
    raise AssertionError("小转发程序没回 /local/names")


def run(bridge: Path, game: Path, sims: Path, cfg: dict, ea_log: str, fresh: bool = True) -> str:
    folder = bridge.parent
    if fresh:
        (folder / "SulSulBridge.names.json").unlink(missing_ok=True)   # 上一轮查到的不算
    (folder / "SulSulBridge.cfg").write_text(json.dumps(dict({"server": "http://127.0.0.1:9", "token": "t", "port": PORT}, **cfg)))
    env = dict(os.environ, SULSUL_GAME_DIR=str(game), SULSUL_EA_LOG=ea_log)
    with open(folder / "bridge.log", "w") as log:
        proc = subprocess.Popen([str(bridge)], cwd=folder, stdout=log, stderr=subprocess.STDOUT, env=env)
    try:
        return ask(sims)
    finally:
        proc.terminate()
        proc.wait(10)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="sulsul-locale-"))
    print("编小转发程序、摆一个所有语言都在的假游戏…", flush=True)
    bridge = build_bridge(tmp / "bridge")
    game, sims = fake_game(tmp)
    log = tmp / "EADesktop.log"
    log.write_text("2026-12-15 INFO launch cwd[/Applications/EA Games/The Sims 4.app] args[] locale[en_US] isTrial[false]\n"
                   "2026-12-15 INFO launch cwd[/Applications/EA Games/The Sims 4.app] args[] locale[zh_CN] isTrial[false]\n")
    none = str(tmp / "no-such.log")

    got = run(bridge, game, sims, {"language": "CHS_CN"}, none)
    assert got == "亲吻", f"cfg 写了 CHS_CN，拿到的是 {got!r}"
    print("  ✓ cfg 里写了 language: CHS_CN → 简体中文", flush=True)

    got = run(bridge, game, sims, {}, str(log))
    assert got == "亲吻", f"EA 日志最后一次是 zh_CN，拿到的是 {got!r}"
    print("  ✓ cfg 没写，EA app 日志最后一次启动是 locale[zh_CN] → 简体中文", flush=True)

    got = run(bridge, game, sims, {}, none)
    assert got == "Políbit", f"都没有时应照旧数表，拿到的是 {got!r}"
    print("  ✓ 两样都没有 → 照旧数表", flush=True)

    got = run(bridge, game, sims, {"language": "CHS_CN"}, none, fresh=False)
    assert got == "亲吻", f"上回存下的是捷克语，换成 CHS_CN 后拿到的是 {got!r}"
    print("  ✓ 上回存下的是别的语言的名字 → 语言变了就不用旧的", flush=True)
    print("全部通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
