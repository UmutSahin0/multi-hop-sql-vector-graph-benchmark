# Exp14 | Debian paket yolları

**Vector 60 soruda 54, SQL 46, Graph Embedding 41 ve Graph 40 doğru yanıt verdi.**
Bu koşuda hop arttıkça Graph'ın SQL'i geçtiğini gösteren bir örüntü yok. 16–20 aralığında
Graph Embedding ve SQL aynı sayıda soruyu doğru yanıtladı.

[İnteraktif raporu](main/dashboard.html) indirip tarayıcıda açın. Gruplar arasında geçiş yapabilir,
tek bir uzaklığı seçebilir ve aynı sorulardaki doğru ve yanlış cevapları karşılaştırabilirsiniz.

## Deney

[Plan](../PLAN.md) model çağrılarından önce sabitlendi. Claude Haiku 5.5, her soru ve araç seti için
ayrı oturumda iki uç paketi aradı. Adaylar arasından seçim yaptı, yolu sorguladı ve her adımı bir
kaynak alanıyla birlikte teslim etti. Birden fazla en kısa yol kabul edildi.
Tam puan için yanıtın, modelin gördüğü bir yolla ve ham katalogla eşleşmesi gerekti.

Ayrı [pilot](pilot/overall.csv) 16 oturumda 14 kanıtlı doğru yanıtla teknik geçiş koşullarını sağladı.
Pilotun 55 model yanıtı ana toplamlara dahil edilmedi. Ana koşuda 240 oturum ve 838 ayrı model yanıtı var.
Ana toplam 2.065.329 girdi ve 103.658 çıktı tokenı. Token sınırına takılan oturum yok.
Her grupta 15, her adım sayısında 3 soru var. Tek soru grubun yüzdesini 6,67 puan değiştiriyor.

## Doğruluk, süre ve token

Süre saniye, girdi ve çıktı soru başına ortalama token. Son iki sütun bütün denemelerin toplamını
doğru yanıt sayısına böler. Sayılar yuvarlandı. [Gruplar](main/groups.csv), [tek tek hop değerleri](main/by_hop.csv)
ve [genel ortalamalar](main/overall.csv) ayrıca SQL'e göre süre ve token oranlarını, yalnız başarılı
oturumların ortalamasını ve yerel arama süresini içerir.

| Hop | Yöntem | Doğru | Başarı | Sn | Girdi | Çıktı | Girdi / doğru | Çıktı / doğru |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1–5 | SQL | 12/15 | %80,00 | 7,64 | 10088 | 383 | 12610 | 478 |
| 1–5 | Vector | 13/15 | %86,67 | 3,39 | 7470 | 330 | 8619 | 381 |
| 1–5 | Graph | 12/15 | %80,00 | 3,34 | 8096 | 331 | 10120 | 413 |
| 1–5 | Graph Embedding | 12/15 | %80,00 | 3,39 | 8126 | 342 | 10158 | 427 |
| 6–10 | SQL | 11/15 | %73,33 | 7,55 | 9258 | 403 | 12625 | 549 |
| 6–10 | Vector | 12/15 | %80,00 | 3,47 | 7640 | 379 | 9550 | 473 |
| 6–10 | Graph | 11/15 | %73,33 | 4,05 | 9347 | 437 | 12746 | 596 |
| 6–10 | Graph Embedding | 11/15 | %73,33 | 3,83 | 9034 | 425 | 12319 | 579 |
| 11–15 | SQL | 12/15 | %80,00 | 7,29 | 8825 | 444 | 11031 | 555 |
| 11–15 | Vector | 15/15 | %100,00 | 3,57 | 7548 | 417 | 7548 | 417 |
| 11–15 | Graph | 7/15 | %46,67 | 4,18 | 10060 | 476 | 21556 | 1020 |
| 11–15 | Graph Embedding | 7/15 | %46,67 | 3,98 | 9195 | 469 | 19704 | 1005 |
| 16–20 | SQL | 11/15 | %73,33 | 9,45 | 10083 | 527 | 13749 | 719 |
| 16–20 | Vector | 14/15 | %93,33 | 4,19 | 7984 | 521 | 8554 | 558 |
| 16–20 | Graph | 10/15 | %66,67 | 3,62 | 7447 | 490 | 11170 | 735 |
| 16–20 | Graph Embedding | 11/15 | %73,33 | 3,90 | 7488 | 539 | 10210 | 735 |
| 1–20 | SQL | 46/60 | %76,67 | 7,98 | 9563 | 439 | 12474 | 573 |
| 1–20 | Vector | 54/60 | %90,00 | 3,66 | 7661 | 412 | 8512 | 457 |
| 1–20 | Graph | 40/60 | %66,67 | 3,80 | 8738 | 433 | 13106 | 650 |
| 1–20 | Graph Embedding | 41/60 | %68,33 | 3,78 | 8461 | 444 | 12382 | 649 |

## Farkın kaynağı

| Yöntem | İki uç da adaylarda | Doğru uçlarla yol gösterildi | Yanıtta iki uç doğru | Tam doğru |
|---|---:|---:|---:|---:|
| SQL | 50 | 49 | 48 | 46 |
| Vector | 58 | 58 | 55 | 54 |
| Graph | 46 | 46 | 42 | 40 |
| Graph Embedding | 46 | 46 | 43 | 41 |

- Vector ve SQL 42 soruda birlikte başarılı oldu. 12 soruyu yalnız Vector, 4 soruyu yalnız SQL doğru yanıtladı. İkisi de 2 soruda başarısız oldu.
- Graph ve Graph Embedding 39 soruda birlikte başarılı, 18 soruda birlikte başarısız oldu. Yalnız Graph'ın doğru yaptığı soru Qe0d82812, yalnız Graph Embedding'in doğru yaptığı sorular Q7d1cb77b ve Qb86e688c idi. 11–15 aralığında iki yöntem aynı 7 soruyu doğru yanıtladı.
- Model Vector kolunda toplam 130 E5 metin araması yaptı. Gruptan gruba soru başına ortalamalar 2,20, 2,33, 2,13 ve 2,00 oldu. Yol aramasında ayrıca kayıtlı vektörlerle 295.650 kosinüs karşılaştırması yapıldı. Bunlar yeni metin sorgusu sayılmadı.
- Aynı doğru uçlarla yapılan ayrı çevrimdışı kontrolde dört yöntem de 60 yolu buldu. Graph 173.872, Graph Embedding 174.434 düğümün komşularını okudu. Yapısal sıralama 24 soruda daha az, 30 soruda daha fazla düğüm inceletti. Altı soruda sayı eşitti. Bu kontrolün süreleri ve doğruları ana sonuçlara eklenmedi.

İki graf yönteminin ayrıştığı üç soruda da her iki yöntem doğru yolu modele gösterdi.
Q7d1cb77b'de Graph aynı turda iki teslim gönderdi. Qe0d82812'de Graph Embedding alan adlarına
açıklama ekledi. Qb86e688c'de Graph doğru yolu görmesine rağmen başka bir hedef paket seçti.
Ayrı bir yapay zekâ ajanı doğru sayılan yanıtlardaki 1.887 bağlantının alanlarını ham kayıtlarla doğruladı.

## Yorum sınırı

Dört uygulama da kesin genişlik öncelikli arama kullanıyor. Graph Embedding, aynı derinlikteki
adayları hedefin yapısal vektörüne benzerliklerine göre sıralıyor. İki uç biliniyorsa bu işlemin
en kısa mesafeyi değiştirmesi mümkün değil. Bir doğru yanıtlık fark embedding'in üstünlüğünü kanıtlamaz.
Vector kolunda da katman içi sıralama için metin vektörleri kullanıldı.

SQL ham SQLite kayıtlarında sözcük parçalarını aradı. Graph araçları düğüm metinlerinde TF-IDF,
Vector yerel NumPy indeksinde E5 kosinüs benzerliği kullandı. Ölçüm, bu uygulamalar ve kullanılan
arama ayarlarıyla sınırlı. Model sürelerine 8 eşzamanlı oturumun kaynak beklemeleri dahil.
SQL'in belge taramasıyla bellekte hazır indeksleri karşılaştırmak genel bir veritabanı hız testi değildir.

Bu veri seti yoğun, her adımda yeniden yapılan semantik aramayı izole etmiyor. Uç paketler
işlevlerinden tanınıyor, aradaki yol açık bağlantılarla bulunuyor. 54 soruda en kısa yol için
isteğe bağlı Suggests bağlantısı gerekiyor. Uzaklık gruplarında konular farklı ve ara paketler ortak.
Bu nedenle yüzdeler bu geliştirme setini betimliyor. Yeni bir soru kümesine genellenmemeli.

## Doğrulama

[Oturum ölçümleri](main/sessions.csv) ve [yanıtlar ile gösterilen yollar](main/answers.json)
ham API günlüklerinden ayrı tutuluyor. Her iki koşunun toplam 893 tekil yanıtı özel günlüklerle
karşılaştırıldı. Paylaşılan dosyalardan puanları ve özetleri yeniden hesaplamak için Exp14 dizininde
ham katalog hazırken `python replay14.py` çalıştırın. `python view14.py` HTML raporunu yeniler.
Bu iki komut model çağrısı yapmaz.

Yeni bir çalışmada önce `python check14.py` ile indeks ve yol kontrolü yapılır.
`python run14.py pilot --paid` ve geçiş sağlanırsa `python run14.py main --paid` ücretli çağrı yapar.
`python report14.py pilot`, `python report14.py main` ve `python verify14.py` yerel günlükleri gerektirir.
Kayıtlı protokol özeti `5698bb2010d7507ae5627578b2e9fcbac442a75bb8cfd81377008e4dfe5a0ab5`.

### Yayın sürümü

Yukarıdaki protokol özeti ölçüm yapılan kaynak sürümüne aittir. Paylaşımda API anahtarını
okuyan dosya yolu, depo dışına çıkmayacak biçimde düzeltildi ve çevrimdışı kontrol kodunun
yazım biçimi düzenlendi. Bu nedenle yeni bir koşunun kaynak özeti farklı olur. Sorular, deney
ayarları, puanlama, kayıtlı yanıtlar ve ölçümler korunmuştur. İncelemeyi ayrı bir yapay zekâ
ajanı yürüttü. Çalışma akademik hakem değerlendirmesinden geçmedi.
