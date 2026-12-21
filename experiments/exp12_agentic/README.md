# Exp12 | Bağımsız sorgu stratejileri

**Ana deney başlatılmadı.** [Önceden yazılan planın](PLAN.md) dört geçiş koşulu sağlanmadı.
Yalnızca iki geliştirme bloğundaki sekiz soru denendi. 480 soruluk test verisi oluşturulmadı.
Ayrı bir yapay zekâ ajanı, kayıtları inceleyerek pilotun durdurma ölçütlerini doğruladı.

## Neyi sınadık?

Exp11'de dört yöntem 16–20 hop aralığında aynı sayıda doğru yanıt verdi.
Burada model her soru ve yöntem için ayrı bir Anthropic oturumunda sorgularını seçebiliyor,
önceki kayıtlara dönebiliyor ve yeniden arayabiliyor. Oturumlar yanıt paylaşmıyor.
Aynı sentetik ERP görevinde zincir uzunluğu (10 veya 20) ve iki girdili üretim emri sayısı
(0 veya 3) ayrı ayrı değişiyor. Her birleşim için iki geliştirme sorusu var.

SQLite ham işletme kayıtlarını tutuyor. Vektörler, metadata ve graf bu kayıtlardan türetiliyor.
SQL salt okunur sorgularla işlem yapıyor. Vector kolu metadata ve E5 kosinüs araması kullanabiliyor.
Graph düğümleri ve komşuları okuyabiliyor. Graph Embedding ayrıca yapısal benzerlikle düğüm arayabiliyor.
Modelin elinde bir araç bulunması o aracı kullandığı anlamına gelmiyor.

Tam başarı için doğru tedarikçi ve tutarla birlikte servis ziyareti, girdi seçimleri, kategori,
miktar, fiyat, oran, tavan ve getirilen kaynak kayıtları denetleniyor. Bu sayede hatalı
girdilerle aynı tavana ulaşan hesaplamalar tam puan alamıyor.

## Geliştirme pilotu

| Yöntem | Oturum | İşlenen veri sorgusu | Gerekli kayıtların tümü döndü | Bütçe içinde yanıt teslimi |
|---|---:|---:|---:|---:|
| SQL | 8 | 185 | 5 | 0 |
| Vector | 8 | 219 | 4 | 0 |
| Graph | 8 | 153 | 5 | 0 |
| Graph Embedding | 8 | 156 | 6 | 0 |

Claude Haiku 5.5 için 599 ayrı API yanıtında 6.155.625 girdi ve 74.792 çıktı tokenı kaydedildi.
Girdi hesabı her turda yeniden gönderilen geçmişi ve sınırı aşan son çağrıyı da içeriyor.
31 oturum 180.000 birikimli girdi tokenını aştı. Bir SQL oturumu vazgeçti.
Tek teslim girişimi SQL'de 180.820 tokena ulaşılan turda geldi ve plan gereği kabul edilmedi.
Başarı başına token maliyeti sıfır başarılı yanıt nedeniyle tanımsız.

20 oturumda bütün gerekli kayıtlar dönmüş ve sonrasında en az üç model çağrısı yapılmıştı.
Kayıtların dönmesi modelin bunları doğru yorumladığını göstermiyor. Ajan tur ve sorgu
sınırlarına yaklaşırken son yanıtı istiyor, fakat birikimli girdi için yanıt payı ayırmıyor.

- 20 hop ve üç dallanma içeren iki soruda SQL ve Graph için ayrı ayrı en az birer tam başarı gerekiyordu. İkisi de sağlanmadı.
- Aynı iki sorunun her birinde en az iki farklı E5 aramasının yeni bir gerekli kayıt getirmesi gerekiyordu. Bu sorularda sırasıyla iki ve sıfır arama işlendi. Sekiz sorunun genelinde 21 E5 aramasının 17'si kayıt döndürdü. İkisi zaten görülen gerekli kayıtları getirdi. Hiçbiri yeni bir gerekli kayıt eklemedi.
- Yapısal aramanın en az iki ayrı soruda yeni gerekli kayıt getirmesi gerekiyordu. Dört aramanın üçü kayıt döndürdü. Hiçbiri gerekli kayıt getirmedi.

Bu sonuçlarla yöntemleri sıralamak veya embedding'in faydasız olduğunu söylemek mümkün değil.
Sonraki tasarımda model kalan bütçeyi görmeli, geçmiş kısaltılmalı ve son yanıt için pay ayrılmalı.
Kimlik takibinin tek başına yeterli olmadığı metin ve yapı arama görevleri ayrı geliştirme vakalarında sınanmalı.
Yeni koşullar yeni bir plan ve bağımsız inceleme gerektiriyor.

## Denetim

- [Oturumlar](review/pilot.csv) süreleri milisaniye cinsinden, tokenları ve kanıt kapsamını verir. `covered` gerekli kayıtların döndüğünü, `strict` tam başarıyı gösterir. Teslim olmayan satırlarda `reason` boş yanıtın denetim sonucudur.
- [Turlar](review/turns.csv) talep edilen araçları ve işlenen sonuç sayısını ayırır. Bütçe aşımındaki son talep işlenmez.
- [Güç senaryoları](review/precision.csv) 120 blok için varsayımsal değerlerdir. Pilot istatistiksel gücü doğrulamaz.

Depo kökünden aşağıdaki komutlarla yerel testleri çalıştırabilirsiniz.

```sh
python -m pip install -r experiments/exp12_agentic/requirements.txt
python -m unittest discover -s experiments/exp12_agentic
python lab.py exp12 --help
```

Ham API günlükleri ve yerel çalışma dizinleri paylaşım paketine dahil edilmedi.
`gate` komutu yerel pilot günlüklerini gerektirir. Bu pilotta beklenen çıkış kodu 1'dir.
`pilot` ücretli API çağrıları yapar. Önceden belirlenen eşikler karşılanmadığı için ana deney çalıştırılmadı.
