# Exp11 · Üretim kayıtlarıyla çok adımlı arama

[480 test sorusunun sonuçları](results/report.md) · [Yöntem ve sınırlar](BENCHMARK.md) · [Metrikler](results/metrics.csv) · [Tek tek yanıtlar](results/observations.csv)

Calder Wire Works kurgusal bir kablo üreticisidir. ERP verisini, servis notlarını, sözleşmeleri ve denetimleri aynı üretim akışından ürettik. AdventureWorks veya gerçek müşteri verisi kullanmadık. [Arşiv biçimi ve alanlar](DATA.md) ile [SQL şeması](schema.sql) depoda bulunur.

## Örnek soru

> We need to provision a supplier claim for CS-305444. If confirmed, who owes the credit and what is its value in USD?

Müşteri bir kablonun uzak ucunda gerilim düşüklüğü bildirir. İki servis raporundan biri potansiyel farkı, diğeri kılıftaki çatlakları anlatır. İlk rapor ilgili sevkiyatı belirler. Bazı üretim emirleri iki girdi kullanır. İkisi de gerçekten tüketilmiş olduğundan hangi makaranın inceleneceği vardiya kaydından anlaşılır. Sözleşme, arıza türüne göre oran ve üst sınır verir.

Bu geliştirme örneğinin beklenen yanıtı **Junction Drawn Wire, 918,05 USD**. Cevap 20 ilişki geçişi ve 16 metin kararı içerir. Kullanıcı sorusu ara belgeleri, adım sayısını veya hangi sözleşmenin geçerli olduğunu söylemez.

## Veri kartı

| İçerik | Adet |
|---|---:|
| Farklı müşteri vakası ve İngilizce soru | 600 |
| Sipariş / sevkiyat / fatura | Her biri 1.200 |
| Servis raporu / yazışma / mal kabul notu | Her biri 1.200 |
| Üretim emri ve vardiya kaydı | 7.944 |
| Malzeme çıkış satırı | 12.112 |
| Tedarikçi sözleşmesi / denetim PDF’i | 120 / 120 |
| İndekslenen metin, PDF’ler dahil | 12.384 |
| Graf düğümü / yönlü ilişki | 17.904 / 23.752 |
| Metin / düğüm vektörü boyutu | 384 / 256 |

Her derinlikte 30 farklı vaka var. Altısı geliştirme, 24’ü test için ayrıldı. İki küme ortak müşteri, lot, tedarikçi veya aynı bağlı bileşenden kayıt paylaşmaz. Geliştirme ve test vakalarının şikâyet ve servis ifadeleri de farklıdır. Aynı küme içinde birden fazla vaka aynı tedarikçiye gidebilir.

## Etiketler

- `hops` yönlü kayıt grafında şikâyetten son kanıta geçiş sayısıdır. Başlangıç kaydı sayılmaz. Çıkış fişi bir tüketim ilişkisidir. Satırdaki miktar ve besleyici o ilişkiye aittir. Yapay ara kayıtlarla geçiş eklenmez.
- `semantic_steps` referans çözümdeki metin kararlarını sayar. Servis raporunu seçme bir karar, iki besleyici arasındaki her seçim bir karar, geçerli sözleşme maddesini seçme bir karardır. Bu etiket minimum vektör sorgusu veya model çağrısı sayısı değildir. Düzenli ifadelerle de çözülebilen örnekler vardır.
- `path` sıralı kanıt kimliklerini tutar. `answer` kısa yanıt veya tedarikçi ve USD tutarıdır. `split` yalnız değerlendirme içindir. Para hesabında tam sayı sent kullanılır. Yüzdelik tutar en yakın sente, yarım sent yukarı yuvarlanır. Ardından sözleşme üst sınırı uygulanır.

| Geçiş | Sorulan bilgi | Metin kararı |
|---|---|---|
| 1–3 | Teknisyen, takip kodu veya son üretim hattı | 1 |
| 4–6 | Döküm numarası, birim fiyat veya tedarikçi sevk yeri | 1–2 |
| 7–20 | Tedarikçi ve koşullu alacak tutarı | 2–16 |

7–20 grubunda görev sabit kalır. 20 geçişte onar vaka 2, 9 ve 16 metin kararı gerektirir. Aynı derinlikte metin yükünün etkisini ölçmek için bu grupları ayrı raporlayın. İlk altı derinlikte hedef alan değiştiği için başarı farkı yalnız zincir uzunluğuna bağlanamaz. Metinler şablonlarla üretildi. Bu deney gerçek üretim verisi üzerinde doğrulama yerine geçmez.

## Üretim ve denetim

Python 3.11+ ile depo kökünde çalıştırın. Varsayılan dizin `experiments/exp11_erp/runs/release`. Yeni üretim için boş bir `--directory` belirtin. Göreli yollar depo kökünden çözülür.

```sh
python -m pip install -r experiments/exp11_erp/requirements.txt
python lab.py exp11 build
python lab.py exp11 verify
python lab.py exp11 embed
python lab.py exp11 package
```

`build` sabit tohumla SQLite, questions.json ve key.json oluşturur. `derive` yalnız ham SQLite okuyarak metinleri, PDF’leri, düğümleri ve bağlantıları çıkarır. `embed` bu işlemi de yapar, ilk kullanımda sabit revizyonlu çok dilli E5 modelini indirir. Graf vektörleri Exp9’daki yapısal projeksiyonla oluşturulur. Düğüm özelliklerine etiket veya cevap eklenmez. Donanım vektörlerde küçük sayısal farklara yol açabilir.

`verify` ham metinlerden ve sözleşmelerden cevapları tekrar hesaplar. Tüm yolları, en kısa yönlü mesafeleri, yabancı anahtarları ve kümelerin ayrılığını denetler. `package` bunlara ek olarak türetilen kayıtları, PDF baytlarını, vektör boyutlarını, normları ve ZIP içeriklerini kontrol eder.

## Değerlendirme ayrımı

`exp11-data.zip` yalnız veri, soru ve indeks dosyalarını içerir. `exp11-evaluation.zip` içindeki key.json ve labels.csv değerlendiricide kalır. Üretici, doğrulayıcı, README ve etiket dosyaları arama kapsamına alınmaz. Her sisteme tek bir sorunun yalnız metni gönderilir. Bu klasördeki doğrulayıcı sentetik verinin kurallarını bilir ve benchmark yöntemi olarak kullanılamaz.

Dört yöntem için aynı model, çağrı limiti, zaman aşımı ve token bütçesiyle çalışın. Test kümesinde son yanıt ve kanıt doğruluğunu ayrı tutun. Gerçek metin aramalarını ve düğüm sorgularını ayrıca kaydedin. Başarı başına maliyette başarısız denemelerin tokenları da paya girer. Sıfır başarı için oran tanımsızdır.
