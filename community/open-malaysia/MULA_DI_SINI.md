# Mula di sini — Detektif Harga Bahan Api
[English version](START_HERE.md)

Versi calon ujian sahaja. Anda memerlukan Python 3.9+ dan Git (atau salinan yang dimuat turun). Tiada API berbayar, pakej tambahan atau akaun diperlukan. Gunakan salinan tempatan sementara bagi komit yang diluluskan, bukan salinan persekitaran produksi. Jalankan semua arahan dalam direktori `community/open-malaysia`. Pada Windows, gunakan `py -3` menggantikan `python` jika perlu.

## 1. Latihan tanpa internet
Jalankan `python freshness.py sample.json`. Jangkaan: `stale`, 48 jam. Salin sample.json kepada practice.json, sunting salinan sahaja dengan penyunting teks, dan jalankan `python freshness.py practice.json` selepas setiap perubahan:
- Tetapkan observed kepada null dalam JSON (tanpa tanda petik): unknown.
- Tetapkan observed sama tepat dengan cap masa checked: fresh, 0 jam.
- Tetapkan max_hours kepada true: ralat, kod keluar 2, bukan keputusan.

Ini data sintetik untuk latihan, bukan bukti tentang Malaysia.

## 2. Kumpulkan bukti sebenar
Baca [Detektif Harga Bahan Api](FUEL_CHALLENGE.md) terlebih dahulu. Jalankan:
```sh
python collect_fuel.py
```
Salin nama folder bukti yang dipaparkan ke dalam arahan pengesahan (gantikan FOLDER):
```sh
python verify_evidence.py FOLDER
```
Jangkaan: verified: true dengan verification_scope: local_bundle_consistency. Semakan ini memadankan CSV, metadata dan laporan; ia tidak mengesahkan kebenaran sumber atau masa capaian yang direkodkan. Simpan bundle_sha256 secara berasingan (contohnya serahkan nilai itu secara tertutup kepada penyelaras). Untuk semakan seterusnya, jalankan `python verify_evidence.py FOLDER --expected-bundle-sha256 DIGEST`; gantikan DIGEST dengan nilai yang disimpan berasingan. Hash sepadan menunjukkan bait sepadan dengan rujukan tersebut, bukan pengesahan kerajaan. Kegagalan muat turun bukan bukti gangguan perkhidmatan. Kekalkan folder asal tanpa perubahan; setiap kutipan mewujudkan folder baharu.

## 3. Serahkan hasil ujian secara tertutup
Gunakan [protokol penguji](TESTER_PROTOCOL.md) dan [panduan sumbangan](CONTRIBUTING.md). Catat sumber, masa capaian UTC/MYT, kekerapan penerbitan, tarikh kemas kini sebenar, tarikh kuat kuasa, hash bukti, lesen dan batasan. Tarikh kuat kuasa bukan cap masa penerbitan; harga tidak berubah bukan bukti data lapuk. Jika bukti atau metadata tidak mencukupi, laporkan unknown. Jangan komit rahsia, data peribadi, laporan tempatan atau bukti. Jangan lancarkan atau siarkan secara umum.
