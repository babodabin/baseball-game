# 뉴스 사진 묶음 만들기(형 2026-12-25) — 사진/ 폴더(공개 저장소에 안 올라감)에서 읽어 사진/뉴스사진묶음.json 으로.
# 휴대폰에서: 설정 → 📷 뉴스 사진 넣기 → 📦 사진 묶음 → 이 파일 고르기. 사진은 그 휴대폰(브라우저)에만 저장됨.
# 일반 뉴스(경기 · 시즌) = 여자그룹 · 여자그룹2 + 뉴스앵커 + 스포츠앵커 섞어서 무작위 · 부상 속보 = 뉴스앵커 · 첫 화면 야구장 = 세로야구장
import base64, io, json, os, sys, datetime
from PIL import Image
ROOT = os.path.join(os.path.dirname(__file__), '..', '사진')
QUAL = 72
EXT = ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp', '.avif')
def enc(path, mx):
    im = Image.open(path)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA'); bg = Image.new('RGB', im.size, (16, 30, 48)); bg.paste(im, mask=im.split()[-1]); im = bg
    else: im = im.convert('RGB')
    k = min(1, mx / max(im.size)); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS) if k < 1 else im
    b = io.BytesIO(); im.save(b, 'JPEG', quality=QUAL, optimize=True)
    return 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()
def folder(name, mx):
    d = os.path.join(ROOT, name); out = []
    for f in sorted(os.listdir(d)):
        if f.lower().endswith(EXT):
            try: out.append(enc(os.path.join(d, f), mx))
            except Exception as e: print('건너뜀', name, f, e)
    print(name, len(out)); return out
# 형(2026-12-25 "파일이 커서 안 나와"): 작게 줄이고 두 파일로 — ① 앵커(뉴스 · 스포츠 · 여자그룹) ② 첫 화면 야구장. 게임은 파일에 든 칸만 바꿈
news, sports, girls = folder('뉴스앵커', 560), folder('스포츠앵커', 560), folder('여자그룹', 560) + (folder('여자그룹2', 560) if os.path.isdir(os.path.join(ROOT, '여자그룹2')) else [])
stadium = folder('세로야구장', 900)
day = datetime.date.today().isoformat()
def write(name, o):
    p = os.path.join(ROOT, name); open(p, 'w', encoding='utf-8').write(json.dumps(o)); print('→', name, round(os.path.getsize(p) / 1e6, 1), 'MB')
write('뉴스사진묶음_앵커.json', {'kind': 'wts-news-photos', 'v': 4, 'made': day, 'anchorUrgent': news, 'anchorSports': girls + news + sports})
write('뉴스사진묶음_야구장.json', {'kind': 'wts-news-photos', 'v': 4, 'made': day, 'stadium': stadium})
# 폴더 하나만 '더하기 묶음'으로(형 2026-12-25 — 여자그룹2) — 넣으면 원래 앵커 사진에 더해짐(v1.7.48 고침부터)
#   python tools/make_photo_bundle.py 여자그룹2
if len(sys.argv) > 1:
    for name in sys.argv[1:]:
        write('뉴스사진묶음_' + name + '.json', {'kind': 'wts-news-photos', 'v': 4, 'add': True, 'made': day, 'anchorSports': folder(name, 560)})
