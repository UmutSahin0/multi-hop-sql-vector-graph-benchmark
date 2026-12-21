# Exp11 · Ölçüm koşulları

[Sonuçlar](results/report.md) · [Ham veriden üretim](README.md) · [Özet CSV](results/metrics.csv) · [1.920 deneme](results/observations.csv)

## Bulgular

Test kümesindeki 480 soruda Graph Embedding 142 doğru yanıt verdi. SQL, VectorDB ve Graph 139’ar doğru yanıt verdi. SQL ile doğrudan karşılaştırmada 26 soruyu yalnız Graph Embedding, 23 soruyu yalnız SQL bildi. Üç soruluk fark kalıcı bir üstünlük göstermiyor. Hem sonucun hem izlenen yolun doğruluğu arandığında SQL 112, Graph Embedding 110, diğer yöntemler 105 soruyu geçti.

16–20 hopta her yöntem 120 sorunun 16’sını doğru yanıtladı. Bunların 10’unda cevap ve izlenen yol birlikte doğruydu. Aynı grupta üretim kaydında iki girdi arasında seçim gerektiren 80 vaka var. İki aday tutulduğunda bu 80 sorunun yalnız birinde SQL gerekli kayıtların hepsini getirdi. Diğer üç yöntem hiçbirinde tam kanıt getiremedi. Bu alt grupta her yöntem beş doğru sonuç döndürdü ancak hiçbiri doğru sonuca eksiksiz bir yol gösteremedi. Birden fazla üretim hattı aynı kayda ulaşabilir. Sonucun doğru olması yöntemin izini doğrulamaz.

Her seviyede aday sınırını 16’ya yükselttiğimiz kontrol aramasında tüm yöntemler tüm gerekli kayıtları getirdi. 16–20 hopta ortalama kayıt sayısı 37’den 150,1’e yükseldi. Bu genişlikte model çalıştırılmadı. Daha çok kayıt getirmek nihai cevap başarısını garanti etmez.

## Arama düzeni

- 120 geliştirme sorusu puanlanmadı. Her hopta 24 test sorusu var. Her arama yalnız soru metnini alır. Çalıştırıcı soru kimliğini eşleştirme ve küme seçimi için kullanır. Doğru yol, ara adımlar, cevap ve hop etiketleri aramaya veya modele verilmez.
- Dört yöntem de aynı sınırlı iş akışını kullanır. Soru metninden vaka kodu ve istenen bilgi türü ayrıştırılır. Bilinen ERP şemasında talepten ilgili servis ziyaretlerine, oradan sevkiyat ve malzeme kayıtlarına gidilir. İstenen alanın bulunduğu kayıt türüne ulaşılınca durulur. En çok 24 geçişe izin verilir. Bu deney serbest SQL üretimini veya şemayı sıfırdan keşfetmeyi ölçmez.
- Her derinlikte en yüksek birikimli puana sahip iki farklı kayıt tutulur. Rakip ziyaretler gerçek şikâyet metniyle karşılaştırılır. İki besleyici bulunan üretim emirlerinde aynı vardiya notu iki genel varsayımla karşılaştırılır. Her besleyicinin hatalı girdi olabileceği ayrı ayrı sınanır. Bu ifadeler bütün sorularda aynıdır. Tek girdi için anlamsal sıralama yapılmaz. İki seçeneğin yüksek puanlı olanı bir puan alır. Eşitlikte ikisi de sıfır alır. Aynı hedefin en yüksek puanı korunur. Eşitlikler kayıt koduna göre çözülür.
- SQL salt okunur SQLite kayıtlarını, geçici FTS5/BM25 aramasını ve PDF’den çıkarılan metni kullanır. İlişki tablosu eklenmez. Basit kelime eşleştirmesi, bir besleyiciyi aklayan cümleleri yanlış değerlendirebilir.
- VectorDB, Qdrant’ın yerel bellek sürümünü kullanır. Servis ve tüketim bilgileri ham SQL’den gelen metadatadır. Yapısal satırlar kimlikle okunur. Adaylar önce gerçek kayıt bağlantılarıyla sınırlanır. Qdrant’tan alınan aday vektörleri üzerinde tam kosinüs benzerliği hesaplanır. Vektör karşılaştırmaları tüm koleksiyonda bağımsız en yakın komşu aramaları değildir.
- Graph aynı ilişkileri NetworkX üzerinden izler ve aynı E5 puanlarını kullanır. Bu yüzden VectorDB ile 480 sorunun tamamında aynı model girdisini üretti. Graph Embedding ayrıca mevcut düğüm ile aday düğümlerin yapısal vektörlerini karşılaştırır. Yüksek sıradaki adaya 0,6 puan eklenir. Bu, metin ve yapı puanlarının tek bir ağırlıkta denenmesidir. Düğüm benzerliği arızanın hangi makaradan geldiğini tek başına belirleyemez.
- Tüm karşılaştırmalarda adayı elemek kalıcıdır. Modelin sonradan yeni arama yapma hakkı yoktur. Bu sınır uzun ve dallanan sorularda performansı çok etkiledi. Bir, dört, sekiz ve on altı adaylı ek denemeler yalnızca erişim kapsamını ölçer. Tekrar kullanılan puanlar süre karşılaştırmasına dahil edilmedi.

## Model, maliyet ve puanlama

Claude Haiku 5.5 için tek bir yapılandırılmış yanıt istendi. Düşünme kapalıydı, çıktı sınırı 768 token, istek zaman aşımı 90 saniyeydi. Model ilgili ziyaret ve besleyici seçimlerini bildirir. Tazminat sorularında tedarikçiyi, ağırlığı, birim fiyatı, oranı ve üst sınırı model seçer. Ortak hesaplayıcı modelin seçtiği değerleri işleyerek yarım senti yukarı yuvarlar. Cevap anahtarından değer almaz. Metinlerde harf büyüklüğü ve boşluk, parada eşdeğer gösterimler, sevk yeri sorularında tek bir açık depo adı kabul edilir. Yol, modelin ziyaret ve besleyici seçimlerinden yeniden kurulur. Tek girişli bağlantılar doğrudan izlenir.

Aynı model, talimat, soru ve sıralı kayıtlar aynı çağrıyı paylaşır. 1.920 arama için 921 farklı model girdisi oluştu. Ana koşuda tüm istekler yapılandırılmış yanıt döndürdü. İlk beş serbest biçimli deneme, biçim değişince puanlamanın dışında bırakıldı. Bu beş ek API çağrısı 22.711 girdi ve 2.006 çıktı tokenı kullandı. Yapılandırılmış koşunun ilk beş isteği ana sonuçlara dahildir.

Arama süresi canlı veri okuma, soru kodlama ve karşılaştırmaları içerir. Hazır indekslerin yüklenmesi, PDF çıkarımı, sabit sorguların kodlanması ve kurulum hariçtir. Toplam süre arama ve model çağrısının toplamıdır. Paralel ağ istekleri, yerel makine yükü ve aynı girdiyi paylaşan yöntemler nedeniyle küçük süre farkları güvenilir bir hız sıralaması vermez. Girdi ve çıktı tokenları API ölçümüdür. Yerel E5 işlemleri LLM tokenlarına eklenmez.

CSV’de `all` genel, `band` beşli grup, `hop` tek derinlik, `semantic` metin kararı sayısı, `joint` hop/karar çiftidir. `*_per_success` bütün denemelerin maliyetini doğru sayısına böler. `*_correct_only` yalnız başarılı denemelerin ortalamasıdır. `*_vs_sql` aynı gruptaki SQL değerine orandır. Tanımsız oranlar boştur.

## Tekrar çalıştırma

Depo kökünde aşağıdaki komutlar çevrimdışıdır. Model veya veri üretimi gerekmez.

```sh
python lab.py exp11-bench replay
python -m unittest discover -s experiments/exp11_erp
```

Yeni koşu için önce [veri setini oluşturun](README.md). `answer` ücretli API çağrıları yapar. `ANTHROPIC_API_KEY` ortam değişkeninde veya depo kökündeki yerel .env dosyasında bulunmalıdır. Aynı klasörde yeniden çalıştırılan yanıt komutu daha önce tamamlanan girdileri atlar. Yeni koşu için tüm komutlara aynı boş `--output` dizinini verin.

```sh
python lab.py exp11-bench search
python lab.py exp11-bench widths
python lab.py exp11-bench answer --workers 12
python lab.py exp11-bench report
```

Arşiv dosyası sorular, referanslar, metinler, model yanıtları ve kontrolleri içerir. Yalnız puanlama ve inceleme amacıyla kullanılmalı, arama indekslerine eklenmemelidir.
