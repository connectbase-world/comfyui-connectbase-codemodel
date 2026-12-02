"""코드로 3D 소품 만들기 (ConnectBase AI 가 모델링 코드 → 이 컴퓨터의 Blender → UV 색 지도 → 색칠 → GLB).

흐름:
  1. CBCodeModelBuild: ConnectBase 앱의 AI 가 이 묶음의 스킬(skills/connectbase-3d-prop-modeling)을 받아 kit 코드를 쓴다.
     (코드를 이미 받았으면 그대로 쓴다. ConnectBase 어시스턴트는 로컬 실행기의 read_skill 로 스킬을 읽고 code 칸에 직접 넣는다.)
     이 컴퓨터의 Blender 가 코드를 돌려 메시, UV 재질 색 지도(layout), 모서리 안내(edges), 색칠 지시문을 낸다.
     Blender 오류면 오류를 AI 에게 돌려줘 다시 쓰게 한다.
  2. (선택) 색칠. 어떤 그림 모델이든 layout, edges, 색칠 지시문을 받아 같은 크기 시트를 내면 된다:
     - CBPaintSheetConnectBase: ConnectBase 앱에 등록한 그림 모델 (Gemini 이미지, OpenRouter 이미지 모델 등, 내 GPU 불필요)
     - ComfyUI 안의 로컬 모델 (Qwen-Image 2.1 등)
     색칠을 건너뛰려면 layout 을 그대로 CBCodeModelApply 에 넣는다 (재질 단색).
  3. CBCodeModelApply: 칠한 시트를 UV 섬에 맞춰 입히고(이음새 메움, 노멀 맵) GLB 로 내보낸다.

AI 호출: ConnectBase 공개 AI API (POST {url}/v1/public/ai/chat, 헤더 X-Public-Key). 앱에 AI 키가 등록되어 있어야 한다.
설정: 이 폴더의 connectbase_codemodel.json ({"url": "https://api.connectbase.world", "public_key": "cb_pk_...", "blender": "..."})
또는 환경변수 CONNECTBASE_AI_URL, CONNECTBASE_AI_KEY, BLENDER_BIN.
"""
import base64
import io
import json
import os
import re
import urllib.error
import urllib.request

import numpy as np
import torch
from PIL import Image

from comfy_api.latest._util import File3D

from . import runner

# 모델링 요령은 이 묶음의 skills/connectbase-3d-prop-modeling/SKILL.md 다 (설치가 필요한 스킬이라 ConnectBase 카탈로그가 아니라
# 이 묶음에 들어 있다). 노드가 AI 요청에 직접 붙인다. skill 칸에 앱 스킬 slug 를 넣으면 그 앱 스킬을 대신 쓴다.
SKILL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skills", "connectbase-3d-prop-modeling", "SKILL.md")


def _bundled_skill():
    with open(SKILL_FILE, encoding="utf-8") as f:
        text = f.read()
    return re.sub(r"^---\n.*?\n---\n", "", text, count=1, flags=re.S).strip()
SYSTEM = "Write the Blender build code for the requested game prop with the modeling kit. Reply with one python code block only."


def _ai_config():
    cfg = runner.config()
    url = os.environ.get("CONNECTBASE_AI_URL") or cfg.get("url") or "https://api.connectbase.world"
    key = os.environ.get("CONNECTBASE_AI_KEY") or cfg.get("public_key") or ""
    return url.rstrip("/"), key


def _chat(messages, skill, max_tokens=24000):
    url, key = _ai_config()
    if not key:
        raise RuntimeError("ConnectBase 공개 키가 없습니다. custom_nodes/comfyui-connectbase-codemodel/connectbase_codemodel.json 의 "
                           "public_key 에 앱의 공개 키(cb_pk_...)를 넣거나, code 칸에 모델링 코드를 직접 넣어 주세요.")
    # 추론 모델은 생각에 토큰을 많이 써서 8000 이면 코드가 중간에 잘린다
    payload = {"messages": messages, "maxTokens": max_tokens, "temperature": 0.4, "timeoutSeconds": 600}
    if skill:
        payload["skills"] = [skill]  # 앱 스킬 본문을 서버가 붙인다 (콘솔 > AI 도구 > 스킬)
    else:
        payload["messages"] = [{"role": "system", "content": _bundled_skill()}] + messages
    req = urllib.request.Request(f"{url}/v1/public/ai/chat", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "X-Public-Key": key})
    try:
        with urllib.request.urlopen(req, timeout=630) as r:
            out = json.loads(r.read())
    except urllib.error.HTTPError as e:
        msg = e.read()[:500].decode(errors="replace")
        if "skill_not_found" in msg:
            raise RuntimeError(f"앱에 스킬 '{skill}' 이 없습니다. skill 칸을 비우면 이 묶음에 든 모델링 요령을 씁니다.") from e
        raise RuntimeError(f"ConnectBase AI 호출 실패 ({e.code}): {msg}") from e
    return (out.get("content") or ""), (out.get("finishReason") or "")


def _extract_code(text):
    m = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    if m:
        code = max(m, key=len)
    else:  # 닫는 ``` 가 없는 답 (잘렸거나 빠뜨림): 여는 줄만 걷어 낸다
        code = re.sub(r"^\s*```[a-zA-Z]*\s*\n", "", text)
    lines = [l for l in code.splitlines() if not re.match(r"\s*(from kit|import bpy|reset\(\)|finalize\()", l)]
    return "\n".join(lines).strip()


def _img(path):
    im = Image.open(path).convert("RGB")
    return torch.from_numpy(np.asarray(im).astype(np.float32) / 255.0)[None]


def paint_prompt(description, mats, detail, has_ref=True):
    legend = "; ".join(f"color rgb{tuple(v)} = {k.replace('_', ' ')}" for k, v in mats.items())
    head = (f"<image1> is the flattened UV texture sheet of a 3D game model of {description}. Each flat colored region is one piece of the model; ")
    guide = ("<image2> is an edge guide at the exact same positions: ivory lines mark outward edges that catch light, charcoal lines mark inward folds "
             "in shadow; these are only location codes, never paint them as lines. ")
    if not has_ref:  # 참고 그림이 없으면 재질 이름이 곧 색과 질감 지시다
        return (head + "its flat color is only an ID, the NAME tells the real material and color to paint: " + legend + ". " + guide +
                "Repaint <image1> as a finished stylized hand-painted game texture: paint every region in the real color and material its name says "
                "(for example metal is grey and brushed, wood is brown with grain, glass is dark and glossy, rubber is near black, paint keeps its named color), "
                + detail + ", gentle highlights where the ivory marks are and soft shadow where the charcoal marks are, light wear on corners. "
                "Keep every region exactly where it is with the same shape and size; paint each region fully to its borders; keep the white background white; "
                "no drawn lines or borders between regions, no text, no labels, no lighting gradient across the whole sheet.")
    return (head + "its flat color tells the material: " + legend + ". " + guide +
            "Repaint <image1> as a finished hand-painted game texture in the art style and colors of <image3>: " + detail +
            ", gentle uneven highlights where the ivory marks are and soft shadow where the charcoal marks are, light wear on corners. "
            "Keep every region exactly where it is with the same shape and size; paint each region fully to its borders; "
            "keep the white background white; replace all guide marks with finished paint, no drawn lines or borders between regions, "
            "no text, no labels, no lighting gradient across the whole sheet.")


class CBCodeModelBuild:
    CATEGORY = "3d/modeling"
    FUNCTION = "run"
    RETURN_TYPES = ("IMAGE", "IMAGE", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("uv_layout", "edge_guide", "paint_prompt", "job", "code")
    DESCRIPTION = ("ConnectBase AI 가 설명대로 Blender 모델링 코드를 쓰고(또는 code 칸의 코드를 그대로 쓰고), 이 컴퓨터의 Blender 로 "
                   "소품 3D 를 만들어 UV 재질 색 지도와 모서리 안내 그림, 색칠 지시문을 낸다. Blender 오류가 나면 AI 에게 돌려줘 다시 쓰게 한다.")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "description": ("STRING", {"multiline": True, "default": "a wooden kitchen sink cabinet with two doors, a stone countertop and a steel basin with a faucet",
                                       "tooltip": "만들 물건 (영어 권장): 무엇인지, 크기, 부품, 재질"}),
            "paint_detail": ("STRING", {"default": "material-appropriate surface detail, wood grain on wood, brushed metal on metal",
                                        "tooltip": "색칠할 때 질감 지시"}),
            "max_tries": ("INT", {"default": 3, "min": 1, "max": 6, "tooltip": "Blender 오류 시 AI 가 다시 쓰는 횟수"}),
            "uv_size": ([2048, 4096, 1024], {"default": 2048}),
        }, "optional": {
            "reference": ("IMAGE", {"tooltip": "색칠 참고 그림. 없으면 재질 이름대로 칠한다"}),
            "code": ("STRING", {"multiline": True, "default": "",
                                "tooltip": "모델링 코드(이미 쓴 코드). 비우면 앱의 AI 가 스킬을 읽고 쓴다"}),
            "skill": ("STRING", {"default": "", "tooltip": "비우면 이 묶음의 모델링 요령(skills/connectbase-3d-prop-modeling)을 쓴다. 앱 스킬 slug 를 넣으면 그 앱 스킬을 쓴다"}),
        }}

    def run(self, description, paint_detail, max_tries, uv_size, reference=None, code="", skill=""):
        has_ref = reference is not None
        given = _extract_code(code) if (code or "").strip() else ""
        if given:  # 호출한 쪽(ConnectBase 어시스턴트 등)이 쓴 코드를 그대로 돌린다. 오류는 그쪽이 고쳐서 다시 부른다.
            try:
                out = runner.build(given, int(uv_size))
            except ValueError as e:
                raise RuntimeError("모델링 코드 실행 실패 (코드를 고쳐 다시 실행하세요):\n" + str(e)[:1500]) from e
            return (_img(out["layout"]), _img(out["edges"]), paint_prompt(description, out["mats"], paint_detail, has_ref), out["job"], given)
        messages = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": f"Model this object: {description}"}]
        last_err = ""
        for _ in range(int(max_tries)):
            text, finish = _chat(messages, (skill or "").strip())
            code = _extract_code(text)
            if finish == "length" or not code.strip():  # 답이 잘렸다: 더 짧고 완결된 코드를 다시 달라고 한다
                last_err = "AI 답이 길이 한도에서 잘렸습니다"
                messages += [{"role": "user", "content": "Your previous answer was cut off before the code ended. "
                              "Write the complete code again, more compact (under 100 lines, use loops), in one python code block."}]
                continue
            try:
                out = runner.build(code, int(uv_size))
            except ValueError as e:
                last_err = str(e)
                messages += [{"role": "assistant", "content": f"```python\n{code}\n```"},
                             {"role": "user", "content": f"That code failed:\n{last_err}\nFix it and reply with the full corrected code block only."}]
                continue
            return (_img(out["layout"]), _img(out["edges"]), paint_prompt(description, out["mats"], paint_detail, has_ref), out["job"], code)
        raise RuntimeError(f"AI 모델링 코드가 {max_tries}번 모두 실패했습니다. 마지막 오류: {last_err[:800]}")


def _data_uri(img_tensor):
    arr = (img_tensor[0].cpu().numpy() * 255).clip(0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _generic_prompt(prompt):
    # Qwen-Image 식 <imageN> 표시를 어느 모델이나 알아듣는 말로 바꾼다
    names = {"<image1>": "the first image", "<image2>": "the second image", "<image3>": "the third image"}
    for k, v in names.items():
        prompt = prompt.replace(k, v)
    return prompt[:1].upper() + prompt[1:] + " Return one edited image with exactly the same size and layout as the first image."


class CBPaintSheetConnectBase:
    CATEGORY = "3d/modeling"
    FUNCTION = "run"
    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("painted_sheet",)
    DESCRIPTION = ("ConnectBase 앱에 등록한 그림 모델(Gemini 이미지, OpenRouter 의 이미지 모델 등)로 UV 시트를 칠한다. "
                   "내 GPU 가 없어도 된다. provider, model 은 콘솔 > 설정 > AI 에 등록한 것만 쓸 수 있다.")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "uv_layout": ("IMAGE",),
            "edge_guide": ("IMAGE",),
            "paint_prompt": ("STRING", {"forceInput": True}),
            "provider": ("STRING", {"default": "", "tooltip": "앱에 등록한 공급자 (gemini, openai_compatible 등). 비우면 앱 기본 공급자"}),
            "model": ("STRING", {"default": "", "tooltip": "그림을 내는 모델 이름 (예: gemini-2.5-flash-image). 비우면 그 공급자의 설정 모델"}),
        }, "optional": {
            "reference": ("IMAGE", {"tooltip": "색, 그림체 참고 그림 (모델링 노드에 넣은 것과 같게)"}),
        }}

    def run(self, uv_layout, edge_guide, paint_prompt, provider="", model="", reference=None):
        url, key = _ai_config()
        if not key:
            raise RuntimeError("ConnectBase 공개 키가 없습니다 (connectbase_codemodel.json 의 public_key).")
        parts = [{"type": "text", "text": _generic_prompt(paint_prompt)},
                 {"type": "image_url", "image_url": {"url": _data_uri(uv_layout)}},
                 {"type": "image_url", "image_url": {"url": _data_uri(edge_guide)}}]
        if reference is not None:
            parts.append({"type": "image_url", "image_url": {"url": _data_uri(reference)}})
        payload = {"messages": [{"role": "user", "content": parts}], "timeoutSeconds": 300}
        if provider.strip():
            payload["provider"] = provider.strip()
        if model.strip():
            payload["model"] = model.strip()
        req = urllib.request.Request(f"{url}/v1/public/ai/chat", data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json", "X-Public-Key": key})
        try:
            with urllib.request.urlopen(req, timeout=330) as r:
                out = json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"ConnectBase 그림 모델 호출 실패 ({e.code}): {e.read()[:500].decode(errors='replace')}") from e
        images = out.get("images") or []
        if not images:
            raise RuntimeError(f"모델({out.get('provider', '')} {out.get('model', '')})이 그림을 돌려주지 않았습니다. 그림을 내는 모델"
                               "(Gemini 이미지 모델, OpenRouter 의 이미지 출력 모델 등)을 앱에 등록하고 provider, model 에 적어 주세요. "
                               "로컬 GPU 가 있으면 Qwen-Image 워크플로를, 칠하지 않으려면 단색 워크플로를 쓰세요.")
        src = images[0].get("url", "")
        if src.startswith("data:"):
            raw = base64.b64decode(src.split(",", 1)[1])
        else:
            with urllib.request.urlopen(src, timeout=120) as r:
                raw = r.read()
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        h, w = uv_layout.shape[1], uv_layout.shape[2]
        if im.size != (w, h):  # 모델이 크기를 바꿔 내면 시트 크기로 맞춘다 (위치는 비율로 유지)
            im = im.resize((w, h), Image.LANCZOS)
        return (torch.from_numpy(np.asarray(im).astype(np.float32) / 255.0)[None],)


class CBCodeModelApply:
    CATEGORY = "3d/modeling"
    FUNCTION = "run"
    RETURN_TYPES = ("FILE_3D_GLB",)
    RETURN_NAMES = ("model_3d",)
    DESCRIPTION = ("칠한 UV 시트를 코드 모델의 UV 섬에 맞춰 입히고(이음새 메움, 노멀 맵) GLB 로 내보낸다. "
                   "색칠 없이 재질 단색으로 내보내려면 uv_layout 을 그대로 넣는다.")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "job": ("STRING", {"forceInput": True}),
            "painted_sheet": ("IMAGE",),
            "seam_fill": ("INT", {"default": 2, "min": 0, "max": 12, "tooltip": "UV 섬 가장자리를 안쪽 색으로 덮는 폭(px). 이음새가 보이면 키운다"}),
        }}

    def run(self, job, painted_sheet, seam_fill):
        arr = (painted_sheet[0].cpu().numpy() * 255).clip(0, 255).astype(np.uint8)
        buf = io.BytesIO()
        Image.fromarray(arr).save(buf, format="PNG")
        return (File3D(io.BytesIO(runner.apply(job, buf.getvalue(), int(seam_fill))), "glb"),)


NODE_CLASS_MAPPINGS = {"CBCodeModelBuild": CBCodeModelBuild, "CBPaintSheetConnectBase": CBPaintSheetConnectBase,
                       "CBCodeModelApply": CBCodeModelApply}
NODE_DISPLAY_NAME_MAPPINGS = {"CBCodeModelBuild": "코드로 3D 모델링 (ConnectBase AI → Blender)",
                              "CBPaintSheetConnectBase": "UV 시트 색칠 (ConnectBase 등록 그림 모델)",
                              "CBCodeModelApply": "코드 모델에 색칠 입히기 (GLB)"}
