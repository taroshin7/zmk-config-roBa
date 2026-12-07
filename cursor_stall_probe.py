# カーソルの「止まり」を数える物差し（トラックボールのカクつきの確かめ）
# 使い方: python -X utf8 -I cursor_stall_probe.py [秒=15] [穴のしきい ms=100]
#         python -X utf8 -I cursor_stall_probe.py selftest   （検算だけ）
#   流したら、トラックボールを「ゆっくり・途切れず」転がし続ける。
# 見る物: カーソルが動いている区間（最初の動きから最後の動きまで）の中で、
#   位置が変わらない時間が しきい ms を超えた「穴」の数と長さ。
# 合格の条件（先に決める）: 転がし続けている間の穴（> 100ms）が 0。
# 合否の数: 穴の個数（0 で合）と、いちばん長い穴の ms（最大。中央値は使わない）。動いた区間が測った秒の半分未満なら未確認。
#   ソフト 125Hz の旧ファームは、ゆっくり転がすと 128ms 超の穴が出る作りだった。
# 検算: selftest で合成の時刻列に当てる。(1) 20ms 刻みで 3 秒動く列 → 穴 0 = PASS
#   (2) 同じ列の 1.0 秒の所に 300ms の穴を 1 つ入れた列 → 穴 1 個・長さ 300ms = FAIL
#   (3) 同じ列を 2 回当てて差 0。selftest が全部通らない限り本番の数を使わない（2026-12-07 に流して 3 つとも通った）。
# 限界: 画面のカーソル位置を 1ms ごとに読むだけなので、OS の描画の都合で 20ms 程度のぶれはある。
#   人の手が実際に止まった時も穴になるので、「転がし続けたのに穴が出た」を見る。
import ctypes, sys, time

def count_gaps(samples, th_ms, pre_ms=300.0):
    """samples = [(時刻 s, (x, y)), ...] を順に見て、位置が変わった時刻の列から穴を数える。
    返り = (動いた区間の秒, 位置の変化の回数, [(穴 ms, 動き始めからの秒, 直前 pre_ms の変化回数), ...])。動きが無ければ None。
    直前の変化回数 = 穴の前 pre_ms の間に位置が変わった回数。多い（速く動いていた）のに止まった穴は報告の穴の疑い、
    少ない（既に遅くなっていた）穴は手の減速の疑い。"""
    last = None; t_first = None; t_last = None; moves = 0; gaps = []; move_times = []
    for t, p in samples:
        if last is None:
            last = p; continue
        if p != last:
            if t_first is None:
                t_first = t
            elif (t - t_last) * 1000 > th_ms:
                pre = sum(1 for mt in move_times if t_last - pre_ms / 1000 <= mt < t_last)
                gaps.append(((t - t_last) * 1000, t - t_first, pre))
            t_last = t; last = p; moves += 1; move_times.append(t)
    if t_first is None:
        return None
    return (t_last - t_first, moves, gaps)

def interval_stats(samples):
    """位置が変わった時刻どうしの間隔（ms）の分布と、1 秒の窓での最大の変化回数を出す。
    間隔の最頻値 ≒ BLE の接続間隔（7.5 / 15ms）。1 秒の最大 ≒ 届けられる上限（報告の作る数がこれを超えると溜まって滑る）。"""
    last = None; times = []
    for t, p in samples:
        if last is not None and p != last:
            times.append(t)
        last = p
    if len(times) < 2:
        return None
    iv = [(b - a) * 1000 for a, b in zip(times, times[1:])]
    bins = {}
    for v in iv:
        k = int(round(v)); bins[k] = bins.get(k, 0) + 1
    top = sorted(bins.items(), key=lambda kv: -kv[1])[:5]
    peak = 0; j = 0
    for i in range(len(times)):
        while times[i] - times[j] > 1.0: j += 1
        peak = max(peak, i - j + 1)
    return (top, peak, len(iv))

def selftest():
    # (1) 20ms 刻みで 3 秒、x が 1 ずつ動く列
    good = [(0.0, (0, 0))] + [(0.02 * i, (i, 0)) for i in range(1, 151)]
    r1 = count_gaps(good, 100)
    # (2) 1.0 秒の所から 300ms 位置が変わらない列
    bad = []
    for t, p in good:
        if t <= 1.0: bad.append((t, p))
        elif t <= 1.3: bad.append((t, (50, 0)))        # 1.0 秒の位置 (50,0) のまま止まる
        else: bad.append((t, p))
    r2 = count_gaps(bad, 100)
    r3 = count_gaps(good, 100)
    ok1 = r1 is not None and len(r1[2]) == 0
    ok2 = r2 is not None and len(r2[2]) == 1 and abs(r2[2][0][0] - 300) < 25 and r2[2][0][2] == 15  # 直前 300ms に 20ms 刻みで 15 回
    ok3 = r1 == r3
    st = interval_stats(good)   # 20ms 刻みなので最頻 20ms・1 秒の最大 50 回（または 51）
    ok4 = st is not None and st[0][0][0] == 20 and 50 <= st[1] <= 51
    print(f"検算 (4) 間隔の分布: 最頻 {st[0][0][0] if st else '-'}ms・1 秒の最大 {st[1] if st else '-'} 回 → {'PASS' if ok4 else 'FAIL'}")
    ok1 = ok1 and ok4
    print(f"検算 (1) 良い列: 穴 {len(r1[2]) if r1 else '-'} → {'PASS' if ok1 else 'FAIL'}")
    print(f"検算 (2) 300ms の穴 1 つ: 穴 {len(r2[2]) if r2 else '-'}（{r2[2][0][0]:.0f}ms）→ {'PASS' if ok2 else 'FAIL'}" if r2 and r2[2] else f"検算 (2) 穴を拾えなかった → FAIL")
    print(f"検算 (3) 同じ列を 2 回: {'差 0 → PASS' if ok3 else 'FAIL'}")
    print("SELFTEST:", "PASS" if (ok1 and ok2 and ok3) else "FAIL")
    return ok1 and ok2 and ok3

if len(sys.argv) > 1 and sys.argv[1] == "selftest":
    sys.exit(0 if selftest() else 1)

class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
user32 = ctypes.windll.user32
def pos():
    p = POINT(); user32.GetCursorPos(ctypes.byref(p)); return (p.x, p.y)

secs = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0
th_ms = float(sys.argv[2]) if len(sys.argv) > 2 else 100.0
if not selftest():
    print("VERDICT: 未確認（検算が通らないので本番を流さない）"); sys.exit(2)

print(f"{secs:.0f} 秒間、トラックボールをゆっくり途切れず転がしてください（穴のしきい {th_ms:.0f}ms）")
samples = []
t_end = time.perf_counter() + secs
while time.perf_counter() < t_end:
    samples.append((time.perf_counter(), pos()))
    time.sleep(0.001)

# 時刻列を残す（後で別のしきいや別の読み方で見直せるように）
import os
os.makedirs("out", exist_ok=True)
csv_path = os.path.join("out", f"stall_samples_{time.strftime('%Y%m%d_%H%M%S')}.csv")
with open(csv_path, "w", encoding="utf-8") as f:
    f.write("t_s,x,y\n")
    for t, (x, y) in samples:
        f.write(f"{t - samples[0][0]:.4f},{x},{y}\n")
print(f"時刻列: {csv_path}")

r = count_gaps(samples, th_ms)
if r is None:
    print("VERDICT: 未確認（カーソルが一度も動かなかった）"); sys.exit(2)
span, moves, gaps = r
print(f"読んだ回数 {len(samples)}・動いた区間 {span:.1f} 秒・位置の変化 {moves} 回（約 {moves/span if span else 0:.0f} 回/秒）")
st = interval_stats(samples)
if st:
    print("更新の間隔の最頻（ms: 回数）: " + "・".join(f"{k}ms: {n}" for k, n in st[0]) + f"   1 秒の最大の更新 {st[1]} 回（これが届けられる上限の目安）")
print(f"穴（> {th_ms:.0f}ms）: {len(gaps)} 個   （直前 300ms の変化回数: 平均の速さなら約 {moves/span*0.3 if span else 0:.0f} 回。それより多ければ速く動いていて止まった = 報告の穴の疑い）")
for g, at, pre in gaps[:20]:
    print(f"  {g:6.0f}ms  （動き始めから {at:5.1f} 秒・直前 300ms の変化 {pre:3d} 回）")
if len(gaps) > 20: print(f"  …ほか {len(gaps)-20} 個")
ok = len(gaps) == 0 and span >= secs * 0.5
print("VERDICT:", "PASS（穴 0）" if ok else ("FAIL" if gaps else "未確認（転がした時間が短い）"))
sys.exit(0 if ok else 1)
