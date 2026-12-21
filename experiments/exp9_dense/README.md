# Exp9 · Çok adımlı aramada metin ve graf embedding’leri

Bu deneyde dört yöntem de her belge için ayrı bir ipucu alır. Ara adımları vermeden tek soru sormak için [Exp10](../exp10_replacements/README.md) kullanın.

## 15–20 hopta graf SQL’i geçiyor mu?

[Uzun zincirlerin sonuçları](results/report_long.md) · [20 yeni İngilizce soru](results/questions_long_en.md) · [CSV](results/metrics_long.csv) · [Kısaltılmış aramalar](results/prefixes.jsonl)

15–20 hopta SQL ve Graph Embedding 24 soruda 20’şer tam yol buldu. Normal Graph 19 tam yol buldu. Son satırı doğru olan yanıt sayısı SQL’de 16, iki graf yönteminde 15’ti. 20 hopluk dört soruda üç yöntem de aynı belgeleri aynı sırayla getirdi. Yanıt sayılarındaki fark bu dört soruda bağımsız model çağrılarından kaynaklandı.

Önceki 15 hopluk sorular korundu. Aynı arşivde 16–20 hopa dörder İngilizce soru eklendi. Her zincir, uçları arasında tek bir en kısa yoldur. Yeni 20 soruda 360 konum ve 116 farklı yayın var. 89 yayının ipuçları ilk deneyden aynen alındı. 27 yayın için yeni ipucu üretildi. Yeni soruların uçları kendi içinde farklıdır. Önceki deneyin uçlarından 12’si yeniden kullanıldı. Bazı belgeler 15 farklı zincirde geçiyor. Bu örtüşme ve derinlik başına dört soru, genellemeyi sınırlar.

16–20 hopta SQL 18, Graph 17, Graph Embedding 18 ve VectorDB 0 tam yol getirdi. SQL ve Graph Embedding 16 soruda aynı sıralı yolu buldu. Bunların dördünde modelin son satır başarısı farklıydı. SQL’e Graph ile aynı E5 adaylarını verince 20 soruda da normal Graph ile aynı yollar çıktı. Her adımda ayrı metin araması yapan FTS ve E5 birleşimi 19 tam yol buldu. Tüm ipuçları için tek E5 sorgusu kullanan karşılığı 15 yol buldu.

İlk 5, 10 ve 15 ipucuyla yapılan ek aramalarda önceki yanıtları kesmek yerine arama her seferinde o noktaya kadar görünen ipuçlarıyla çalıştırıldı. Sonraki ipuçları sisteme verilmedi. Bu kontrol yalnız belge seçimini ölçer. Uzunluk arttıkça grafın SQL’e karşı sürekli artan bir üstünlüğü gözlenmedi.

Depo kökünde `python lab.py exp9 report --long` yayımlanan uzun zincir tablosunu üretir. Aşağıdaki komutlar yeni koşu içindir. Yalnızca `answer --long` ücretlidir ve 80 model isteği gönderir. Aynı dizinde önceki İngilizce koşu da varsa rapor 15 hopu ve önceki grupları içerir.

```sh
python lab.py exp9 verify --long
python lab.py exp9 search --long
python lab.py exp9 prefixes
python lab.py exp9 answer --long
python lab.py exp9 report --long --directory experiments/exp9_dense/runs
```

## İlk 60 soru · 1–15 hop

[Hop başına tablo](results/report.md) · [CSV](results/metrics.csv) · [60 İngilizce soru](results/questions_en.md) · [60 Türkçe soru](results/questions.md) · [İki dilde ipuçları](questions.json) · [Cevap anahtarı](key.json)

**İngilizce sorularda doğru belge sayısı ile yanıt biçimini ayrı değerlendirmek gerekiyor.** 11–15 hopta Graph Embedding 20 zincirin 16’sını eksiksiz getirdi. Model 15 soruda son satıra doğru kod dizisini ve sayıyı yazdı. Bu 15 yanıtın tümünde ek metin bulunduğundan tek satır kuralıyla başarı 0/20 oldu. Türkçede aynı grupta 6 zincir ve 1 doğru son satır vardı.

| İngilizce, son satırı doğru olan yanıtlar | SQL | VectorDB | Graph | Graph Embedding |
|---|---:|---:|---:|---:|
| 1–5 hop | 10/20 | 6/20 | 10/20 | 10/20 |
| 6–10 hop | 17/20 | 2/20 | 17/20 | 18/20 |
| 11–15 hop | 11/20 | 0/20 | 14/20 | 15/20 |
| Tümü | 38/60 | 8/60 | 41/60 | 43/60 |

İngilizce 240 denemede 27 yanıt tek satır kuralını da karşıladı. Önceki satırları yok sayınca 130 yanıt doğru oldu. Bu ek ölçüt açıklamaların doğruluğunu değerlendirmez. İki ölçüt aynı kayıtları ve cevap anahtarını gerektirir. CSV’de `*_per_last_line_success` toplam tokenların son satırı doğru olan yanıt sayısına bölümüdür.

**Türkçe aramada düğüm vektörleri uzun zincirleri bulmaya yardımcı oldu.** 11–15 hopta normal Graph 0/20, Graph Embedding 6/20 tam yol getirdi. Arama süresi ortalama 263 ms’den 326 ms’ye çıktı. Altı zincirin beşinde model yerine geçme sayısını yanlış verdi veya boş bıraktı. R11-3’te son satır doğruydu ancak model ek açıklama yazdı. Tüm yanıtı puanladığımızda bu grupta dört yöntem de 0/20 aldı.

| Türkçe, 60 soru | Tam yol | Doğru konum | Tam yanıt | Arama ms | Girdi / doğru | Çıktı / doğru |
|---|---:|---:|---:|---:|---:|---:|
| SQL | 5 | %52,3 | 2 | 21 | 53.032 | 7.916 |
| VectorDB | 3 | %43,8 | 2 | 175 | 49.280 | 6.482 |
| Graph | 10 | %72,7 | 7 | 179 | 15.167 | 1.710 |
| Graph Embedding | 20 | %80,2 | 9 | 215 | 12.342 | 1.064 |

**Ne zaman daha çok vektör sorgusu işe yaradı?** Sözcük araması ve bağlantı denetimini aynı tutup iki seçeneği ölçtük. İlkinde tüm ipuçları tek vektöre dönüştü. İkincisinde her ipucu için ayrı arama yaptık. 60 yerine 480 metin sorgusu, İngilizcede tam yol sayısını 42’den 54’e, Türkçede 7’den 11’e çıkardı. Türkçede 11–15 hop grubunda iki seçenek de sıfırda kaldı. İngilizcede aynı grupta başarı 11/20’den 17/20’ye çıktı, ortalama arama süresi 106 ms’den 350 ms’ye yükseldi. Katalog metinleri İngilizcedir. İki dilde aynı konu ipuçlarının eşleştirilmiş sürümlerini kullandık.

**Aday seçimi sonucu değiştirdi.** SQL’de FTS yerine Graph ile aynı metin vektörlerini kullanınca iki yöntem, her iki dilde de aynı yolları döndürdü. Benzer biçimde grafı FTS adaylarıyla çalıştırınca SQL ile aynı sonuçlar çıktı. Sonuçları yorumlarken hangi veritabanının kullanıldığıyla hangi belgelerin aday seçildiğini ayrı değerlendirin.

## Veri ve soru tasarımı

Önceki PDF deneyi dört makale içeriyordu. Bu kaynaklarla bağımsız 11–15 belgeli zincirler kurulamıyor. Exp9 için [RFC Editor dizininden](https://www.rfc-editor.org/rfc-index.xml) 9.884 yayın kaydı aldık. Kayıtlarda 2.175 güncelleme ve 1.548 yerine geçme bağı var. 3.956 belgenin en az bir bağlantısı var. Beş kaynak için ayrıca [IMAP](https://www.rfc-editor.org/rfc/rfc9051.pdf), [HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.pdf), [HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.pdf), [HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.pdf) ve [TCP](https://www.rfc-editor.org/rfc/rfc9293.pdf) PDF’lerini indirdik. Haklar kaynak belgelerde belirtilmiştir. Ham dosyalar depoya eklenmez.

- SQLite’ta yalnızca yayın kimliği ile XML kaydı ve dosya kimliği ile PDF baytları kalıcı veri şemasını oluşturur. Bellekteki bu tablolarda ek kenar, yol, soru veya cevap yoktur. Geçici FTS5 indeksi, Qdrant koleksiyonları, sayfa metadatası ve NetworkX grafı SQL’den okunan içerikten türetilir.
- 9.884 başlık ve özet kaydı ile 1.559 PDF pasajı toplam 11.443 metin vektörü oluşturur. PDF pasajları tek sayfada en fazla 155 kelimedir, 25 kelime örtüşür. PDF’siz kontrol aynı 9.884 yayını kapsar. 60 zincirin sekizi en az bir PDF’li yayına uğrar. PDF eklemek Türkçe Graph Embedding sonucunu 22’den 20’ye indirdi. Bu dar kapsamdan PDF’ler hakkında genel bir sonuç çıkarılamaz.
- Bir hop bir kanıt kaydıdır. 15 kayıt arasında 14 bağlantı vardır. 1–15 hopun her birinde dört soru var. Toplam 480 konumda 330 farklı yayın kullanılır. Zincirler bazı belgeleri paylaşır. Her iki uç arasındaki en kısa yolun tek olduğu tam graf üzerinde doğrulanır. Geçiş iki yönlüdür. Güncelleme ve yerine geçme alanları yönüyle birlikte korunur.
- [Seçim kodu](select_paths.py) kayıtları sabit tohumla seçer, aynı yol içinde yinelenen başlıkları eler, daha az kullanılmış belgeleri tercih eder. Beş PDF örneği özellikle dahil edilir. İpuçları yayın adı ve özeti kullanılarak modelle hazırlanmış ve dosyaya sabitlenmiştir. Arama yalnızca ipuçlarını görür. Belge kimlikleri, doğru yol ve etiket aramaya verilmez.
- Her ipucu bir adımı tarif eder. Soru sıralı yayın numaralarını ve kaç komşu çiftinin birbirinin yerine geçtiğini sorar. İpuçları sayısı derinliği belli eder. Bu kurguda sistem verilen konu zincirini eşler. Açık uçlu sorularda adımları kendisinin keşfetmesi ölçülmedi. Bazı ipuçları birden fazla sürüme uyabilir.

## Dört ana yöntem

| Yöntem | Aday seçimi | Bağlantı kullanımı |
|---|---|---|
| SQL | Her ipucu için SQLite FTS5 ve BM25 | Adayın ham XML kaydındaki bağlantıları sorgu sırasında okur |
| VectorDB | Her ipucu için çok dilli E5 ve Qdrant | Bağımsız en yakın belgeyi seçer |
| Graph | VectorDB ile aynı E5 adayları | NetworkX komşuluğuyla zinciri puanlar |
| Graph Embedding | Graph adaylarına ayrı bir Qdrant koleksiyonundan yapısal adaylar ekler | Aynı komşuluk kuralı ve son aday sınırı |

Metin modeli `intfloat/multilingual-e5-small`, 384 boyutludur. Her metin aramasında ilk 80 pasajdan en fazla 20 farklı belge seçilir. [Düğüm vektörleri](topology.py) yalnızca bağlantılardan üretilir. Sabit rastgele 256 boyutlu vektörler üzerinde 1, 2 ve 3 adımlık rastgele yürüyüş dağılımları hesaplanır. Başlangıç ve adım vektörleri ayrı ayrı normalize edilir. Ağırlıklar sırasıyla 0,5, 1, 0,5 ve 0,25’tir. Toplam yeniden normalize edilir. Bağlantısız düğümler yapısal aramaya katılmaz.

Bir konum için önceki ve sonraki ipuçlarının ilk üçer metin adayındaki kullanılabilir düğüm vektörleri, sıra numarasının tersiyle ağırlıklandırılır. Bu vektörle kosinüs araması yapılır. Aday yoksa metin sırası korunur. Tek hopta yapısal sorgu yoktur. Metin ve düğüm sıraları ağırlıklı karşılıklı sıra puanıyla birleştirilir. Sıfırdan başlayan sıra için payda 4 + sıra, yapısal ağırlık 0,6’dır. Son listede yine en fazla 20 belge bulunur.

SQL ve iki graf yöntemi bir sonraki belgeyi seçerken sıra puanına gerçek komşuluk için bir puan ekler. Her bitiş belgesi için en iyi önek tutulur. Boş veya kopuk adaylar kısmi sonuç üretebilir. [Arama kodu](retrieve.py) bütün yöntemlerde aynı soruları kullanır. Ek kontrollerde `sql_dense` ve `lex_graph` aday seçicileri değiştirir. `one_dense` ve `many_dense` FTS ve E5 sıralarını eşit ağırlıkla birleştirir. Birleştirilmiş en uzun sorgu 331 tokenla modelin 512 token sınırına sığdı.

## Ölçüm ve sınırlamalar

21 Aralık 2026 koşusunda 1.440 arama sonucu kaydedildi. İki dil, 60 soru, PDF’li sekiz ve PDF’siz dört yöntem birlikte 7.800 metin ve 1.872 düğüm vektörü sorgusu yaptı. Dört ana yöntemde PDF’li indeksin kayıtlı arama sonuçlarıyla [Türkçe](results/answers.jsonl) ve [İngilizce](results/answers_en.jsonl) için 240’ar bağımsız Claude Haiku 5.5 yanıtı alındı. Ek kontrol koşulları yalnız aramayı ölçer.

İngilizce tekrarında aynı soru kimlikleri, yayınlar, cevap anahtarı, yöntem sırası ve 2.048 token sınırı korundu. Modelin sistem talimatı, soru ve ipuçları İngilizceydi. Her dilin araması kendi adaylarını getirdi. Dolayısıyla dil karşılaştırması hem belge seçimini hem yanıt üretimini kapsar. İki dilin model istekleri farklı zamanlarda yapıldı.

- Tam yol, tüm yayın numaralarının doğru sırada gelmesidir. Konum doğruluğu, doğru konumların toplam konumlara oranıdır. Tam yanıt için tüm belgeler getirilmeli, model doğru sırayı ve sayıyı tek satırda vermelidir. İsteğe bağlı RFC öneki kabul edilir. CSV’de `last_line_pct` yalnız son satıra bakılan ek kontroldür. R06-2 SQL yanıtı token sınırına ulaştı ve başarısız sayıldı.
- Model getirilen yayınların başlığını, özetin ilk 260 karakterini ve getirilenler arasındaki yayıncı bağlantılarını görür. PDF’ler adayları etkiler. Ham PDF metni yanıt aşamasına gönderilmez. Model çağrısı için aynı kayıt biçimi dört yöntemde de kullanılır.
- Süreler ısınmış yerel indekslerde ölçüldü. Arama sorgu kodlamasını içerir. Toplam süre ayrı ölçülen arama ve model çağrısının toplamıdır. Yükleme, indeksleme ve soru hazırlama hariçtir. Model yanıtları paralel çalışabilir. Örneklem küçük ve tek koşudur. Süre farkları ağ ve yükten etkilenir.
- Tokenlar API’nin bildirdiği kullanımdır. `*_per_success` başarısızlar dahil toplamı doğru sayısına böler. `*_correct_only` yalnızca doğru yanıtların ortalamasıdır. Başarı yoksa iki değer de tanımsızdır. Vektör sorguları yerel çalışır. Soru üretimi ücretleri yanıt tablosuna dahil edilmez.

## Çalıştırma

Python 3.11+ ve FTS5 destekli SQLite kullanın. Depo kökünde çalıştırın. İlk üç komut yayımlanan çıktıları denetler. Arşiv kontrolü ve yeni aramalar, [manifest](manifest.json) ile doğrulanan kaynakları indirir. E5 ilk kullanımda indirilir. Yayıncı içeriği değişirse doğrulama durur. Aynı sürümün dosyalarını `.cache` dizininde saklayın.

```sh
python -m pip install -r experiments/exp9_dense/requirements.txt
python -m unittest discover -s experiments/exp9_dense
python lab.py exp9 report
python lab.py exp9 verify
python lab.py exp9 search
```

Yeni koşu varsayılan olarak `experiments/exp9_dense/runs` içine yazılır. Her `answer` komutu **240 ücretli API isteği** gönderir. Tek dil için yalnız ilgili komutu çalıştırın. İki dili karşılaştırmak için aynı arama dizininde ikisini de çalıştırın. Kök dizindeki `.env` içinde `ANTHROPIC_API_KEY` gerekir. Her tekrar için yeni bir `--directory` kullanın. Model çıktıları değişebilir.

```sh
python lab.py exp9 answer --lang en
python lab.py exp9 answer --lang tr
python lab.py exp9 report --directory experiments/exp9_dense/runs
```
