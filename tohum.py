# Tek seferlik: fon önbelleği boşsa, önceki başarılı yayının paketinden doldurur.
import json, subprocess
from pathlib import Path
hedef = Path("onbellek/fonlar.json")
if not hedef.exists():
    subprocess.run("gh run download 53233717815 -n github-pages -D eski && tar -xf eski/artifact.tar -C eski", shell=True, check=True)
    satir = next(x for x in Path("eski/index.html").read_text(encoding="utf-8").splitlines() if x.startswith("const V="))
    fonlar = json.loads(satir[len("const V="):].rstrip(";"))["fonlar"]
    for f in fonlar:
        f.update(json.loads(Path(f"eski/d/{f.pop('d')}.json").read_text(encoding="utf-8")))
    hedef.parent.mkdir(exist_ok=True)
    hedef.write_text(json.dumps(fonlar, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("Önbellek dolduruldu:", len(fonlar), "fon")
