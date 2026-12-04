# SintezLab — maxfiylikni saqlovchi sintetik ma'lumotlar

Jadval yuklanadi, tizim identifikatorlarni olib tashlaydi, sintetik nusxa yaratadi va o'xshashlik, foydalilik hamda maxfiylik hisobotini beradi. Gauss kopulasi, CTGAN, TVAE va differensial maxfiy model PyTorch/NumPy da yozilgan.

![Boshqaruv paneli](screenshots/01.png)

![Jadvalni oldindan ko'rish](screenshots/02.png)

![Hisobot](screenshots/03.png)

## Natijalar
UCI Adult to'plamida:

| Model | Ustunlar o'xshashligi | TSTR ROC-AUC | Maxfiylik |
|---|---|---|---|
| Gauss kopulasi | 0,996 | 0,872 | xavfsiz |
| CTGAN | 0,937 | 0,866 | xavfsiz |
| TVAE | 0,905 | 0,858 | xavf bor (39 % aniq nusxa) |
| DP-Marginal (ε=1) | 0,995 | 0,530 | kafolatli |

Haqiqiy ma'lumotda ROC-AUC 0,933.

## Ishga tushirish
Python 3.10+ kerak.

- Windows: `Visual/SAYTNI_OCHISH.bat` faylini ikki marta bosing (birinchi marta kutubxonalar o'rnatiladi).
- Yoki qo'lda:

```bash
pip install -r Kod/requirements.txt
cd Kod/4_interfeys
uvicorn app:app --port 8003
```

Brauzerda: http://127.0.0.1:8003

## Ma'lumotlar
UCI Adult, Bank Marketing, Diabetes 130-US Hospitals, Student Performance (CC BY 4.0) va IBM Telco namunalari. Namuna jadvallardagi ID ustunlari sinov uchun qo'shilgan. Katta asl fayllar va o'qitilgan modellar repoda yo'q; `Kod/1_dataset` → `Kod/3_model` skriptlari ularni qayta yaratadi.
