# Exp10 · Tek soruyla RFC değişim geçmişi

[Yöntem](../README.md) · [Sorular](../questions.json) · [Cevap anahtarı](../key.json) · [Aramalar](search.jsonl) · [Her geçiş sayısı için CSV](metrics.csv)

Aynı 60 başlangıç iki biçimde soruldu. Bir hop, eski RFC’den onu yürürlükten kaldıran RFC’ye bir geçiştir. İlk belge, son belge ve tam sıra ayrı ölçülür. Ana başarı ölçütü eksiksiz, doğru sıradır. Tüm aramalar yereldir. Üretici model çağrısı yapılmadı.

## Yayın ayı ve konu

| Hop | Yöntem | İlk belge | Son belge | Tam sıra | Başarı | Ort. ms | Medyan ms |
|---|---|---:|---:|---:|---:|---:|---:|
| 1-20 | SQL | 56/60 | 56/60 | 56/60 | %93.3 | 3.6584 | 3.4451 |
| 1-20 | VectorDB | 56/60 | 56/60 | 56/60 | %93.3 | 154.9093 | 140.9743 |
| 1-20 | Graph | 56/60 | 56/60 | 56/60 | %93.3 | 149.2314 | 132.3445 |
| 1-20 | Graph Embedding | 56/60 | 56/60 | 56/60 | %93.3 | 183.0333 | 176.0377 |
| 1-5 | SQL | 21/25 | 21/25 | 21/25 | %84.0 | 2.0012 | 1.7980 |
| 1-5 | VectorDB | 22/25 | 22/25 | 22/25 | %88.0 | 172.1398 | 171.8595 |
| 1-5 | Graph | 22/25 | 22/25 | 22/25 | %88.0 | 149.5190 | 159.8377 |
| 1-5 | Graph Embedding | 22/25 | 22/25 | 22/25 | %88.0 | 194.9018 | 189.5544 |
| 6-10 | SQL | 14/14 | 14/14 | 14/14 | %100.0 | 4.4368 | 3.8369 |
| 6-10 | VectorDB | 13/14 | 13/14 | 13/14 | %92.9 | 140.4666 | 140.9743 |
| 6-10 | Graph | 13/14 | 13/14 | 13/14 | %92.9 | 160.8439 | 142.2544 |
| 6-10 | Graph Embedding | 13/14 | 13/14 | 13/14 | %92.9 | 172.8869 | 167.2655 |
| 11-15 | SQL | 10/10 | 10/10 | 10/10 | %100.0 | 5.0272 | 4.7873 |
| 11-15 | VectorDB | 10/10 | 10/10 | 10/10 | %100.0 | 148.9489 | 123.6341 |
| 11-15 | Graph | 10/10 | 10/10 | 10/10 | %100.0 | 167.8449 | 160.4070 |
| 11-15 | Graph Embedding | 10/10 | 10/10 | 10/10 | %100.0 | 192.1006 | 204.0016 |
| 16-20 | SQL | 11/11 | 11/11 | 11/11 | %100.0 | 5.1899 | 5.3763 |
| 16-20 | VectorDB | 11/11 | 11/11 | 11/11 | %100.0 | 139.5492 | 127.4986 |
| 16-20 | Graph | 11/11 | 11/11 | 11/11 | %100.0 | 116.8767 | 110.0108 |
| 16-20 | Graph Embedding | 11/11 | 11/11 | 11/11 | %100.0 | 160.7298 | 144.1244 |

## RFC numarası biliniyor

| Hop | Yöntem | İlk belge | Son belge | Tam sıra | Başarı | Ort. ms | Medyan ms |
|---|---|---:|---:|---:|---:|---:|---:|
| 1-20 | SQL | 60/60 | 60/60 | 60/60 | %100.0 | 0.9351 | 0.7437 |
| 1-20 | VectorDB | 60/60 | 60/60 | 60/60 | %100.0 | 0.1298 | 0.1195 |
| 1-20 | Graph | 60/60 | 60/60 | 60/60 | %100.0 | 0.0293 | 0.0257 |
| 1-20 | Graph Embedding | 60/60 | 60/60 | 60/60 | %100.0 | 0.0309 | 0.0284 |
| 1-5 | SQL | 25/25 | 25/25 | 25/25 | %100.0 | 0.4527 | 0.4351 |
| 1-5 | VectorDB | 25/25 | 25/25 | 25/25 | %100.0 | 0.0723 | 0.0672 |
| 1-5 | Graph | 25/25 | 25/25 | 25/25 | %100.0 | 0.0191 | 0.0183 |
| 1-5 | Graph Embedding | 25/25 | 25/25 | 25/25 | %100.0 | 0.0218 | 0.0184 |
| 6-10 | SQL | 14/14 | 14/14 | 14/14 | %100.0 | 0.8590 | 0.7782 |
| 6-10 | VectorDB | 14/14 | 14/14 | 14/14 | %100.0 | 0.1500 | 0.1168 |
| 6-10 | Graph | 14/14 | 14/14 | 14/14 | %100.0 | 0.0300 | 0.0312 |
| 6-10 | Graph Embedding | 14/14 | 14/14 | 14/14 | %100.0 | 0.0262 | 0.0267 |
| 11-15 | SQL | 10/10 | 10/10 | 10/10 | %100.0 | 1.4722 | 1.3348 |
| 11-15 | VectorDB | 10/10 | 10/10 | 10/10 | %100.0 | 0.1545 | 0.1436 |
| 11-15 | Graph | 10/10 | 10/10 | 10/10 | %100.0 | 0.0399 | 0.0413 |
| 11-15 | Graph Embedding | 10/10 | 10/10 | 10/10 | %100.0 | 0.0392 | 0.0384 |
| 16-20 | SQL | 11/11 | 11/11 | 11/11 | %100.0 | 1.6399 | 1.6961 |
| 16-20 | VectorDB | 11/11 | 11/11 | 11/11 | %100.0 | 0.2121 | 0.2092 |
| 16-20 | Graph | 11/11 | 11/11 | 11/11 | %100.0 | 0.0421 | 0.0385 |
| 16-20 | Graph Embedding | 11/11 | 11/11 | 11/11 | %100.0 | 0.0499 | 0.0466 |

## Eksik veya yanlış sıralar

- Q003 (topic, SQL) için beklenen başlangıç RFC9280, bulunan RFC9110. Durum `terminal`.
- Q023 (topic, Graph) için beklenen başlangıç RFC1425, bulunan RFC1426. Durum `terminal`.
- Q023 (topic, Graph Embedding) için beklenen başlangıç RFC1425, bulunan RFC1426. Durum `terminal`.
- Q023 (topic, VectorDB) için beklenen başlangıç RFC1425, bulunan RFC1426. Durum `terminal`.
- Q031 (topic, Graph) için beklenen başlangıç RFC6635, bulunan RFC6548. Durum `terminal`.
- Q031 (topic, Graph Embedding) için beklenen başlangıç RFC6635, bulunan RFC6548. Durum `terminal`.
- Q031 (topic, SQL) için beklenen başlangıç RFC6635, bulunan RFC6575. Durum `terminal`.
- Q031 (topic, VectorDB) için beklenen başlangıç RFC6635, bulunan RFC6548. Durum `terminal`.
- Q049 (topic, Graph) için beklenen başlangıç RFC95, bulunan RFC101. Durum `terminal`.
- Q049 (topic, Graph Embedding) için beklenen başlangıç RFC95, bulunan RFC101. Durum `terminal`.
- Q049 (topic, VectorDB) için beklenen başlangıç RFC95, bulunan RFC101. Durum `terminal`.
- Q057 (topic, Graph) için beklenen başlangıç RFC1081, bulunan RFC1082. Durum `terminal`.
- Q057 (topic, Graph Embedding) için beklenen başlangıç RFC1081, bulunan RFC1082. Durum `terminal`.
- Q057 (topic, SQL) için beklenen başlangıç RFC1081, bulunan RFC1082. Durum `terminal`.
- Q057 (topic, VectorDB) için beklenen başlangıç RFC1081, bulunan RFC1082. Durum `terminal`.
- Q060 (topic, SQL) için beklenen başlangıç RFC772, bulunan RFC771. Durum `terminal`.

## Örneklem

Her satır aynı 60 başlangıcın bir alt grubudur. Tek bir yayın bulunan aylarda tarih belgeyi tek başına belirleyebilir.

| Hop | Soru | Farklı son belge | Farklı belge | Tek yayınlı ay |
|---|---:|---:|---:|---:|
| 1–5 | 25 | 21 | 89 | 0 |
| 6–10 | 14 | 5 | 46 | 0 |
| 11–15 | 10 | 2 | 32 | 0 |
| 16–20 | 11 | 2 | 43 | 2 |
