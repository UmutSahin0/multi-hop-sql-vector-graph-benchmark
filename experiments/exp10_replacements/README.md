# Exp10 · Tek soruyla RFC değişim geçmişi

[Ölçümler](results/report.md) · [Hop başına CSV](results/metrics.csv) · [60 soru çifti](questions.json) · [Referans yollar](key.json) · [480 ham sonuç](results/search.jsonl)

> Which RFC ultimately superseded the December 2015 memo on the terminology used in DNS? Please include the full replacement history.

Kullanıcı bazen eski bir standardın yalnızca konusunu ve yayın tarihini, bazen de numarasını bilir. Aynı 60 başlangıç için bu iki durumu ayrı ölçtük. Arama fonksiyonu yalnız yöntem adını ve tek soru metnini alır. Numara bilindiğinde aynı örnek şu hale gelir.

> Which RFC ultimately superseded RFC 7719? Please include the full replacement history.

Soruda ara kayıtlar, son kayıt, adım sayısı veya durma noktası verilmez. İngilizce soru kalıplarını sabit bir ayrıştırıcı okur. Bu deney serbest sohbet veya modelin soru anlama becerisini ölçmez. Her iki biçimde de istenen yanıt, son belge ve ona götüren sıralı kaynak listesidir. Bir hop bir gerçek ikame geçişidir. 20 hopta 21 belge vardır. [Exp9](../exp9_dense/README.md) her belge için ayrı bir ipucu verir ve ilk belgeyi de sayar. Yüzdeler doğrudan karşılaştırılamaz.

## Bulgular

Konu ve yayın ayı verildiğinde her yöntem 56/60 tam sıra buldu. SQL ile metin vektörleri farklı soruları kaçırdı. Dört yöntemin her hatası başlangıç seçiminde oldu. RFC numarası biliniyorsa tüm yöntemler 60/60 buldu. Bu durumda vektör sorgusu çalıştırmaya gerek yok. İki graf satırı aynı doğrudan erişim yolunu kullanır.

16–20 geçişte numara bilindiğinde yerel bellekteki grafın ortalama arama süresi 0,042 ms, XML okuyan SQLite’ın 1,640 ms oldu. Konu ve ay ile aynı grupta SQL ortalama 5,19 ms, Graph 116,88 ms sürdü. İkinci ölçüme E5 kodlama ve yerel Qdrant tarih filtresi de giriyor. Bu sonuçlar farklı veri gösterimlerini ve arama yöntemlerini birlikte ölçer. Sunucu tabanlı veritabanlarına genellenemez.

## Uygulama

- [Exp9 arşivini](../exp9_dense/archive.py) kullanıyoruz. Kalıcı şema 9.884 ham XML kaydı ve beş PDF içerir. Bütün arama indeksleri ve graf bu kayıtlardan türetilir. SQL’e ilişki tablosu, soru veya cevap eklenmez.
- SQL, soru metninden çıkarılan konu için geçici FTS5 indeksini BM25 ile sıralar. Yayın ayını XML’den türetilen tarihle eşler. Sonraki her RFC’yi birincil anahtarla okur ve XML’deki `obsoleted-by` alanını çözer.
- VectorDB, aynı ay içinde E5 ve Qdrant ile konu arar. Açıkça verilen ardıl kimliklerini Qdrant metadatasından okur. Bu yöntem vektör araması ve kimlikle erişimi birleştirir. Benzerlikten ikame ilişkisi tahmin etmez.
- Graph, aynı E5 aramasından sonra yayıncıdaki `obsoletes` alanından oluşturulan yönlü NetworkX grafını izler.
- Graph Embedding, tarihi tutan adayları ayrıca yapısal benzerlikle sıralar. Tarih filtresiz konu aramasının ilk üç sonucu [düğüm vektörü](../exp9_dense/topology.py) sorgusuna kaynak olur. E5 sırasının puanına yapısal sıranın puanı 0,6 ağırlıkla eklenir. Her iki puan 1/(4 + sıfırdan başlayan sıra) biçimindedir. Geçişler için gerçek graf kullanılır. Bu koşuda 120 metin ve 60 düğüm araması yapıldı.
- Her yöntemde kayıt ardılı kalmadığında işlem biter. Yalnızca `updates` ile bağlı yayınlar bir standardın yerini almaz. Arşiv dışındaki yayınlar kapsam dışıdır. Dal, döngü veya eksik kayıt varsa sistem tek bir sonuç uydurmaz.
- [Soru hazırlama](cases.py) ve [puanlama](metrics.py) aramadan ayrıdır. Puanlama önce ilk belgeyi, ardından son belgeyi ve tüm sırayı karşılaştırır. Eksik yollar başarısızdır. Son belge, arşivdeki ikame geçmişinin sonudur. Aktif bir standardı garanti etmez.
- Sıra ve son belge doğrudan döndürüldüğü için üretici model çağrısı ve ücretli giriş/çıkış tokenı yoktur. Süreler tek koşuda, karışık sırayla, ısınmış indekslerde ölçüldü. Kurulum ve indeks oluşturma hariçtir.

## Sınırlar

Yalnız tek ardıllı zincirleri seçtik. Uzun örnekler az sayıda yayın ailesinden gelir. 16–20 geçişteki 11 zincir yalnız iki farklı belgede biter. İki soruda o ay tek yayın vardır. Tarih biliniyorsa ilk kaydı bulmak kolaylaşabilir. Bu örneklem, dallanan ilişkilerde veya yayın tarihi bilinmeyen açık uçlu sorularda hangi yöntemin daha iyi olacağını göstermez.

## Yeniden çalıştırma

İlk iki komut kaydedilmiş sonuçları çevrimdışı doğrular. Diğerleri için [Exp9 kaynakları ve bağımlılıkları](../exp9_dense/README.md) gerekir. Arama varsayılan olarak yeni bir `runs` dizinine yazar. Yeni koşular için boş bir `--directory` seçin.

```sh
python -m unittest discover -s experiments/exp10_replacements
python lab.py exp10 report
python -m pip install -r experiments/exp9_dense/requirements.txt
python lab.py exp10 verify
python lab.py exp10 search
python lab.py exp10 report --directory experiments/exp10_replacements/runs
```
