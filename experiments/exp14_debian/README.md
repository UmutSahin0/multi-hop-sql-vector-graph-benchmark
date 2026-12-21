# Exp14 | Debian paket arşivi

**60 İngilizce geliştirme sorusu hazır.** Her uzaklık için 3 soru var. [Etiketli soru tablosu](evaluation.md) cevapları içerir.
Sorgu tarafına yalnızca [görev tanımını](TASK.md), [soruları](questions.json) ve ilgili veri araçlarını verin.
Anahtar, değerlendirme tablosu ve örnek yollar puanlayıcıda kalır.
[Sonuç raporu](results/REPORT.md) dört yöntem için 240 bağımsız oturumu karşılaştırır.
[Etkileşimli tabloyu](results/main/dashboard.html) indirdikten sonra tarayıcıda açabilirsiniz.

## Ham veri ve kapsam

[Debian Bookworm main amd64](https://deb.debian.org/debian/dists/bookworm/main/binary-amd64/) paket kataloğunun ve
[İngilizce açıklamaların](https://deb.debian.org/debian/dists/bookworm/main/i18n/) SHA-256 değerleri
[anlık görüntüde](snapshot.json) sabit. Yerel SQLite veritabanında yalnızca packages ve translations tabloları var.
İkisi de kaynak paragraflarını ve bu paragraflardan ayrıştırılmış alanları içeriyor. Graf ve vektörler bu iki tablodan üretildi.
Kaynak arşivleri, veritabanı ve türetilen indeksler herkese açık kod paketinin dışında tutuluyor.

- 63.440 sürüm kaydı ve 63.436 farklı paket adı var. 61.089 İngilizce açıklama birbirinden farklı.
- Her satırda bir paket adı ve sayfada 24 satır varsayımıyla tüm adları görmek 2.644 sayfa tutuyor.
  SQL filtreleri ve toplulaştırma bu sayıyı azaltabilir. Bu hesap gerçek sorgu sayısını öngörmez.
- E5 küçük çok dilli modelle 64.185 metin parçası vektörleştirildi. 384 tokenı aşan açıklamalar bölündü.
  Düz NumPy dizisi ve metadata dosyası tam kosinüs aramasına uygun. Ayrı bir veritabanı sunucusu kurulmadı.
- Yapı vektörleri, yönlü giriş ve çıkış derecelerini logaritmik aralıklara ayırıp her iki yönde beşer adım boyunca komşulara dağıtıyor. Metin ve cevap anahtarı kullanılmıyor.

| Dahil edilen kaynak alanları | Yönlü kenar | En büyük güçlü bağlı bileşen | En uzun sonlu kısa yol | Tam 20 adım uzaklıkta sıralı çift |
|---|---:|---:|---:|---:|
| Depends ve Pre-Depends | 247.686 | 7 | 16 | 0 |
| Öncekilere ek Recommends | 276.403 | 243 | 21 | 44 |
| Öncekilere ek Suggests | 299.188 | 6.578 | 35 | 4.725.820 |

Her adım açıkça adı geçen bir pakete doğru gider. Alternatifler ayrı adaylardır. Sürüm koşulları ve mimari
niteleyicileri çözülmez. Aynı isim altındaki sürümler birleştirilir. Sanal sağlayıcı eklenmez.
Bu yaklaşım [Debian alanlarının](https://www.debian.org/doc/debian-policy/ch-relationships.html)
metinde belirttiği bağlantıları inceler. Gerçek bir kurulumun çözümlenmiş bağımlılıklarını vermez.

## Soru ve kontrol sınırları

60 soru da tablonun son satırını kullanır. Başlangıç ve hedef paketler işlevleriyle tarif edilir.
Ara paket adı ya da yol uzunluğu verilmez. İki açıklamayı bulmak ile aradaki yolu çıkarmak ayrı görevlerdir.
Arşiv kapsamlı olsa da her soruda yalnızca iki uç tarif edilir. Yoğun vektör araması yapıldığını savunmak için
gerçek araç çağrılarını ölçmek gerekir. Tek bir eşsiz sözcükle bulunabilecek tarifler olabilir.

- 120 farklı uç paket kullanıldı. Her mesafe yönlü BFS ve Dijkstra ile doğrulandı.
- 37 soruda birden çok en kısa yol var. [Puanlayıcı](audit14.py) her adımı kaynaktaki alanla desteklenen tüm eşit uzunluktaki en kısa yolları kabul eder.
- 54 soruda, 16–20 aralığındaki 15 sorunun tamamı dahil, en kısa mesafe için Suggests gerekiyor.
- İlk taslakta beş ara paket uzun soruların 10'unda zorunluydu. Sekiz soru gerçek alternatif çiftlerle değiştirildi.
  Son sürümde herhangi bir ara paket uzun soruların en fazla 3'ünde her en kısa yol için zorunlu.
  Tüm 60 soruda debconf 24, libc6 20 defa zorunlu. Sorular istatistiksel olarak bağımsız kabul edilmemeli.
- Seçim, konu ve yol çeşitliliğine göre yapıldı. Sorular bir kurumun günlük destek taleplerini temsil eden rastgele örnekler değildir.
  Geliştirme sorularını görmüş bir model ya da araştırmacı için bunlar kör test yerine geçmez.
- [Denetim sonuçları](review.json) ve [veri sürümü](revision.json) paylaşım paketinde. Sürüm soru, anahtar ve kaynak özetlerinin standartlaştırılmış JSON karmalarını içerir.

## Yeniden üretim

Bu dizinde Python 3.11 veya üzeriyle çalıştırın. İndirme komutu paketleri kurmaz. Yalnızca iki katalog indirir.
Aynı anlık görüntü aynadan kalkarsa yeni verinin eski cevap anahtarıyla kullanılmasını engellemek için durur.

```sh
python -m pip install -r requirements.txt
python download14.py
python corpus14.py
python -c "from huggingface_hub import snapshot_download; from embed14 import MODEL, REV; snapshot_download(MODEL, revision=REV, allow_patterns=['*.json','*.safetensors','*.model','pytorch_model.bin'])"
python embed14.py
python -m unittest discover
python audit14.py
python bundle14.py
```

Model yerel önbellekteyse snapshot_download adımını atlayın. Model sürümü ve parça sınırı [vektörleştirme kodunda](embed14.py) sabit.
Tüm uzaklık sayımını tekrarlamak için `python audit14.py --census` kullanılabilir.
Denetimin ürettiği .cache/witnesses.json dosyasında her soru için bir örnek yol bulunur.
Yerel .cache/exp14-data.zip dosyasında yalnızca ham katalog, indeksler, kaynak özeti, sorular, görev metni ve sağlama toplamları yer alır.
