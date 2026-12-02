---
name: connectbase-3d-prop-modeling
description: 게임 소품(가구, 가전, 건물, 상자, 무기, 차량, 음식)을 Blender 모델링 도구(kit) 코드로 만든다. 옆모습 실루엣(profile)과 회전체(lathe)로 형태를 먼저 잡고, 실제 치수와 구조대로 부품을 짓고, 재질마다 색이 드러나는 이름을 붙여 UV 색칠로 이어지게 한다. 생성 서버 워크플로 "코드로 3D 소품 만들기" 가 부르는 스킬이다.
---

# 코드로 게임 소품 모델링 (Blender kit)

이 스킬은 생성 서버(ComfyUI)의 "코드로 3D 소품 만들기" 워크플로에서 쓴다. 요청은 만들 물건 설명이고, 답은 **python 코드 블록 하나**다. 사용자 컴퓨터의 Blender 가 그 코드를 돌려 메시를 만들고, 재질 이름별로 UV 색 지도를 만든 뒤 단색으로 입히거나, 사용자가 고른 그림 모델(앱에 등록한 그림 모델 또는 사용자 GPU 의 모델)로 색칠해 입힌다. 그래서 모양과 재질 나누기가 좋아야 결과가 좋다.

## 먼저 확인: 실행할 곳이 있는가

이 코드는 ConnectBase 가 돌리지 않는다. 사용자의 ComfyUI 에 노드 묶음 [comfyui-connectbase-codemodel](https://github.com/connectbase-world/comfyui-connectbase-codemodel) 과 Blender 4.2 이상이 있어야 돈다.

- 생성 서버 워크플로 목록(comfyui_servers)에 "코드로 3D 소품 만들기" 가 있으면: 코드를 써서 그 워크플로의 `code` 칸에 넣어 실행한다. 오류가 오면 고쳐서 다시 실행한다.
- 없으면 코드만 써 주고 끝내지 않는다. 사용자에게 위 저장소 README 의 순서(노드 설치 → connectbase_codemodel.json 에 공개 키 → 설정 > AI > 생성 서버 연결 → workflows/ 의 워크플로 추가)를 안내한다. Blender 없이 바로 3D 가 필요하면 Tripo, Meshy 같은 3D 생성 도구를 권한다.
- 이 스킬은 설치가 필요한 스킬이라 ConnectBase 카탈로그에 없고 이 저장소에 들어 있다. ComfyUI 노드는 이 글을 직접 쓰고, ConnectBase 어시스턴트는 로컬 실행기(`npx connectbase-client local --add connectbase-world/comfyui-connectbase-codemodel`)로 읽는다.

## 쓸 수 있는 것 (kit)

이미 불러와져 있다. 단위는 미터, Z 가 위, 물건의 **앞은 -Y**, 바닥은 Z=0 이다.

- `mat(name, (r,g,b))` → 재질 이름. 눈에 다른 면마다 이름을 붙인다(`drawer_wood`, `brass_handle`, `screen_glass`). rgb 는 UV 지도용 대표색일 뿐이다.
- `box(m, (sx,sy,sz), (x,y,z), bevel=0.004, rot=(rx,ry,rz), seg=2)` — 크기는 전체 길이, 위치는 가운데, 회전은 도.
- `cyl(m, r, h, (x,y,z), verts=16, rot=(..), bevel=0.0, r2=None)` — Z 방향 원기둥. `r2` 를 주면 원뿔대.
- `sphere(m, r, (x,y,z), seg=16, ring=8, scale=(sx,sy,sz))`
- `tube(m, [(x,y,z), ...], r, res=6, sides=10)` — 점을 지나는 매끈한 관 (손잡이, 전선, 난간, 수도꼭지).
- `profile(m, [(u,v), ...], depth, (x,y,z), axis='x', bevel=0.0)` — **옆모습 윤곽선을 그려 두께를 준다.** 차체, 총, 칼, 도끼, 의자 옆판, 지붕 박공, 보트 선체처럼 실루엣이 형태를 정하는 것은 거의 다 이것으로 만든다. `axis='x'` 면 윤곽은 Y-Z 평면(u = 앞(-Y)→뒤, v = 높이)이고 두께는 X(폭) 방향. `axis='y'` 면 X-Z 평면(정면 모양), `axis='z'` 면 X-Y 평면(위에서 본 모양, 두께는 높이). 점은 시계 반대 방향으로 한 바퀴.
- `lathe(m, [(r,h), ...], (x,y,z), verts=24, axis='z')` — **단면을 축으로 돌린다.** 바퀴(타이어, 휠), 병, 컵, 램프, 기둥, 총열, 손잡이 노브, 화분. r=0 이면 끝이 막힌다.
- `from_pydata(m, verts, faces)` — 직접 만든 면 (위 둘로 안 되는 쐐기, 비틀린 판).
- `blob([dict(co=(x,y,z), r=..., size=(sx,sy,sz), rot=(..), m=재질), seg(p1, p2, r, m), ...], faces=3000)` — 타원체와 캡슐을 하나의 매끈한 면으로 합친다 (쿠션, 바위, 음식, 동물 몸통).
- `math`, `random`(시드 고정)만 쓸 수 있다. 다른 import, 파일, `bpy` 는 쓸 수 없다.
- `reset()`, `finalize()` 는 부르지 않는다. 서버가 부른다.

## 순서

0. **실루엣부터.** 그 물건을 옆에서 본 모양(차, 총, 칼, 의자, 배)이나 정면 모양(문, 간판, 장)이 가장 알아보기 쉬운 쪽을 골라 `profile` 로 윤곽선을 그린다. 둥근 것은 `lathe` 로 단면을 돌린다. 상자(`box`)는 정말 상자 모양인 부품(판, 서랍, 받침)에만 쓴다.
1. **치수부터.** 전체 폭, 깊이, 높이를 실제 크기(미터)로 정해 상수로 쓰고, 어디서 온 값인지 짧게 적는다. 모르면 흔한 크기를 쓴다: 문 0.9×2.1, 식탁 높이 0.75, 의자 좌판 높이 0.45, 주방 조리대 높이 0.86~0.9, 냉장고 0.6~0.9 폭에 1.7~1.9 높이, 책장 칸 높이 0.3~0.38, 노트북 0.33×0.23, 집 한 층 2.5~3.
2. **부품 목록.** 코드 전에, 그 물건이 실제로 무엇으로 이루어지고 어떻게 조립되는지 적는다(주석으로). 정면에서 안 보이는 뒤, 아래는 흔한 구조로 짐작하고 `# 짐작` 이라고 적는다.
3. **큰 덩어리 → 중간 부품 → 작은 부품.** 비율이 맞기 전에 작은 장식을 붙이지 않는다. 손잡이, 경첩, 단추, 몰딩, 나사는 마지막이다.
4. **실제 구조대로.**
   - 속이 빈 것은 비게 만든다: 서랍장, 싱크대 수조, 컵, 상자는 벽 판 여러 장으로.
   - 판은 두께가 있다(가구 판 0.018~0.03, 금속판 0.002~0.01).
   - 문과 서랍은 몸통 앞에 살짝 띄우거나(0.002~0.005 틈) 안에 넣고, 손잡이를 단다.
   - 둥근 것은 `cyl`/`sphere`/`tube`, 유기적인 것은 `blob`.
   - **상자만 쌓지 않는다.** 상자를 놓은 자리만 맞고 두께, 단면 변화가 없으면 가짜로 보인다. 단면이 바뀌는 곳(테두리, 홈, 몰딩)은 부품을 나눠 만든다.
5. **닿게.** 부품은 서로 닿거나 살짝 겹친다. 떠 있는 부품이 없게 한다.
6. **재질.** 같은 면은 같은 이름을 다시 쓴다. 3~12개가 적당하다. 색칠은 재질 이름을 보고 하므로 이름이 곧 지시다(`worn_red_paint`, `brushed_steel`).
7. **게임용, 짧게.** 전체 500~6000면. **코드는 120줄 이내**로 쓴다 (길면 답이 중간에 잘린다). 반복 부품(바퀴, 날개, 칸, 계단)은 반복문으로. 베벨을 주면 모서리가 빛을 받아 색칠이 산다.

## 범주별 요령

- **가구:** 다리와 상판, 몸통과 문, 칸막이 판을 따로. 책, 쿠션 같은 내용물은 `random` 으로 크기를 조금씩 다르게.
- **가전:** 몸통 + 앞판(문) + 손잡이 + 조작부(버튼, 화면) + 통풍구(얇은 상자 반복). 앞판은 몸통보다 살짝 크거나 작게 해서 틈이 보이게.
- **건물:** 벽(두께 0.2 안팎), 기둥과 보, 창틀과 유리, 문, 지붕은 `from_pydata` 경사판이나 얇은 상자를 기울여서. 처마는 벽보다 0.2~0.4 나오게.
- **차량:** 바퀴 지름은 차 높이의 약 0.3~0.45, 축거는 길이의 약 0.55~0.6, 바닥은 지면에서 0.1~0.2 띄운다.
- **용기, 그릇:** 바깥 원통 + 안쪽을 비우는 대신 테두리 `cyl` 두 겹, 바닥 판.
- **무기, 도구:** 손잡이(`cyl`/`tube`), 날이나 머리(`from_pydata` 쐐기), 이음쇠.

## 재질 이름 = 색칠 지시

참고 그림이 없으면 색칠은 재질 이름만 보고 한다. 이름에 **색과 재질을 같이** 쓴다: `body_navy_blue_paint`, `white_door_panel_paint`, `dark_tinted_glass`, `black_rubber_tire`, `silver_steel_rim`, `dark_gunmetal_steel`, `tan_polymer_furniture`, `oak_wood_plank`, `rusty_red_metal`. `part1`, `main`, `metal` 처럼 색이 없는 이름은 하얗게 칠해진다.

## 오류가 났을 때

서버가 Blender 오류를 돌려주면 그 줄을 고친 **전체 코드**를 다시 낸다. 자주 나는 것: 정의하지 않은 변수, `rot` 를 라디안으로 씀(도여야 한다), `from_pydata` 면 번호가 꼭짓점 수를 넘음, 쓸 수 없는 import.

## 예: 경찰차 (4.6 × 1.8 × 1.45 m) — 옆모습 profile + 바퀴 lathe

```python
# Police car 4.6 x 1.8 x 1.45 m. Parts: body (side profile), cabin glass, roof, wheels (lathe), bumpers, lights, light bar, mirrors
BODY=mat('body_navy_blue_paint',(30,50,110)); DOOR=mat('white_door_panel_paint',(235,235,235)); GLASS=mat('dark_tinted_glass',(30,40,55))
TIRE=mat('black_rubber_tire',(25,25,25)); RIM=mat('silver_steel_rim',(180,180,185)); CHROME=mat('chrome_bumper',(200,200,205))
HEAD=mat('headlight_glass',(240,240,210)); TAIL=mat('red_taillight',(180,20,20)); BLUE=mat('blue_siren_light',(30,80,230)); RED=mat('red_siren_light',(220,30,30))
W,L,H=1.8,4.6,1.45; R=0.33                                   # wheel radius
# lower body: side silhouette (u = -Y front .. +Y back, v = Z), extruded across the width
low=[(-2.3,0.30),(-2.3,0.62),(-2.15,0.80),(-1.0,0.86),(-0.55,0.88),(1.2,0.88),(2.2,0.84),(2.3,0.70),(2.3,0.30),(1.75,0.30),(1.62,0.55),(1.25,0.62),(0.95,0.55),(0.85,0.30),
     (-0.85,0.30),(-0.95,0.55),(-1.25,0.62),(-1.62,0.55),(-1.75,0.30)]
profile(BODY,low,W*0.98,(0,0,0),axis='x',bevel=0.02)
# white door band on both sides (thin profile slabs on the flanks)
band=[(-0.95,0.42),(-0.95,0.80),(1.0,0.82),(1.0,0.42)]
for sx in (-1,1): profile(DOOR,band,0.02,(sx*W*0.495,0,0),axis='x',bevel=0.004)
# cabin: glass greenhouse + roof, narrower than the body
cab=[(-0.85,0.86),(-0.25,1.30),(0.95,1.32),(1.45,0.88)]
profile(GLASS,cab,W*0.86,(0,0,0),axis='x',bevel=0.015)
profile(BODY,[(-0.22,1.30),(0.92,1.32),(0.92,1.38),(-0.18,1.36)],W*0.80,(0,0,0),axis='x',bevel=0.01)
# light bar on the roof
box(CHROME,(1.1,0.25,0.06),(0,0.35,1.40),bevel=0.01)
box(BLUE,(0.5,0.2,0.09),(-0.28,0.35,1.47),bevel=0.02); box(RED,(0.5,0.2,0.09),(0.28,0.35,1.47),bevel=0.02)
# wheels: tire + rim by lathe around X
tire=[(0.0,-0.11),(0.22,-0.11),(R-0.02,-0.11),(R,-0.08),(R,0.08),(R-0.02,0.11),(0.22,0.11),(0.0,0.11)]
rim=[(0.0,-0.115),(0.21,-0.115),(0.21,-0.09),(0.05,-0.08),(0.0,-0.08)]
for y in (-1.25,1.25):
    for sx in (-1,1):
        x=sx*(W/2-0.12)
        lathe(TIRE,tire,(x,y,R),verts=24,axis='x')
        lathe(RIM,[(r,h*sx) for r,h in rim],(x,y,R),verts=16,axis='x')
# bumpers, lights, mirrors, grille
box(CHROME,(W*0.96,0.12,0.14),(0,-2.33,0.42),bevel=0.03); box(CHROME,(W*0.96,0.12,0.14),(0,2.33,0.42),bevel=0.03)
for sx in (-1,1):
    box(HEAD,(0.30,0.04,0.12),(sx*0.62,-2.31,0.68),bevel=0.01); box(TAIL,(0.30,0.04,0.12),(sx*0.62,2.31,0.70),bevel=0.01)
    box(BODY,(0.12,0.08,0.08),(sx*(W/2+0.04),-0.70,1.02),bevel=0.015)
box(GLASS,(0.8,0.03,0.14),(0,-2.31,0.66),bevel=0.01)
```

## 예: 소총 (0.95 m) — 부품마다 옆모습 profile, 총열 lathe

```python
# Assault rifle 0.95 m long. Parts: receiver (side profile), stock, grip, magazine, handguard, barrel (lathe), sights, trigger guard
STEEL=mat('dark_gunmetal_steel',(55,58,62)); POLY=mat('black_polymer',(28,28,30)); TAN=mat('tan_polymer_furniture',(150,125,85)); BRASS=mat('worn_steel_edges',(120,120,125))
T=0.045                                                    # receiver thickness (X)
# receiver side outline (u = -Y muzzle side .. +Y stock side, v = Z)
profile(STEEL,[(-0.20,0.00),(-0.20,0.07),(-0.15,0.085),(0.20,0.085),(0.24,0.06),(0.24,0.0),(0.10,-0.02),(-0.05,-0.02)],T,(0,0,0),axis='x',bevel=0.004)
# stock (tan) and buttpad
profile(TAN,[(0.24,0.06),(0.24,0.0),(0.50,-0.06),(0.52,-0.06),(0.52,0.08),(0.30,0.075)],T*0.9,(0,0,0),axis='x',bevel=0.006)
box(POLY,(T*0.9,0.02,0.15),(0,0.53,0.01),bevel=0.004)
# pistol grip and trigger guard
profile(TAN,[(0.05,-0.02),(0.12,-0.02),(0.16,-0.14),(0.10,-0.15)],T*0.85,(0,0,0),axis='x',bevel=0.005)
profile(STEEL,[(-0.03,-0.02),(0.05,-0.02),(0.05,-0.055),(-0.03,-0.055),(-0.03,-0.05),(0.04,-0.05),(0.04,-0.025),(-0.03,-0.025)],T*0.4,(0,0,0),axis='x')
# curved magazine
profile(POLY,[(-0.10,-0.02),(-0.04,-0.02),(-0.02,-0.16),(-0.05,-0.22),(-0.11,-0.21),(-0.10,-0.10)],T*0.75,(0,0,0),axis='x',bevel=0.004)
# handguard (tan) with vent slots
profile(TAN,[(-0.48,0.01),(-0.48,0.075),(-0.20,0.08),(-0.20,0.0)],T*1.1,(0,0,0),axis='x',bevel=0.008)
for i in range(5): box(POLY,(T*1.12,0.03,0.012),(0,-0.44+i*0.05,0.045),bevel=0.002)
# barrel and muzzle by lathe along Y
lathe(STEEL,[(0,0),(0.011,0),(0.011,0.22),(0.0,0.22)],(0,-0.70,0.045),verts=12,axis='y')
lathe(STEEL,[(0,0),(0.016,0),(0.016,0.06),(0.012,0.06),(0.012,0.065),(0,0.065)],(0,-0.76,0.045),verts=12,axis='y')
# rail, sights, charging handle
box(STEEL,(0.02,0.40,0.012),(0,-0.05,0.092),bevel=0.002)
for y in (-0.42,0.15): box(STEEL,(0.012,0.02,0.04),(0,y,0.11),bevel=0.002)
box(BRASS,(0.06,0.03,0.015),(0.03,0.05,0.07),bevel=0.002)
```

## 예: 책장 (0.86 × 0.32 × 1.22 m) — 판과 반복 부품은 box

```python
# 부품: 받침, 옆판 2, 위 덮개, 뒤판, 선반 3, 책들
WOOD=mat('shelf_wood',(190,128,62)); BACK=mat('back_panel_wood',(150,96,44)); TRIM=mat('trim_wood',(170,110,50))
BOOKS=[mat('book_red',(178,40,40)),mat('book_green',(46,120,64)),mat('book_blue',(40,80,150)),mat('book_yellow',(214,170,50))]
W,D,H=0.86,0.32,1.22; T=0.045                      # 흔한 3단 책장
box(TRIM,(W+0.06,D+0.04,0.08),(0,0,0.04),bevel=0.008)
box(WOOD,(T,D,H-0.14),(-W/2+T/2,0,0.08+(H-0.14)/2),bevel=0.006); box(WOOD,(T,D,H-0.14),(W/2-T/2,0,0.08+(H-0.14)/2),bevel=0.006)
box(TRIM,(W+0.08,D+0.05,0.06),(0,-0.005,H-0.03),bevel=0.01)
box(BACK,(W-2*T,0.015,H-0.14),(0,D/2-0.0075,0.08+(H-0.14)/2),bevel=0.002)   # 앞은 열려 있다
iw=W-2*T; levels=[0.08,0.435,0.79]
for z in levels: box(WOOD,(iw,D-0.02,0.03),(0,-0.005,z+0.015),bevel=0.004)
for i,z in enumerate(levels):
    x=-iw/2+0.03; ch=(levels[i+1] if i+1<len(levels) else H-0.06)-z-0.03
    while x < iw/2-0.08:
        w=random.uniform(0.022,0.045); h=random.uniform(0.62,0.88)*ch; d=random.uniform(0.19,0.23)
        box(random.choice(BOOKS),(w,d,h),(x+w/2,-D/2+0.02+d/2,z+0.03+h/2),bevel=0.003); x+=w
```

## 출처

모델링 순서와 원칙(치수와 비율 먼저, 상자 쌓기와 평평한 돌출 피하기, 실제 구조, 짐작한 부분 표시)은 MIT 라이선스 스킬 reference-modeling(© 2026 Colin Urban), capybala-object-anatomy(© 2026 Capybala), blender-image-to-3d(© 2026 Majid Manzarpour)에서 옮겨 이 kit 에 맞게 다시 썼다 (yorusd1/yoruskills 묶음 cb7bc26). 실행 노드는 MIT 로 공개했다 (connectbase-world/comfyui-connectbase-codemodel).
