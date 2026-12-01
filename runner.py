"""AI 가 쓴 모델링 코드를 이 컴퓨터의 Blender 로 돌리고, UV 색 지도를 만들고, 칠한 시트를 입혀 GLB 로 내보낸다.

ComfyUI 노드(nodes.py)가 부른다. 별도 서버 없이 Blender 를 하위 프로세스로 실행한다.
Blender 위치: 환경변수 BLENDER_BIN → connectbase_codemodel.json 의 "blender" → PATH 의 blender → 흔한 설치 경로.
"""
import ast
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from glob import glob
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE / "kit"
TOOLS = HERE / "tools"
JOBS = Path(tempfile.gettempdir()) / "cb_codemodel"
JOB_TTL = 24 * 3600

SAFE_MODULES = {"math", "random"}
# 모델링 코드는 kit 함수와 math, random 만 쓴다. 파일, 시스템, bpy 에 손대는 이름은 막는다.
BANNED = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars", "getattr", "setattr", "delattr",
          "input", "breakpoint", "help", "memoryview", "bpy", "os", "sys", "subprocess", "shutil", "socket", "pathlib"}


def config():
    p = HERE / "connectbase_codemodel.json"
    if p.exists():
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def find_blender():
    cands = [os.environ.get("BLENDER_BIN"), config().get("blender"), shutil.which("blender")]
    sysname = platform.system()
    if sysname == "Windows":
        cands += sorted(glob(r"C:\Program Files\Blender Foundation\Blender *\blender.exe"), reverse=True)
    elif sysname == "Darwin":
        cands += ["/Applications/Blender.app/Contents/MacOS/Blender"]
    else:
        cands += sorted(glob("/opt/blender*/blender"), reverse=True) + ["/snap/bin/blender", "/usr/bin/blender"]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    raise RuntimeError(
        "Blender 를 찾지 못했습니다. Blender 4.2 이상을 설치하고, PATH 에 넣거나 환경변수 BLENDER_BIN 또는 "
        "custom_nodes/comfyui-connectbase-codemodel/connectbase_codemodel.json 의 \"blender\" 에 실행 파일 경로를 적어 주세요.")


def check_code(code):
    """AI 가 쓴 모델링 코드는 kit 함수, math, random 만 쓴다 (파일, 시스템, bpy 접근 금지)."""
    tree = ast.parse(code)
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            mods = [a.name.split(".")[0] for a in n.names] if isinstance(n, ast.Import) else [(n.module or "").split(".")[0]]
            bad = [m for m in mods if m not in SAFE_MODULES]
            if bad:
                raise ValueError(f"import 금지: {bad} (math, random 만 됩니다)")
        elif isinstance(n, ast.Name) and n.id in BANNED:
            raise ValueError(f"쓸 수 없는 이름: {n.id}")
        elif isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            raise ValueError(f"쓸 수 없는 속성: {n.attr}")
    if "finalize" in code:
        raise ValueError("finalize() 는 부르지 않습니다 (노드가 마지막에 부릅니다)")


def _cleanup():
    if not JOBS.exists():
        return
    now = time.time()
    for d in JOBS.iterdir():
        try:
            if d.is_dir() and now - d.stat().st_mtime > JOB_TTL:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def _py(script, *args, env=None):
    return subprocess.run([sys.executable, str(TOOLS / script), *map(str, args)], capture_output=True, text=True,
                          timeout=600, env={**os.environ, **(env or {})})


def build(code, size=2048):
    """코드 → Blender → OBJ + 재질 → UV 색 지도(layout), 모서리 안내(edges), 섬 마스크. 실패하면 ValueError(코드 탓) 를 낸다."""
    check_code(code)
    _cleanup()
    blender = find_blender()
    job = uuid.uuid4().hex[:12]
    d = JOBS / job
    d.mkdir(parents=True)
    head = ("import sys, os, math, random\nsys.path.insert(0, %r)\nfrom kit import *\nfrom kit_blob import blob, seg\n"
            "OUT = os.environ['OUT']\nreset()\nrandom.seed(7)\n" % str(KIT))
    (d / "m.py").write_text(head + code + "\nfinalize(OUT + '/asset')\n", encoding="utf-8")
    r = subprocess.run([blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(d / "m.py")],
                       capture_output=True, text=True, timeout=600, env={**os.environ, "OUT": str(d)}, cwd=str(d))
    log = [l for l in r.stdout.splitlines() if l.startswith(("FINAL", "BLOB"))]
    if not (d / "asset.obj").exists():
        err = [l for l in (r.stdout + r.stderr).splitlines()
               if "Error" in l or "error" in l or l.strip().startswith("File") or "line" in l]
        shutil.rmtree(d, ignore_errors=True)
        # 줄 번호를 AI 가 쓴 코드 기준으로 바꾼다 (앞에 붙인 머리 줄만큼 뺀다)
        off = head.count("\n")
        err = [re.sub(r'File "[^"]*m\.py", line (\d+)', lambda m: f"code line {int(m.group(1)) - off}", l) for l in err]
        raise ValueError("Blender 모델링 실패:\n" + "\n".join(err[-12:])[-1500:])
    u = _py("uvtools.py", d / "asset.obj", d / "asset", int(size))
    if u.returncode != 0:
        raise RuntimeError("UV 단계 실패: " + u.stderr[-800:])
    mats = json.loads((d / "asset_mats.json").read_text())
    return {"job": job, "layout": d / "asset_layout.png", "edges": d / "asset_edges.png", "mats": mats,
            "log": log + [u.stdout.strip()]}


def apply(job, paint_png, erode=2):
    """칠한 시트를 UV 섬에 맞춰 입히고(이음새 메움, 노멀 맵) GLB 바이트를 돌려준다."""
    d = JOBS / job
    if not job.isalnum() or not (d / "asset.obj").exists():
        raise ValueError("작업을 찾을 수 없습니다 (하루가 지나 지워졌거나 ComfyUI 가 다시 켜졌을 수 있습니다): " + job)
    (d / "paint.png").write_bytes(paint_png)
    for script, args in (("apply.py", (d / "asset", d / "paint.png")),
                         ("export_glb.py", (d / "asset.obj", d / "asset_tex.png", d / "asset_nrm.png", d / "asset.glb"))):
        r = _py(script, *args, env={"ERODE": str(int(erode))})
        if r.returncode != 0:
            raise RuntimeError("텍스처 입히기 실패: " + r.stderr[-800:])
    out = (d / "asset.glb").read_bytes()
    shutil.rmtree(d, ignore_errors=True)
    return out
