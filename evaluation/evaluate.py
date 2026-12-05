"""Evaluasi deteksi sisi dan pengenalan warna dari cube_solver_final.py.

Fungsi detect_face() asli dijalankan apa adanya; hanya kamera, jendela, dan
keyboard yang diganti tiruan. Dataset sintetis dibuat dari seed tetap sehingga
hasilnya bisa diulang.

    python evaluation/evaluate.py                    # data sintetis
    python evaluation/evaluate.py --real data/real   # foto kubus asli

Foto asli: nama file = 9 huruf warna (W Y B R G O) urut baris demi baris seperti
terlihat di foto mentah (tidak dicerminkan), contoh WRGBWOYYR_01.jpg.
Huruf ke-5 adalah warna pusat.
"""
import argparse
import csv
import importlib.util
import json
import os

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOLVER = os.path.join(ROOT, "cube_solver_final.py")
OUT = os.path.join(ROOT, "evaluation", "results")
COLORS = ["white", "yellow", "blue", "red", "green", "orange"]
LETTER = dict(zip("WYBRGO", COLORS))
# warna stiker dasar (BGR)
BGR = {"white": (235, 235, 235), "yellow": (0, 220, 240), "blue": (180, 80, 10),
       "red": (30, 20, 200), "green": (60, 170, 20), "orange": (0, 110, 250)}
CONDITIONS = ["normal", "redup", "terang", "cahaya_hangat", "cahaya_dingin",
              "noise", "blur", "rotasi", "perspektif", "latar_ramai", "pantulan"]


# ---------------------------------------------------------------- dataset
def clean_face(rng, colors):
    """Gambar satu sisi 3x3 di tengah frame 640x360."""
    img = np.full((360, 640, 3), int(rng.integers(25, 70)), np.uint8)
    cell = int(rng.integers(55, 80))
    gap = max(5, cell // 9)
    size = 3 * cell + 4 * gap
    x0 = 320 - size // 2 + int(rng.integers(-35, 36))
    y0 = 180 - size // 2 + int(rng.integers(-20, 21))
    cv2.rectangle(img, (x0, y0), (x0 + size, y0 + size), (12, 12, 12), -1)
    for k, color in enumerate(colors):
        r, c = divmod(k, 3)
        x = x0 + gap + c * (cell + gap)
        y = y0 + gap + r * (cell + gap)
        shade = np.clip(np.array(BGR[color]) + rng.integers(-12, 13, 3), 0, 255)
        cv2.rectangle(img, (x, y), (x + cell, y + cell), shade.tolist(), -1)
    return img, (x0 + size / 2, y0 + size / 2)


def augment(rng, img, center, cond):
    if cond == "redup":
        img = cv2.convertScaleAbs(img, alpha=float(rng.uniform(0.35, 0.65)))
    elif cond == "terang":
        img = cv2.convertScaleAbs(img, alpha=float(rng.uniform(1.15, 1.4)),
                                  beta=float(rng.uniform(15, 45)))
    elif cond in ("cahaya_hangat", "cahaya_dingin"):
        k = float(rng.uniform(0.12, 0.3))
        gain = [1 - k, 1, 1 + k] if cond == "cahaya_hangat" else [1 + k, 1, 1 - k]
        img = np.clip(img * np.array(gain), 0, 255).astype(np.uint8)
    elif cond == "noise":
        img = np.clip(img + rng.normal(0, rng.uniform(8, 20), img.shape), 0, 255).astype(np.uint8)
    elif cond == "blur":
        k = int(rng.choice([5, 7, 9]))
        img = cv2.GaussianBlur(img, (k, k), 0)
    elif cond == "rotasi":
        angle = float(rng.uniform(8, 28) * rng.choice([-1, 1]))
        m = cv2.getRotationMatrix2D(center, angle, 1.0)
        img = cv2.warpAffine(img, m, (640, 360), borderMode=cv2.BORDER_REPLICATE)
    elif cond == "perspektif":
        src = np.float32([[0, 0], [640, 0], [640, 360], [0, 360]])
        dst = src + np.float32(rng.uniform(-35, 35, (4, 2)))
        img = cv2.warpPerspective(img, cv2.getPerspectiveTransform(src, dst), (640, 360),
                                  borderMode=cv2.BORDER_REPLICATE)
    elif cond == "latar_ramai":
        bg = np.full_like(img, 45)
        for _ in range(35):
            p = (int(rng.integers(0, 640)), int(rng.integers(0, 360)))
            q = (p[0] + int(rng.integers(15, 80)), p[1] + int(rng.integers(15, 80)))
            cv2.rectangle(bg, p, q, rng.integers(0, 256, 3).tolist(), -1)
        # tempel kubus (area sekitar pusat) di atas latar
        cx, cy = int(center[0]), int(center[1])
        h = 135
        y1, y2, x1, x2 = max(cy - h, 0), min(cy + h, 360), max(cx - h, 0), min(cx + h, 640)
        bg[y1:y2, x1:x2] = img[y1:y2, x1:x2]
        img = bg
    elif cond == "pantulan":
        mask = np.zeros(img.shape[:2], np.float32)
        p = (int(center[0] + rng.integers(-80, 81)), int(center[1] + rng.integers(-80, 81)))
        cv2.circle(mask, p, int(rng.integers(25, 55)), 1.0, -1)
        mask = cv2.GaussianBlur(mask, (0, 0), 14)[..., None]
        img = (img * (1 - mask) + 255 * mask).astype(np.uint8)
    return img


def synthetic_set(seed, per_condition):
    """Tiap sampel: (kondisi, gambar, 9 warna). Warna pusat dibagi rata."""
    rng = np.random.default_rng(seed)
    for cond in CONDITIONS:
        for n in range(per_condition):
            colors = [str(c) for c in rng.choice(COLORS, 9)]
            colors[4] = COLORS[n % 6]
            img, center = clean_face(rng, colors)
            yield cond, augment(rng, img, center, cond), colors


def real_set(folder):
    for name in sorted(os.listdir(folder)):
        code = name[:9].upper()
        img = cv2.imread(os.path.join(folder, name))
        if img is not None and len(code) == 9 and all(ch in LETTER for ch in code):
            yield "foto_asli", img, [LETTER[ch] for ch in code]


# ---------------------------------------------------------------- solver asli
class FakeCV2:
    """Kamera mengulang satu gambar; setelah beberapa frame tekan 'q'."""

    def __init__(self, img, frames=2):
        self.img, self.left = img, frames

    def __getattr__(self, name):
        return getattr(cv2, name)

    def read(self):
        return True, self.img.copy()

    def imshow(self, *args):
        pass

    def waitKey(self, delay=0):
        self.left -= 1
        return ord("q") if self.left <= 0 else -1


def load_solver(red_high=184, min_cells=6, min_piece=0.08, sat_scale=1.0):
    with open(SOLVER, encoding="utf-8") as f:
        source = f.read()
    source = source.replace("0.08*area_face", f"{min_piece}*area_face")
    spec = importlib.util.spec_from_loader("solver_eval", loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(source, SOLVER, "exec"), mod.__dict__)
    mod.high_r = np.array([red_high, 255, 255])
    mod._DET_MIN_CELLS = min_cells
    for name in ("low_b", "low_r", "low_g", "low_o", "low_y"):
        value = getattr(mod, name).copy()
        value[1] = int(value[1] * sat_scale)
        setattr(mod, name, value)
    return mod


def predict(mod, img, center_color):
    """Kembalikan (grid_ditemukan, 9 warna) memakai detect_face() asli."""
    found = mod.find_face_and_get_centers(cv2.flip(cv2.resize(img, (640, 360)), 1))[0]
    seen = {}
    mod.cv2 = FakeCV2(img)
    mod.draw_face = lambda _img, face: seen.__setitem__("face", face.copy())
    mod.print_mirrored_face = lambda face: None
    mod.detect_face(mod.cv2, center_color)
    return found, [str(c) for c in seen["face"].flatten()]


# ---------------------------------------------------------------- metrik
def evaluate(mod, samples):
    labels = COLORS + ["tidak_terbaca"]
    cm = np.zeros((6, 7), int)
    per_cond, failures = {}, []
    for cond, img, truth in samples:
        found, pred = predict(mod, img, truth[4])
        pred = [p if p in COLORS else "tidak_terbaca" for p in pred]
        s = per_cond.setdefault(cond, {"n": 0, "grid": 0, "benar": 0, "sisi": 0})
        s["n"] += 1
        s["grid"] += found
        s["benar"] += sum(t == p for t, p in zip(truth, pred))
        s["sisi"] += truth == pred
        for t, p in zip(truth, pred):
            cm[COLORS.index(t), labels.index(p)] += 1
        if truth != pred:
            failures.append((cond, img, truth, pred, found))
    classes = {}
    for i, color in enumerate(COLORS):
        tp = cm[i, i]
        precision = tp / max(cm[:, i].sum(), 1)
        recall = tp / max(cm[i].sum(), 1)
        classes[color] = {"precision": precision, "recall": recall,
                          "f1": 2 * precision * recall / max(precision + recall, 1e-9),
                          "support": int(cm[i].sum())}
    n = sum(s["n"] for s in per_cond.values())
    summary = {
        "jumlah_gambar": n,
        "grid_ditemukan": sum(s["grid"] for s in per_cond.values()) / n,
        "akurasi_stiker": float(np.trace(cm[:, :6]) / cm.sum()),
        "akurasi_sisi": sum(s["sisi"] for s in per_cond.values()) / n,
        "macro_precision": float(np.mean([c["precision"] for c in classes.values()])),
        "macro_recall": float(np.mean([c["recall"] for c in classes.values()])),
        "macro_f1": float(np.mean([c["f1"] for c in classes.values()])),
    }
    conditions = {k: {"n": v["n"], "grid": v["grid"] / v["n"],
                      "stiker": v["benar"] / (9 * v["n"]), "sisi": v["sisi"] / v["n"]}
                  for k, v in per_cond.items()}
    return {"ringkasan": summary, "per_warna": classes, "per_kondisi": conditions,
            "confusion_matrix": cm.tolist()}, failures


def write_confusion(cm):
    with open(os.path.join(OUT, "confusion_matrix.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["asli/prediksi"] + COLORS + ["tidak_terbaca"])
        for color, row in zip(COLORS, cm):
            w.writerow([color] + row)


def failure_sheet(failures):
    """Satu contoh gagal per kondisi, untuk analisis di laporan."""
    picked = {}
    for item in failures:
        picked.setdefault(item[0], item)
    tiles = []
    for cond, img, truth, pred, _ in picked.values():
        tile = cv2.resize(img, (320, 180))
        wrong = sum(t != p for t, p in zip(truth, pred))
        cv2.rectangle(tile, (0, 0), (320, 22), (0, 0, 0), -1)
        cv2.putText(tile, f"{cond}: {wrong}/9 salah", (6, 16),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        tiles.append(tile)
    if not tiles:
        return
    while len(tiles) % 3:
        tiles.append(np.full((180, 320, 3), 255, np.uint8))
    rows = [np.hstack(tiles[i:i + 3]) for i in range(0, len(tiles), 3)]
    cv2.imwrite(os.path.join(OUT, "contoh_gagal.png"), np.vstack(rows))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", help="folder foto kubus asli berlabel")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)

    if args.real:
        result, _ = evaluate(load_solver(), real_set(args.real))
        path = os.path.join(OUT, "hasil_foto_asli.json")
        with open(path, "w") as f:
            json.dump(result, f, indent=2)
        print(json.dumps(result["ringkasan"], indent=2))
        return

    # eksperimen parameter pada data validasi (seed 1), satu parameter tiap kali
    val = list(synthetic_set(seed=1, per_condition=12))
    experiments = []
    for name, values in [("red_high", [180, 182, 184, 188]),
                         ("min_cells", [5, 6, 7, 9]),
                         ("min_piece", [0.02, 0.05, 0.08, 0.10]),
                         ("sat_scale", [0.7, 1.0, 1.3])]:
        for value in values:
            r = evaluate(load_solver(**{name: value}), val)[0]["ringkasan"]
            experiments.append({"parameter": name, "nilai": value, **r})
            print(name, value, round(r["grid_ditemukan"], 3), round(r["akurasi_stiker"], 3),
                  round(r["macro_f1"], 3), flush=True)

    # hasil akhir pada data uji terpisah (seed 2), sebelum dan sesudah perbaikan merah
    test = list(synthetic_set(seed=2, per_condition=30))
    before, _ = evaluate(load_solver(red_high=180), test)
    after, failures = evaluate(load_solver(), test)
    with open(os.path.join(OUT, "hasil.json"), "w") as f:
        json.dump({"eksperimen_validasi": experiments, "uji_sebelum": before,
                   "uji_sesudah": after}, f, indent=2)
    write_confusion(after["confusion_matrix"])
    failure_sheet(failures)
    os.makedirs(os.path.join(ROOT, "evaluation", "samples"), exist_ok=True)
    for cond, img, colors in synthetic_set(seed=2, per_condition=1):
        cv2.imwrite(os.path.join(ROOT, "evaluation", "samples", f"{cond}.png"), img)
    print(json.dumps({"sebelum": before["ringkasan"], "sesudah": after}, indent=1))


if __name__ == "__main__":
    main()
