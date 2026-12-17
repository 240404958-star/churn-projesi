"""Ilk acilista veritabanini hazirlar: veri yoksa yukler, model yoksa egitir."""
import subprocess
import sys
import time

from sqlalchemy import text

from db import get_engine


def sayi(engine, tablo):
    with engine.connect() as baglanti:
        return baglanti.execute(text(f"SELECT COUNT(*) FROM {tablo}")).scalar()


engine = get_engine()

# Veritabani hazir olana kadar en fazla 30 saniye bekle.
for deneme in range(10):
    try:
        musteri = sayi(engine, "customers")
        break
    except Exception:
        print(f"Veritabani bekleniyor... ({deneme + 1}/10)")
        time.sleep(3)
else:
    sys.exit("Veritabanina baglanilamadi.")

if musteri == 0:
    print("Tablolar bos: CSV yukleniyor...")
    subprocess.run([sys.executable, "load_data.py"], check=True)
else:
    print(f"Veri zaten var ({musteri} musteri), yukleme atlandi.")

if sayi(engine, "model_runs") == 0:
    print("Egitilmis model yok: modeller egitiliyor...")
    subprocess.run([sys.executable, "model_egit.py"], check=True)
else:
    print("Model zaten egitilmis, egitim atlandi.")

print("Baslangic tamam.")