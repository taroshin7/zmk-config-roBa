# カーソルの「止まり」を数える物差し（トラックボールのカクつきの確かめ）
# 使い方: python -X utf8 -I cursor_stall_probe.py [秒=15] [穴のしきい ms=100]
#   流したら、トラックボールを「ゆっくり・途切れず」転がし続ける。
# 見る物: カーソルが動いている区間（最初の動きから最後の動きまで）の中で、
#   位置が変わらない時間が しきい ms を超えた「穴」の数と長さ。
# 合格の条件（先に決める）: 転がし続けている間の穴（> 100ms）が 0。
#   ソフト 125Hz の旧ファームは、ゆっくり転がすと 128ms 超の穴が出る作りだった。
# 限界: 画面のカーソル位置を 1ms ごとに読むだけなので、OS の描画の都合で 20ms 程度のぶれはある。
#   人の手が実際に止まった時も穴になるので、「転がし続けたのに穴が出た」を見る。
import ctypes, sys, time
from ctypes import wintypes

class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

user32 = ctypes.windll.user32
def pos():
    p = POINT(); user32.GetCursorPos(ctypes.byref(p)); return (p.x, p.y)

secs = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0
th_ms = float(sys.argv[2]) if len(sys.argv) > 2 else 100.0

print(f"{secs:.0f} 秒間、トラックボールをゆっくり途切れず転がしてください（穴のしきい {th_ms:.0f}ms）")
t_end = time.perf_counter() + secs
last = pos(); t_last_move = None; t_first_move = None
gaps = []          # (穴の長さ ms, 起きた時刻 s)
moves = 0
while time.perf_counter() < t_end:
    now = time.perf_counter()
    p = pos()
    if p != last:
        if t_first_move is None:
            t_first_move = now
        elif (now - t_last_move) * 1000 > th_ms:
            gaps.append(((now - t_last_move) * 1000, now - t_first_move))
        t_last_move = now; last = p; moves += 1
    time.sleep(0.001)

if t_first_move is None:
    print("VERDICT: 未確認（カーソルが一度も動かなかった）"); sys.exit(2)
span = t_last_move - t_first_move
print(f"動いた区間 {span:.1f} 秒・位置の変化 {moves} 回（約 {moves/span if span else 0:.0f} 回/秒）")
print(f"穴（> {th_ms:.0f}ms）: {len(gaps)} 個")
for g, at in gaps[:20]:
    print(f"  {g:6.0f}ms  （動き始めから {at:5.1f} 秒）")
if len(gaps) > 20: print(f"  …ほか {len(gaps)-20} 個")
ok = len(gaps) == 0 and span >= secs * 0.5
print("VERDICT:", "PASS（穴 0）" if ok else ("FAIL" if gaps else "未確認（転がした時間が短い）"))
sys.exit(0 if ok else 1)
