# Exp11 · Üretim kayıtlarından yanıt bulma

[Deney düzeni](../BENCHMARK.md) · [Metrikler](metrics.csv) · [Soru bazında](observations.csv) · [Ham koşu](snapshot.json.gz)

480 soru, 1920 arama ve aynı girdiler birleştirildikten sonra 921 Claude Haiku 5.5 yanıtı. Her adımda en fazla iki aday tutuldu. Tüm yüzdeler o satırdaki soru sayısı üzerinden hesaplandı.

Doğru cevap sonucun eşleşmesidir. Tüm kanıt, gereken kayıtların tamamının model girdisine girdiğini gösterir. Doğru yol, modelin servis ve besleyici seçimleriyle ulaştığı sıranın eşleşmesidir. İkisi doğru sütunu hem doğru cevap hem de doğru yol gerektirir.

## Sonuç ve kanıt

| Hop | Yöntem | Doğru cevap | Başarı | Tüm kanıt | Doğru yol | İkisi doğru |
|---|---|---:|---:|---:|---:|---:|
| 1-20 | SQL | 139/480 | %28.96 | %55.00 | %37.92 | %23.33 |
| 1-20 | VectorDB | 139/480 | %28.96 | %55.21 | %37.08 | %21.88 |
| 1-20 | Graph | 139/480 | %28.96 | %55.21 | %37.08 | %21.88 |
| 1-20 | Graph Embedding | 142/480 | %29.58 | %55.62 | %37.92 | %22.92 |
| 1-5 | SQL | 78/120 | %65.00 | %88.33 | %62.50 | %60.00 |
| 1-5 | VectorDB | 75/120 | %62.50 | %90.00 | %60.00 | %55.00 |
| 1-5 | Graph | 75/120 | %62.50 | %90.00 | %60.00 | %55.00 |
| 1-5 | Graph Embedding | 77/120 | %64.17 | %90.00 | %63.33 | %59.17 |
| 6-10 | SQL | 31/120 | %25.83 | %60.83 | %35.83 | %16.67 |
| 6-10 | VectorDB | 35/120 | %29.17 | %61.67 | %35.00 | %15.83 |
| 6-10 | Graph | 35/120 | %29.17 | %61.67 | %35.00 | %15.83 |
| 6-10 | Graph Embedding | 32/120 | %26.67 | %63.33 | %35.00 | %15.83 |
| 11-15 | SQL | 14/120 | %11.67 | %36.67 | %28.33 | %8.33 |
| 11-15 | VectorDB | 13/120 | %10.83 | %35.83 | %28.33 | %8.33 |
| 11-15 | Graph | 13/120 | %10.83 | %35.83 | %28.33 | %8.33 |
| 11-15 | Graph Embedding | 17/120 | %14.17 | %35.83 | %28.33 | %8.33 |
| 16-20 | SQL | 16/120 | %13.33 | %34.17 | %25.00 | %8.33 |
| 16-20 | VectorDB | 16/120 | %13.33 | %33.33 | %25.00 | %8.33 |
| 16-20 | Graph | 16/120 | %13.33 | %33.33 | %25.00 | %8.33 |
| 16-20 | Graph Embedding | 16/120 | %13.33 | %33.33 | %25.00 | %8.33 |

## Soru başına süre ve token kullanımı

Toplam süre, arama ve model süresinin toplamıdır. Son iki sütunda başarısız denemeler dahil toplam tokenlar doğru cevap sayısına bölünür. Yalnızca doğru çağrıların ortalaması ve SQL’e oranlar CSV’de bulunur.

| Hop | Yöntem | Arama ms | Toplam sn | Girdi | Çıktı | Girdi/doğru | Çıktı/doğru |
|---|---|---:|---:|---:|---:|---:|---:|
| 1-20 | SQL | 17.85 | 1.341 | 3451.8 | 150.3 | 11920 | 519 |
| 1-20 | VectorDB | 28.61 | 1.343 | 3445.5 | 148.0 | 11898 | 511 |
| 1-20 | Graph | 27.29 | 1.341 | 3445.5 | 148.0 | 11898 | 511 |
| 1-20 | Graph Embedding | 27.49 | 1.333 | 3447.7 | 146.1 | 11654 | 494 |
| 1-5 | SQL | 4.43 | 0.870 | 1448.6 | 90.3 | 2229 | 139 |
| 1-5 | VectorDB | 27.78 | 0.894 | 1448.3 | 90.3 | 2317 | 145 |
| 1-5 | Graph | 27.56 | 0.893 | 1448.3 | 90.3 | 2317 | 145 |
| 1-5 | Graph Embedding | 27.44 | 0.895 | 1448.4 | 90.3 | 2257 | 141 |
| 6-10 | SQL | 9.72 | 1.216 | 2810.8 | 167.0 | 10881 | 647 |
| 6-10 | VectorDB | 27.94 | 1.207 | 2801.3 | 165.1 | 9604 | 566 |
| 6-10 | Graph | 26.93 | 1.206 | 2801.3 | 165.1 | 9604 | 566 |
| 6-10 | Graph Embedding | 27.25 | 1.198 | 2804.6 | 164.0 | 10517 | 615 |
| 11-15 | SQL | 22.47 | 1.557 | 4153.1 | 171.2 | 35598 | 1467 |
| 11-15 | VectorDB | 29.38 | 1.523 | 4142.8 | 165.0 | 38241 | 1523 |
| 11-15 | Graph | 27.82 | 1.522 | 4142.8 | 165.0 | 38241 | 1523 |
| 11-15 | Graph Embedding | 28.24 | 1.527 | 4152.8 | 167.4 | 29314 | 1182 |
| 16-20 | SQL | 34.77 | 1.721 | 5394.7 | 172.7 | 40461 | 1295 |
| 16-20 | VectorDB | 29.32 | 1.746 | 5389.6 | 171.4 | 40422 | 1285 |
| 16-20 | Graph | 26.84 | 1.744 | 5389.6 | 171.4 | 40422 | 1285 |
| 16-20 | Graph Embedding | 27.05 | 1.709 | 5384.9 | 162.8 | 40387 | 1221 |

## Aynı sorularda SQL ile fark

| Karşılaştırılan yöntem | Yalnız yöntem doğru | Yalnız SQL doğru | İkisi de doğru | İkisi de yanlış | Graph ile aynı girdi |
|---|---:|---:|---:|---:|---:|
| SQL | 0 | 0 | 139 | 341 | 233/480 |
| VectorDB | 23 | 23 | 116 | 318 | 480/480 |
| Graph | 23 | 23 | 116 | 318 | 480/480 |
| Graph Embedding | 26 | 23 | 116 | 315 | 277/480 |

## Aday sınırının etkisi

Tabloda tüm gerekli kayıtları getiren aramaların yüzdesi var. Yalnızca iki adaylı koşuda model yanıtı alındı. Daha geniş arama daha çok belge döndürür. Son iki sütun ortalama kayıt sayısını gösterir.

| Hop | Yöntem | 1 | 2 | 4 | 8 | 16 | Kayıt (2) | Kayıt (16) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1-20 | SQL | %31.9 | %55.0 | %67.3 | %84.0 | %100.0 | 22.0 | 70.7 |
| 1-20 | VectorDB | %36.7 | %55.2 | %65.6 | %76.0 | %100.0 | 22.0 | 70.7 |
| 1-20 | Graph | %36.7 | %55.2 | %65.6 | %76.0 | %100.0 | 22.0 | 70.7 |
| 1-20 | Graph Embedding | %36.7 | %55.6 | %66.0 | %76.9 | %100.0 | 22.0 | 70.7 |
| 1-5 | SQL | %55.0 | %88.3 | %100.0 | %100.0 | %100.0 | 7.0 | 7.8 |
| 1-5 | VectorDB | %60.8 | %90.0 | %100.0 | %100.0 | %100.0 | 7.0 | 7.8 |
| 1-5 | Graph | %60.8 | %90.0 | %100.0 | %100.0 | %100.0 | 7.0 | 7.8 |
| 1-5 | Graph Embedding | %60.8 | %90.0 | %100.0 | %100.0 | %100.0 | 7.0 | 7.8 |
| 6-10 | SQL | %32.5 | %60.8 | %84.2 | %96.7 | %100.0 | 17.0 | 32.6 |
| 6-10 | VectorDB | %37.5 | %61.7 | %84.2 | %95.0 | %100.0 | 16.9 | 32.6 |
| 6-10 | Graph | %37.5 | %61.7 | %84.2 | %95.0 | %100.0 | 16.9 | 32.6 |
| 6-10 | Graph Embedding | %37.5 | %63.3 | %85.0 | %96.7 | %100.0 | 17.0 | 32.6 |
| 11-15 | SQL | %19.2 | %36.7 | %47.5 | %71.7 | %100.0 | 26.9 | 92.2 |
| 11-15 | VectorDB | %22.5 | %35.8 | %42.5 | %62.5 | %100.0 | 26.9 | 92.2 |
| 11-15 | Graph | %22.5 | %35.8 | %42.5 | %62.5 | %100.0 | 26.9 | 92.2 |
| 11-15 | Graph Embedding | %22.5 | %35.8 | %43.3 | %60.0 | %100.0 | 26.9 | 92.2 |
| 16-20 | SQL | %20.8 | %34.2 | %37.5 | %67.5 | %100.0 | 37.0 | 150.1 |
| 16-20 | VectorDB | %25.8 | %33.3 | %35.8 | %46.7 | %100.0 | 37.0 | 150.1 |
| 16-20 | Graph | %25.8 | %33.3 | %35.8 | %46.7 | %100.0 | 37.0 | 150.1 |
| 16-20 | Graph Embedding | %25.8 | %33.3 | %35.8 | %50.8 | %100.0 | 37.0 | 150.1 |

## 16–20 hopta metin kararları

İki kararlı vakalarda servis kaydı ve sözleşme maddesi seçilir. Diğerlerinde hangi üretim girdisinin kusurla ilişkili olduğuna da karar verilir.

| Karar | Yöntem | Vaka | Tüm kanıt | Doğru cevap | Cevap ve yol doğru | Tüm kanıt (8 aday) |
|---|---|---:|---:|---:|---:|---:|
| 2 | SQL | 40 | 40 | 11 | 10 | 40 |
| 2 | VectorDB | 40 | 40 | 11 | 10 | 40 |
| 2 | Graph | 40 | 40 | 11 | 10 | 40 |
| 2 | Graph Embedding | 40 | 40 | 11 | 10 | 40 |
| >2 | SQL | 80 | 1 | 5 | 0 | 41 |
| >2 | VectorDB | 80 | 0 | 5 | 0 | 16 |
| >2 | Graph | 80 | 0 | 5 | 0 | 16 |
| >2 | Graph Embedding | 80 | 0 | 5 | 0 | 21 |

## Her derinlikte doğru cevap

| Hop | Soru | SQL | VectorDB | Graph | Graph Embedding |
|---|---:|---:|---:|---:|---:|
| 1 | 24 | 16 (%66.7) | 16 (%66.7) | 16 (%66.7) | 16 (%66.7) |
| 2 | 24 | 18 (%75.0) | 18 (%75.0) | 18 (%75.0) | 18 (%75.0) |
| 3 | 24 | 16 (%66.7) | 16 (%66.7) | 16 (%66.7) | 16 (%66.7) |
| 4 | 24 | 14 (%58.3) | 14 (%58.3) | 14 (%58.3) | 16 (%66.7) |
| 5 | 24 | 14 (%58.3) | 11 (%45.8) | 11 (%45.8) | 11 (%45.8) |
| 6 | 24 | 8 (%33.3) | 8 (%33.3) | 8 (%33.3) | 9 (%37.5) |
| 7 | 24 | 6 (%25.0) | 6 (%25.0) | 6 (%25.0) | 6 (%25.0) |
| 8 | 24 | 5 (%20.8) | 7 (%29.2) | 7 (%29.2) | 4 (%16.7) |
| 9 | 24 | 8 (%33.3) | 9 (%37.5) | 9 (%37.5) | 9 (%37.5) |
| 10 | 24 | 4 (%16.7) | 5 (%20.8) | 5 (%20.8) | 4 (%16.7) |
| 11 | 24 | 3 (%12.5) | 3 (%12.5) | 3 (%12.5) | 4 (%16.7) |
| 12 | 24 | 3 (%12.5) | 3 (%12.5) | 3 (%12.5) | 4 (%16.7) |
| 13 | 24 | 3 (%12.5) | 4 (%16.7) | 4 (%16.7) | 5 (%20.8) |
| 14 | 24 | 2 (%8.3) | 1 (%4.2) | 1 (%4.2) | 2 (%8.3) |
| 15 | 24 | 3 (%12.5) | 2 (%8.3) | 2 (%8.3) | 2 (%8.3) |
| 16 | 24 | 3 (%12.5) | 3 (%12.5) | 3 (%12.5) | 2 (%8.3) |
| 17 | 24 | 2 (%8.3) | 4 (%16.7) | 4 (%16.7) | 3 (%12.5) |
| 18 | 24 | 3 (%12.5) | 4 (%16.7) | 4 (%16.7) | 5 (%20.8) |
| 19 | 24 | 3 (%12.5) | 3 (%12.5) | 3 (%12.5) | 3 (%12.5) |
| 20 | 24 | 5 (%20.8) | 2 (%8.3) | 2 (%8.3) | 3 (%12.5) |

## Kullanım kaydı

Ana koşuda API toplam 3,500,056 girdi ve 144,647 çıktı tokenı bildirdi. Aynı girdi bir kez çalıştırıldı. Yöntem tabloları tek başına çalıştırmanın tahmini maliyeti için bu çağrının tüm kullanımını ilgili her yönteme yazar. Satırlar faturayı hesaplamak için toplanmamalıdır.

| Yöntem | BM25 karşılaştırması | Metin vektörü karşılaştırması | Düğüm vektörü sorgusu |
|---|---:|---:|---:|
| SQL | 5824 | 0 | 0 |
| VectorDB | 0 | 5824 | 0 |
| Graph | 0 | 5824 | 0 |
| Graph Embedding | 0 | 5824 | 3152 |
