"""
Deploy the GRI FANUC integration to a controller (ROBOGUIDE virtual robot or real R-30iB / R-30iB Plus).

Steps (all by default, or pick some):
  build      compile karel/gri_comm_background.kl with ktrans (server IP baked in, so the
             program sets up client C3: itself) and TP/*.LS with maketp
  upload     FTP the .pc and .tp files to MD:
  configure  set $KAREL_ENB via the web KCL
  status     show $KAREL_ENB, $HOSTC_CFG[3] and the GRI registers
  test       (only if asked for) run a TP program by KCL, then show R[149]/R[150]/R[152]
             and the KAREL log UD1:gri_comm_background.txt

Needs the controller options R632 (KAREL) and R648 (User Socket Messaging), and FANUC
WinOLPC (ships with ROBOGUIDE) for ktrans/maketp.

Examples:
  python deploy_roboguide.py --server-ip 192.168.1.20
  python deploy_roboguide.py --robot 192.168.1.10 --steps upload configure
  python deploy_roboguide.py --steps status
  python deploy_roboguide.py --steps test --test-program GRI_EXAMPLE_ASYNC
"""

import argparse
import ftplib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

FANUC_DIR = Path(__file__).resolve().parent.parent
WINOLPC_BIN = Path(r"C:\Program Files (x86)\FANUC\WinOLPC\bin")
# programs to compile; gri_common_const.kl is %INCLUDEd by gri_comm_background.kl
KAREL_PROGRAMS = ("gri_comm_background.kl", "gri_web_run.kl")
CLIENT = 3  # C3:, must match CLIENT_TAG in gri_common_const.kl
STEPS = ("build", "upload", "configure", "status")


def run(cmd: list, cwd: Path) -> str:
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors="replace")
    out = (res.stdout or "") + (res.stderr or "")
    if res.returncode != 0:
        sys.exit(f"{cmd[0]} failed:\n{out}")
    return out


def latest_workcell_robot() -> Path:
    cells = Path.home() / "Documents" / "My Workcells"
    if not cells.is_dir():  # Documents may be redirected to another drive
        cells = Path("D:/") / Path.home().relative_to(Path.home().anchor) / "Documents" / "My Workcells"
    robots = sorted(cells.glob("*/Robot_1"), key=lambda p: p.parent.stat().st_mtime, reverse=True)
    if not robots:
        sys.exit(f"no workcell found under {cells}, pass --workcell")
    return robots[0]


def write_robot_ini(build_dir: Path, robot_dir: Path, version: str) -> None:
    """maketp needs a robot.ini that points at the workcell's robot (as WinOLPC Setrobot writes it)."""
    v = version.replace(".", "")
    build_dir.joinpath("robot.ini").write_text(
        "[WinOLPC_Util]\n"
        f"Robot=\\{robot_dir.drive[0]}{str(robot_dir)[2:]}\n"
        f"Version={version}\n"
        f"Path={WINOLPC_BIN.parent}\\Versions\\{v}\\bin\n"
        f"Support={robot_dir}\\support\n"
        f"Output={robot_dir}\\output\n"
    )


def build(build_dir: Path, version: str, robot_dir: Path, server_ip: str) -> list:
    """Compile into build_dir; returns the produced files."""
    for kl in (FANUC_DIR / "karel").glob("*.kl"):
        shutil.copy(kl, build_dir)
    # bake the server IP into the KAREL program: it then sets up client C3: itself on start
    const = build_dir / "gri_common_const.kl"
    src, n = re.subn(r"SERVER_IP = '[^']*'", f"SERVER_IP = '{server_ip}'", const.read_text())
    if n != 1:
        sys.exit("SERVER_IP constant not found in gri_common_const.kl")
    const.write_text(src)
    # without a robot.ini, ktrans uses its basic KAREL support files, which is all GRI needs
    for main in KAREL_PROGRAMS:
        out = run([str(WINOLPC_BIN / "ktrans.exe"), main, "/ver", version], build_dir)
        if "Translation successful" not in out:
            sys.exit(f"ktrans {main} failed:\n{out}")
        print(f"built {main[:-3]}.pc")
    write_robot_ini(build_dir, robot_dir, version)
    for ls in sorted((FANUC_DIR / "TP").glob("*.LS")):
        shutil.copy(ls, build_dir)
        out = run([str(WINOLPC_BIN / "maketp.exe"), ls.name, "/config", "robot.ini"], build_dir)
        if "completed" not in out.lower() or "error" in out.lower():
            sys.exit(f"maketp {ls.name} failed:\n{out}")
    files = sorted(build_dir.glob("*.pc")) + sorted(build_dir.glob("*.tp"))
    print(f"built {sum(f.suffix == '.tp' for f in files)} TP programs")
    return files


def upload(robot: str, files: list) -> None:
    with ftplib.FTP(robot, timeout=30) as ftp:
        ftp.login()  # FANUC FTP accepts anonymous by default
        for f in files:
            with open(f, "rb") as fh:
                ftp.storbinary(f"STOR {f.name}", fh)
            print(f"uploaded {f.name}")


WEB_PORTS = [80, 3080]  # main web server, then the CGTP web server (port 80 sometimes hangs in ROBOGUIDE)


def kcl(robot: str, command: str) -> str:
    """Run one KCL command through the controller's web server and return its text output."""
    path = "/KCL/" + urllib.parse.quote(command, safe="$[]=.'")
    for port in list(WEB_PORTS):
        try:
            with urllib.request.urlopen(f"http://{robot}:{port}{path}", timeout=10) as r:
                html = r.read().decode("latin-1")
            break
        except OSError as e:
            if port == WEB_PORTS[-1]:
                sys.exit(f"web KCL not reachable on ports {WEB_PORTS}: {e}")
            print(f"web server on port {port} not answering ({e}), trying the next one")
            WEB_PORTS.remove(port)
    text = re.sub(r"<[^>]+>", "", html)
    m = re.search(r"\d+ " + re.escape(command.split()[0].upper()), text)
    return re.sub(r"=\s*\n\s*", "= ", text[m.start():].strip() if m else text.strip())


def set_var(robot: str, name: str, value: str) -> None:
    out = kcl(robot, f"SET VAR {name} = {value}")
    if re.search(r"error|invalid|not found", out, re.I):
        sys.exit(f"SET VAR {name} failed:\n{out}")
    print(f"{name} = {value}")


def configure(robot: str) -> None:
    # Only $KAREL_ENB here. Client C3: is set up by the KAREL program itself (SERVER_IP baked in
    # at build): setting $HOSTC_CFG[n].$REMOTE through the web KCL crashes the controller's
    # httpd (V9.40, "Exception in httpd: Memory access violation", needs a cold start).
    set_var(robot, "$KAREL_ENB", "1")


def status(robot: str) -> None:
    print(kcl(robot, "SHOW VAR $KAREL_ENB"), "\n")
    cfg = kcl(robot, f"SHOW VAR $HOSTC_CFG[{CLIENT}]")
    for field in ("COMMENT", "PROTOCOL", "OPER", "STATE", "REMOTE", "STRT_REMOTE", "SERVER_PORT"):
        m = re.search(rf"\.\${field}\s.*?=\s*(.*)", cfg)
        print(f"  C{CLIENT}: ${field} = {m.group(1).strip() if m else '?'}")
    for reg in (149, 150):
        print(f"  R[{reg}] = {numreg(robot, reg)}")


def numreg(robot: str, reg: int) -> str:
    # the web server lists all numeric registers in MD:NUMREG.VA ("  [150] = 0  'comment'")
    with urllib.request.urlopen(f"http://{robot}/MD/NUMREG.VA", timeout=15) as r:
        text = r.read().decode("latin-1")
    m = re.search(rf"\[{reg}\]\s*=\s*(\S+)", text)
    return m.group(1) if m else "?"


def karel_log(robot: str) -> str:
    lines = []
    try:
        with ftplib.FTP(robot, timeout=15) as ftp:
            ftp.login()
            ftp.retrlines("RETR UD1:gri_comm_background.txt", lines.append)
    except ftplib.all_errors as e:
        return f"(no KAREL log: {e})"
    return "\n".join(lines)


def test(robot: str, program: str, timeout_s: int = 90) -> None:
    """Start a TP program through the GRI_WEB_RUN KAREL helper (the web KCL refuses RUN) and wait for it."""
    url = f"http://{robot}/KAREL/GRI_WEB_RUN?prog={urllib.parse.quote(program)}"
    with urllib.request.urlopen(url, timeout=15) as r:
        print(re.sub(r"<[^>]+>", "", r.read().decode("latin-1")).strip())
    end = time.time() + timeout_s
    while time.time() < end:
        time.sleep(2)
        tasks = kcl(robot, "SHOW TASK " + program)
        if not re.search(r"Task status:\s*RUNNING", tasks):
            break
    else:
        print(f"{program} still running after {timeout_s} s")
    print(f"R[149] comm = {numreg(robot, 149)}, R[150] error = {numreg(robot, 150)}, R[152] data_2 = {numreg(robot, 152)}")
    print("--- KAREL log ---\n" + karel_log(robot))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--robot", default="127.0.0.1", help="controller IP (default: ROBOGUIDE on localhost)")
    ap.add_argument(
        "--server-ip",
        default="",
        help="rc_cube / rc_visard IP baked into the build, so the program sets up C3: itself "
        "(default: empty, C3: is set up via Host Comm)",
    )
    ap.add_argument("--version", default="V9.40-1", help="WinOLPC core version, e.g. V9.40-1, V8.30-1")
    ap.add_argument(
        "--workcell",
        type=Path,
        help="ROBOGUIDE robot folder for maketp, e.g. '.../My Workcells/GRI/Robot_1' (default: newest workcell)",
    )
    ap.add_argument("--steps", nargs="+", choices=STEPS + ("test",), default=list(STEPS))
    ap.add_argument("--test-program", help="TP program the test step runs (GRI_* or AAA_GRI_*)")
    args = ap.parse_args()
    if "test" in args.steps and not args.test_program:
        ap.error("the test step needs --test-program")

    with tempfile.TemporaryDirectory(prefix="gri_fanuc_") as tmp:
        files = []
        if "build" in args.steps or "upload" in args.steps:
            robot_dir = args.workcell or latest_workcell_robot()
            print(f"workcell robot: {robot_dir}")
            files = build(Path(tmp), args.version, robot_dir, args.server_ip)
        if "upload" in args.steps:
            upload(args.robot, files)
        if "configure" in args.steps:
            configure(args.robot)
        if "status" in args.steps:
            status(args.robot)
        if "test" in args.steps:
            test(args.robot, args.test_program)


if __name__ == "__main__":
    main()
