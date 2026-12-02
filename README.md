# comfyui-connectbase-codemodel

AI 가 게임 소품(가구, 가전, 건물, 차량, 무기 등)의 **Blender 모델링 코드**를 쓰고, **내 컴퓨터의 Blender** 가 그 코드로 3D 를 만든 뒤,
ComfyUI 가 UV 시트를 칠해 **GLB** 로 저장하는 ComfyUI 노드 묶음입니다.
모델링 요령(스킬)은 이 묶음의 `skills/connectbase-3d-prop-modeling/SKILL.md` 에 들어 있습니다. 설치가 필요한 스킬이라 [ConnectBase](https://connectbase.world) 카탈로그가 아니라 여기 둡니다.

```
설명("나무 바 의자, 0.75 m") ─▶ ConnectBase AI (스킬로 kit 코드 작성)
                               └▶ 내 Blender: 메시 + UV 재질 색 지도 + 모서리 안내
                                   └▶ (선택) 색칠: 앱에 등록한 그림 모델 / 내 GPU 모델 ─▶ GLB
```

모든 계산은 내 컴퓨터에서 합니다. ConnectBase 는 AI 호출과 (원하면) 어시스턴트 연결만 합니다.

## 필요한 것

| 항목 | 내용 |
|---|---|
| ComfyUI | 최근 판 (v0.46 에서 시험). `Save3DAdvanced` 노드가 있어야 합니다 |
| Blender | 4.2 이상 (5.0.1 에서 시험). GPU 없어도 됩니다 |
| ConnectBase 앱 | 공개 키(`cb_pk_...`), **AI 키 등록**(설정 > AI) |
| 색칠 (선택) | 앱에 등록한 그림 모델, 또는 내 GPU 의 그림 편집 모델 (아래 "색칠" 참고) |

## 설치

1. **노드 받기** — 둘 중 하나
   - ComfyUI Manager > *Install via Git URL* 에 `https://github.com/connectbase-world/comfyui-connectbase-codemodel` 를 넣습니다.
   - 또는 직접:
     ```bash
     cd ComfyUI/custom_nodes
     git clone https://github.com/connectbase-world/comfyui-connectbase-codemodel
     pip install -r comfyui-connectbase-codemodel/requirements.txt   # ComfyUI 가 쓰는 파이썬으로
     ```
2. **설정** — `connectbase_codemodel.example.json` 을 `connectbase_codemodel.json` 으로 복사하고 채웁니다.
   ```json
   { "url": "https://api.connectbase.world", "public_key": "cb_pk_...", "blender": "" }
   ```
   - `public_key`: ConnectBase 콘솔 > 설정 > API 의 공개 키.
   - `blender`: 비우면 PATH 와 흔한 설치 위치(Windows `C:\Program Files\Blender Foundation\…`, macOS `/Applications/Blender.app`)에서 찾습니다.
     못 찾으면 실행 파일 경로를 적습니다. 환경변수 `CONNECTBASE_AI_URL`, `CONNECTBASE_AI_KEY`, `BLENDER_BIN` 도 됩니다.
3. ComfyUI 를 다시 켭니다. 노드 목록 `3d/modeling` 에 두 노드가 보이면 됩니다.

## 색칠: 어떤 그림 모델이든

모델링 노드는 **UV 재질 색 지도 + 모서리 안내 + 색칠 지시문**만 냅니다. 이걸 받아 같은 크기 시트를 내는 모델이면 무엇이든 칠할 수 있고,
입히기 노드는 어떤 그림이든 받습니다. `workflows/` 에 세 가지를 넣어 두었습니다.

| 파일 | 색칠 | 필요 |
|---|---|---|
| `3d_code_model_flat.json` | 안 칠함, 재질 단색 (수십 초) | Blender 만 |
| `3d_code_model_cloud.json` | **ConnectBase 앱에 등록한 그림 모델** (노드 `CBPaintSheetConnectBase`) | Blender + 앱에 그림 출력 모델 등록. 내 GPU 불필요 |
| `3d_code_model_paint.json` | 내 GPU 의 Qwen-Image 2.1 | Blender + [Comfy-Org/Qwen-Image-2.1](https://huggingface.co/Comfy-Org/Qwen-Image-2.1) 의 `qwen_image_2.1_turbo_int8_convrot`, `qwen3vl_8b_int8_convrot`, `qwen_image_2.1_vae_bf16` |

- **앱 그림 모델(cloud)**: 콘솔 > 설정 > AI 에 그림을 내는 모델을 등록하고, 노드의 `provider`, `model` 에 그 이름을 적습니다
  (예: `gemini` / `gemini-2.5-flash-image`, OpenRouter 를 `openai_compatible` 로 등록했다면 그 이미지 출력 모델).
  등록하지 않은 모델은 쓸 수 없고, 글만 내는 모델이면 "그림을 돌려주지 않았다" 오류가 납니다.
  OpenAI 에 직접 등록한 키는 대화 API 로 그림을 내지 않으니 GPT 이미지 모델은 OpenRouter 로 등록해 쓰세요.
- **다른 로컬 모델**: Flux Kontext, Qwen-Image-Edit 등 그림 편집 모델을 쓰려면 `uv_layout`(과 `edge_guide`), `paint_prompt` 를
  그 모델에 넣고 결과를 `CBCodeModelApply` 의 `painted_sheet` 에 잇습니다. 지시문의 `<image1>`, `<image2>` 는 각각 색 지도, 모서리 안내입니다.

ComfyUI 에서 바로 써 보려면 그래프를 불러와 `description` 을 바꾸고 실행합니다.

## ConnectBase 어시스턴트에서 쓰기

1. ComfyUI 를 생성 서버로 연결합니다: 콘솔 > 설정 > AI > **생성 서버 (ComfyUI)** > *ComfyUI 연결*.
   밖에서 접속할 수 없는 PC 면 `npx connectbase-client tunnel 8188 --token 16자이상고정값` 으로 나온 주소를 넣습니다.
2. 같은 화면에서 워크플로를 추가합니다: `workflows/3d_code_model_flat.json`(또는 `_cloud`, `_paint`) 내용을 붙여 넣고,
   빈칸은 `.spec.json` 과 같게 둡니다 (최소 `description` = 노드 `CM` 의 `description`, `code` = 노드 `CM` 의 `code`, 비워도 됨).
   이름과 설명도 `.spec.json` 의 `name`, `description` 을 쓰면 어시스턴트가 언제 쓸지 압니다.
3. 어시스턴트에게 "나무 책장 3D 소품 만들어줘" 라고 하면 이 워크플로를 실행합니다. `code` 를 비우면 노드가 이 묶음의
   스킬로 앱 AI 에게 코드를 받습니다. 결과 GLB 는 앱의 파일 스토리지에 들어갑니다.
4. (선택) 어시스턴트가 스킬을 직접 읽고 코드를 쓰게 하려면 같은 PC 에서 로컬 실행기로 이 묶음의 스킬을 설치합니다:
   `npx connectbase-client local --add connectbase-world/comfyui-connectbase-codemodel`

## 노드

- **코드로 3D 모델링 (ConnectBase AI → Blender)** `CBCodeModelBuild`
  `code` 칸이 비면 앱 AI 가 이 묶음의 스킬(또는 `skill` 칸에 적은 앱 스킬)을 받아 코드를 씁니다. Blender 오류가 나면
  오류(코드 기준 줄 번호)를 AI 에게 돌려줘 `max_tries` 번까지 다시 쓰게 합니다. 출력: UV 재질 색 지도, 모서리 안내, 색칠 지시문, 작업 ID, 코드.
- **UV 시트 색칠 (ConnectBase 등록 그림 모델)** `CBPaintSheetConnectBase`
  색 지도, 모서리 안내, (참고 그림), 지시문을 앱에 등록한 그림 모델로 보내 칠한 시트를 받습니다. 크기가 다르게 오면 시트 크기로 맞춥니다.
- **코드 모델에 색칠 입히기 (GLB)** `CBCodeModelApply`
  칠한 시트(또는 색 지도 그대로)를 UV 섬에 맞춰 입히고 이음새를 메우고 노멀 맵을 만들어 GLB 로 냅니다.

## 안전

AI 가 쓴 코드는 Blender 에서 실행되기 전에 검사합니다: `math`, `random` 외 import, 파일, 시스템, `bpy` 직접 접근, `__` 속성을 막습니다.
그래도 내 컴퓨터에서 실행되는 코드이니, 믿는 앱의 공개 키만 넣으세요. 작업 파일은 임시 폴더(`cb_codemodel`)에 두고 하루 뒤 지웁니다.

## 라이선스

MIT. 모델링 스킬의 원칙은 MIT 스킬 reference-modeling(© 2026 Colin Urban), capybala-object-anatomy(© 2026 Capybala),
blender-image-to-3d(© 2026 Majid Manzarpour)에서 옮겼습니다 ([yorusd1/yoruskills](https://github.com/yorusd1/yoruskills)).
색칠에 쓰는 그림 모델은 각 모델의 라이선스와 이용 약관을 따릅니다.
