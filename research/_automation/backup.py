"""Бекап того, що не можна (або довго) відновити: зібрані дані, розмітка, власні навчені моделі.

    python research/_automation/backup.py --dest "G:\\Мій диск\\prizma_backup"            # знімок без фото
    python research/_automation/backup.py --dest "..." --with-photos                       # + фото Telegram (6+ ГБ)
    python research/_automation/backup.py --dest C:\\prizma_backup --all                    # усе: фото, база застосунку, базові моделі
    python research/_automation/backup.py --dest "..." --with-app --all-models                 # + база застосунку й усі версії моделей
    python research/_automation/backup.py --dest "..." --dry-run                           # лише показати, що й скільки
    python research/_automation/backup.py --restore "G:\\...\\prizma_backup\\20261021"     # відновити моделі в fp32

Що потрапляє в знімок <dest>/<YYYYMMDD>/:
  • data/*.sqlite.zip — бази постів, аналізу, статей, спростувань (копія через sqlite backup — коректна навіть під час
    запису збирачами), стиснені zip;
  • data/annotation.zip, data/processed.zip, data/raw.zip — розмітка (Claude, перевірки автора) і проміжні дані;
  • models/… — власні моделі: LoRA-адаптери як є; повні моделі (підсвітка, політичний шар) — у fp16 (удвічі менше;
    відновлення в fp32 — --restore);
  • MANIFEST.json — розміри й SHA-256 кожного файлу; RESTORE.md — як відновити.
Фото (--with-photos) кладуться окремо в <dest>/media/ і докопіюються інкрементально (лише нові файли).
НЕ потрапляють: secrets (сесія Telegram — доступ до акаунта), базові моделі (завантажуються з Hugging Face),
бази застосунку app_vN (збираються скриптами), кеші. Зберігаються два останні знімки.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

HOME = Path(r"C:\prizma")
DBS = ["data/telegram/posts.sqlite", "data/analysis.sqlite", "data/web/articles.sqlite", "data/factcheck/refutations.sqlite"]
DIRS = ["data/annotation", "data/processed", "data/raw", "data/bias_suite"]
REPORTS = Path(__file__).resolve().parents[2] / "reports"              # канонічні метрики й логіти
LORA = ["models/m1_text/gemma2_2b_lora_aug_v1/model_fold0", "models/m1_text/gemma2_2b_lora_art_v1/model_fold0"]
HF_FULL = ["models/m1_spans/spans_xlmr_aug_v1/model_fold0", "models/m11_factcheck/claim_xenc_v1"]  # safetensors → fp16
PT_FULL = ["models/m7_political/targets_xlmr_claude_aug_v2"]          # fold*.pt → fp16
AS_IS = ["models/nllb200_600m_ct2_int8"]                               # уже стиснене (CTranslate2 int8) — як є
# --with-app: остання база застосунку, кеші перекладу й підсвітки, налаштування пульта, профіль користувача
APP_DBS = ["data/app/translations.sqlite", "data/app/localize.sqlite"]
APP_FILES = ["data/app/superadmins.txt", "data/app/live_config.json"]
APP_DIRS = ["data/app/user"]
# --with-base: базові моделі з Hugging Face (інакше ≈ 20 ГБ завантаження; Gemma — лише з HF_TOKEN і згодою з ліцензією)
HF_HUB = HOME / "cache" / "huggingface" / "hub"
BASE = ["models--google--gemma-2-2b", "models--xlm-roberta-large", "models--intfloat--multilingual-e5-base",
        "models--facebook--nllb-200-distilled-600M"]
KEEP = 2


def size(p: Path) -> int:
    return p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def gb(n: int) -> str:
    return f"{n / 2**30:.2f} ГБ"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def backup_db(src: Path, dst_zip: Path, tmp: Path):
    tmp_db = tmp / src.name
    s = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    d = sqlite3.connect(tmp_db)
    s.backup(d)
    d.close(); s.close()
    with zipfile.ZipFile(dst_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(tmp_db, src.name)
    tmp_db.unlink()


def zip_dir(src: Path, dst_zip: Path):
    with zipfile.ZipFile(dst_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in src.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(src.parent))


def half_safetensors(src_dir: Path, dst_dir: Path):
    import torch
    from safetensors.torch import load_file, save_file
    dst_dir.mkdir(parents=True, exist_ok=True)
    for f in src_dir.iterdir():
        if f.suffix == ".safetensors":
            t = load_file(str(f))
            save_file({k: v.half() if v.is_floating_point() else v for k, v in t.items()}, str(dst_dir / f.name),
                      metadata={"prizma_backup": "fp16"})
            del t
        elif f.is_file():
            shutil.copy2(f, dst_dir / f.name)


def half_pt(src_dir: Path, dst_dir: Path):
    import torch
    dst_dir.mkdir(parents=True, exist_ok=True)
    for f in src_dir.iterdir():
        if f.suffix == ".pt":
            st = torch.load(f, map_location="cpu")
            torch.save({k: v.half() if v.is_floating_point() else v for k, v in st.items()}, dst_dir / f.name)
            del st
        elif f.is_file():
            shutil.copy2(f, dst_dir / f.name)


def extra_model_files() -> list[Path]:
    """Файли моделей поза основними списками (попередні версії для порівнянь «до / після», зовнішні моделі)."""
    known = [HOME / r for r in LORA + HF_FULL + PT_FULL + AS_IS]
    return [f for f in (HOME / "models").rglob("*") if f.is_file() and not any(f.is_relative_to(k) for k in known)]


def half_file(src: Path, dst: Path) -> bool:
    """Ваги повної моделі — у fp16 (True); LoRA-адаптери й усе інше — як є (False)."""
    import torch
    from safetensors.torch import load_file, save_file
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix == ".safetensors" and not src.name.startswith("adapter_"):
        t = load_file(str(src))
        if any(v.dtype == torch.float32 for v in t.values()):
            save_file({k: v.half() if v.dtype == torch.float32 else v for k, v in t.items()}, str(dst),
                      metadata={"format": "pt", "prizma_backup": "fp16"})
            return True
    elif src.suffix == ".pt":
        st = torch.load(src, map_location="cpu")
        if isinstance(st, dict) and all(isinstance(v, torch.Tensor) for v in st.values()):
            torch.save({k: v.half() if v.dtype == torch.float32 else v for k, v in st.items()}, dst)
            return True
    shutil.copy2(src, dst)
    return False


def restore_extra(snap: Path):
    """Додаткові моделі (--all-models): fp16 → fp32 за списком у MANIFEST.json, решта — копія."""
    import torch
    from safetensors.torch import load_file, save_file
    man = json.loads((snap / "MANIFEST.json").read_text(encoding="utf-8"))
    for rel, is_half in man["sources"].get("extra_models", {}).items():
        src, dst = snap / rel, HOME / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not is_half:
            shutil.copy2(src, dst)
        elif src.suffix == ".pt":
            st = torch.load(src, map_location="cpu")
            torch.save({k: v.float() if v.dtype == torch.float16 else v for k, v in st.items()}, dst)
        else:
            t = load_file(str(src))
            save_file({k: v.float() if v.dtype == torch.float16 else v for k, v in t.items()}, str(dst), metadata={"format": "pt"})


def restore(snap: Path):
    """Моделі зі знімка → C:\\prizma\\models у fp32 (дані розпаковуються вручну, див. RESTORE.md)."""
    import torch
    from safetensors.torch import load_file, save_file
    for rel in LORA:
        if (snap / rel).exists():
            shutil.copytree(snap / rel, HOME / rel, dirs_exist_ok=True)
    for rel in HF_FULL:
        (HOME / rel).mkdir(parents=True, exist_ok=True)
        for f in (snap / rel).iterdir():
            if f.suffix == ".safetensors":
                t = load_file(str(f)); save_file({k: v.float() if v.is_floating_point() else v for k, v in t.items()}, str(HOME / rel / f.name))
            else:
                shutil.copy2(f, HOME / rel / f.name)
    for rel in PT_FULL:
        (HOME / rel).mkdir(parents=True, exist_ok=True)
        for f in (snap / rel).iterdir():
            if f.suffix == ".pt":
                st = torch.load(f, map_location="cpu"); torch.save({k: v.float() if v.is_floating_point() else v for k, v in st.items()}, HOME / rel / f.name)
            else:
                shutil.copy2(f, HOME / rel / f.name)
    restore_extra(snap)
    print(f"Моделі відновлено в {HOME / 'models'}")


RESTORE_MD = """# Як відновити ПРИЗМУ з цього знімка
1. Дані: розпакувати `data/*.sqlite.zip` у відповідні теки `C:\\prizma\\data\\...` (шляхи — у MANIFEST.json, поле src);
   `data/annotation.zip`, `processed.zip`, `raw.zip`, `bias_suite.zip` — у `C:\\prizma\\data\\`.
2. Моделі (fp16 → fp32): `python research/_automation/backup.py --restore "<шлях до цієї теки>"`.
3. Базові моделі: скопіювати `..\\base_models\\hub\\*` у `C:\\prizma\\cache\\huggingface\\hub\\` (якщо бекап зроблено з
   --with-base); інакше завантажаться з Hugging Face при першому запуску (для Gemma — HF_TOKEN у .env).
4. База застосунку: розпакувати `app/app_vN.sqlite.zip` (і `translations.sqlite.zip`, `localize.sqlite.zip`) у
   `C:\\prizma\\data\\app\\`, `superadmins.txt`, `live_config.json` — туди ж, `user.zip` — у `C:\\prizma\\data\\app\\`;
   без них — зібрати заново: `research/08_app/export_app_db.py`, потім `export_web_factcheck.py`.
5. Сесію Telegram відновити входом `--login-qr` (у бекап вона свідомо не потрапляє).
"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", help="тека бекапу (наприклад, у Google Drive)")
    ap.add_argument("--with-photos", action="store_true")
    ap.add_argument("--with-app", action="store_true", help="остання база застосунку, кеші, налаштування")
    ap.add_argument("--with-base", action="store_true", help="базові моделі з кешу Hugging Face (≈ 20 ГБ, інкрементально)")
    ap.add_argument("--all-models", action="store_true", help="усі версії моделей (fp16), а не лише основні")
    ap.add_argument("--all", action="store_true", help="= --with-photos --with-app --with-base")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--restore", help="знімок для відновлення моделей")
    a = ap.parse_args()
    if a.restore:
        return restore(Path(a.restore))
    if a.all:
        a.with_photos = a.with_app = a.with_base = True
    if not a.dest:
        ap.error("вкажіть --dest")

    plan = [(r, size(HOME / r)) for r in DBS + DIRS + LORA + HF_FULL + PT_FULL if (HOME / r).exists()]
    for r, n in plan:
        k = 0.5 if r in HF_FULL + PT_FULL else 1.0
        print(f"  {r:60s} {gb(n):>10s}" + ("  → fp16 ≈ " + gb(int(n * k)) if k < 1 else ""))
    extra = extra_model_files() if a.all_models else []
    if extra:
        print(f"  {'інші версії моделей (повні → fp16, удвічі менше)':60s} {gb(sum(f.stat().st_size for f in extra)):>10s}")
    media = HOME / "data/telegram/media"
    if a.with_photos:
        print(f"  {'data/telegram/media (інкрементально)':60s} {gb(size(media)):>10s}")
    if a.dry_run:
        return

    dest = Path(a.dest)
    snap = dest / datetime.now().strftime("%Y%m%d")
    tmp = dest / "_tmp"
    for p in (snap / "data", snap / "models", snap / "app", tmp):
        p.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    for r in DBS:
        if (HOME / r).exists():
            print("база", r, flush=True); backup_db(HOME / r, snap / "data" / (Path(r).name + ".zip"), tmp)
    for r in DIRS:
        if (HOME / r).exists():
            print("тека", r, flush=True); zip_dir(HOME / r, snap / "data" / (Path(r).name + ".zip"))
    for r in LORA:
        if (HOME / r).exists():
            print("LoRA", r, flush=True); shutil.copytree(HOME / r, snap / r, dirs_exist_ok=True)
    for r in HF_FULL:
        print("fp16", r, flush=True); half_safetensors(HOME / r, snap / r)
    for r in PT_FULL:
        print("fp16", r, flush=True); half_pt(HOME / r, snap / r)
    for r in AS_IS:
        if (HOME / r).exists():
            print("як є", r, flush=True); shutil.copytree(HOME / r, snap / r, dirs_exist_ok=True)
    extra_done = {}
    for f in extra:
        rel = f.relative_to(HOME)
        print("інша версія", rel, flush=True); extra_done[rel.as_posix()] = half_file(f, snap / rel)
    if REPORTS.exists():
        print("звіти reports", flush=True); zip_dir(REPORTS, snap / "reports.zip")
    if a.with_app:
        apps = sorted(HOME.glob("data/app/app_v*.sqlite"), key=lambda f: int(f.stem[5:]) if f.stem[5:].isdigit() else 0)
        for src in ([apps[-1]] if apps else []) + [HOME / r for r in APP_DBS if (HOME / r).exists()]:
            print("база застосунку", src.name, flush=True); backup_db(src, snap / "app" / (src.name + ".zip"), tmp)
        for r in APP_FILES:
            if (HOME / r).exists():
                (snap / "app").mkdir(parents=True, exist_ok=True); shutil.copy2(HOME / r, snap / "app" / Path(r).name)
        for r in APP_DIRS:
            if (HOME / r).exists():
                zip_dir(HOME / r, snap / "app" / (Path(r).name + ".zip"))
    shutil.rmtree(tmp, ignore_errors=True)
    (snap / "RESTORE.md").write_text(RESTORE_MD, encoding="utf-8")
    shutil.copy2(Path(__file__).with_name("BACKUP_README.md"), dest / "README.md")   # опис усього бекапу — в корінь
    import subprocess  # точні версії пакетів Python — для відновлення середовища на сервері
    (snap / "pip-freeze.txt").write_text(subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True,
                                                          text=True).stdout, encoding="utf-8")
    files = [f for f in snap.rglob("*") if f.is_file() and f.name != "MANIFEST.json"]
    man = {"created": datetime.now().isoformat(timespec="seconds"), "home": str(HOME),
           "sources": {"dbs": DBS, "dirs": DIRS, "lora": LORA, "fp16": HF_FULL + PT_FULL, "as_is": AS_IS, "extra_models": extra_done,
                       "app": a.with_app, "base_models": BASE if a.with_base else [], "photos": a.with_photos},
           "files": {str(f.relative_to(snap)): {"bytes": f.stat().st_size, "sha256": sha256(f)} for f in files}}
    (snap / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.with_photos:
        print("фото (інкрементально)…", flush=True)
        n_new = 0
        for f in media.rglob("*"):
            if f.is_file():
                t = dest / "media" / f.relative_to(media)
                if not t.exists() or t.stat().st_size != f.stat().st_size:
                    t.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, t); n_new += 1
        print(f"  нових фото: {n_new}")
    if a.with_base:
        print("базові моделі (інкрементально)…", flush=True)
        for name in BASE:
            src = HF_HUB / name
            if not src.exists():
                print("  немає в кеші:", name); continue
            n_new = 0
            for f in src.rglob("*"):
                if f.is_file():
                    t = dest / "base_models" / "hub" / name / f.relative_to(src)
                    if not t.exists() or t.stat().st_size != f.stat().st_size:
                        t.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, t); n_new += 1
            print(f"  {name}: нових файлів {n_new}")
    snaps = sorted(p for p in dest.iterdir() if p.is_dir() and p.name.isdigit())
    for old in snaps[:-KEEP]:
        shutil.rmtree(old, ignore_errors=True); print("видалено старий знімок", old.name)
    print(f"Готово: {snap} · {gb(sum(v['bytes'] for v in man['files'].values()))} · {(time.time() - t0) / 60:.1f} хв")


if __name__ == "__main__":
    main()
