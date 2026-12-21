# Exp13 | Metin ve çağrı ağacı incelemesi

**Karar — Ücretli pilot ve ana karşılaştırma başlatılmadı.** Bu klasör bir çevrimdışı geliştirme incelemesi içerir.
SQL, Vector, Graph ve Graph Embedding için performans sonucu üretmez. Exp12'nin kayıtları ve eşikleri değişmedi.

## Görev

Örneğin bir müşteri tek alışveriş için iki kez ücret alındığını bildiriyor. Soru, geçmişte aynı çağrı
ağacına sahip ve yerel prosedürün önerdiği müdahalenin uygulandığı olayı soruyor.
Yanıtı desteklemek için bülten, prosedür ve geçmiş olay kimlikleri gerekiyor.

1. Şikâyeti farklı sözcüklerle anlatan bülteni bul.
2. Bültendeki izleme bulgusuna karşılık gelen alarmı prosedürlerde ara.
3. Önerilen ilk müdahaleyi geçmiş olayların çözüm metniyle eşleştir.
4. Adaylar arasından canlı isteğin çağrı ağacına uyan olayı belirle.

[Üretici](archive13.py) yalnızca ham bültenleri, prosedürleri, geçmiş olayları ve üst çağrı kimlikleriyle
iz kayıtlarını SQLite'a yazıyor. Bülten ile prosedür arasında yabancı anahtar yok.
Doğru yanıtlar, eş anlamlı ifade çiftleri ve ağaç sınıfları SQL'de yer almıyor.
[Denetim](inspect13.py) metin koleksiyonlarını ve grafı salt okunur SQLite'tan çıkarıyor.
Bunlar sentetik kurum kurallarıdır. Gerçek arızaların nedenlerine ilişkin çıkarım yapılamaz.

## Bilgi gereksinimi

- 12 metin zinciri ve 10 ağaç biçimi çaprazlandı. 120 vaka bağımsız gözlem sayılamaz.
- Sadece çözüm metniyle 10, sadece tam ağaç biçimiyle 12 aday kalıyor. Birlikte tek olay kalıyor.
- Her ağaç 26 çağrı içeriyor. Her vakada aynı müdahaleyi kullanan iki adayın katman genişlikleri ve katman başına derece dağılımları eşit.
- 4, 8, 12, 16 ve 20 değerleri kökten ilk ayırt edici uzaklığı gösterir. Hedef ve benzer aday o uzaklığın bir eksiğine kadar eş biçimli. Bunu ayrı bir NetworkX izomorfizm testi de doğruluyor. Bu değerler zorunlu sorgu veya akıl yürütme adımı sayılarını vermez.
- Bir yaprağın üst çağrısını değiştirmek 120 vakanın tamamında hedefi değiştirdi. Bülten veya prosedür çıktılarını diğer girdilerle değiştirmenin 2.640 olası etkisi de kontrol edildi. Bunlar aynı kayıtlar üzerinde hesaplanan karşı olgusal kontrollerdir.
- Yönlü Weisfeiler–Lehman (WL) kök renklerini 20 yarıçap boyunca birleştiren seyrek vektörler her vakada doğru 12 adayı eşit puanla getirdi. Bu ağaç ailesinde yöntem tam yapı eşleştirmesine çok yakın. İlk adayı seçmek sıralama yanlılığı yaratır. Sonuç başka graf ailelerine genellenemez.

## Metin incelemesi

İlk sürümde 36 ifade çifti karıştırılarak ayrı bir yapay zekâ ajanına anahtarsız eşleştirildi. 36 eşleşme doğruydu.
Beş ifadenin kapsamı sonradan daraltıldı. Son sürüm için insan değerlendirmesi yapılmadı.

[Çevrimdışı sonuçlar](review.json) her aşamada 12 farklı aday metin kullandı.
Aynı müdahalenin on kopyası tek metin olarak değerlendirildi. Eşitliklerde en kötü sıra alındı.

| Kontrol | Sözcük tabanlı TF-IDF | E5 |
|---|---:|---:|
| Şikâyetten bültene ilk aday doğru | 1/12 | 6/12 |
| Doğru bulgudan prosedüre ilk aday doğru | 2/12 | 8/12 |
| Doğru öneriden müdahale metnine ilk aday doğru | 1/12 | 7/12 |
| İlk aday izlenince üç eşleşme de doğru | 0/12 | 2/12 |
| Doğru yolun her aşaması ilk üç aday içinde | 0/12 | 5/12 |
| Ara belgeler atlanınca doğrudan doğru müdahale metni | 0/12 | 2/12 |

İlk üç aday kontrolü her aşamada doğru girdiyi varsayar. Modelin doğru adayı seçtiğini veya doğru olayı
bulduğunu göstermez. Doğrudan aramanın son satırda tuttuğu iki müdahale de tek başına kanıt sağlamaz.
TF-IDF bir sözcük eşleştirme kontrolüdür. SQL başarısını temsil etmez.

## Bağımsız incelemenin kararı

1. Exp12'nin 24 satırlık araç sınırında bültenler ve prosedürler birer sayfa, olaylar beş sayfa tutuyor. Tüm metinler yedi sayfada görülebilir. Anlam eşleştirmesi gerekiyor, ama vektör aramasını atlamak kolay.
2. Ölçeği artırmak için aynı kalıpları çoğaltmak yetmez. Ayrı kurum politikaları, farklı metinler ve yeni ağaç aileleri içeren bağımsız geliştirme ve test blokları gerekiyor. Ayrı bir test kümesi henüz üretilmedi.
3. Dört yöntemin ham verilere erişimi, eşit puanların yönetimi ve kanıt denetimi uygulanıp incelenmeli. Modelin gerçekten seçtiği aramalarla ilk kez gördüğü gerekli kayıtlar sayılmalı. Testten önce etki büyüklüğü, örneklem ve geçiş koşulları kaydedilmeli.
4. [Bütçe döngüsü](budget13.py) kalan bütçeyi gösterir, yinelenen kayıtları birleştirir ve son çağrıya pay ayırır. İncelemede çıkarılan kayıt kimliklerinin bu payı tüketebildiği görüldü. Düzeltme, baskı altında yalnız sayıyı gösterir ve günlükte kimlikleri korur. İki ağacın ve belgelerin sığması için bellek 64 kayda çıkarıldı. 12, 65 ve 500 satırlık sahte araç yanıtlarıyla düzeltme tekrar doğrulandı. Canlı API'nin token sayımı ve gecikmesi sınanmadı.

## Tekrar çalıştırma

Depo kökünde Python 3.11 veya üzeriyle çalıştırın. Birim testleri model indirmez.
Son komut yerel önbellekte `intfloat/multilingual-e5-small` modelinin
`614241f622f53c4eeff9890bdc4f31cfecc418b3` sürümünü gerektirir. API anahtarı kullanmaz.

```sh
python -m pip install -r experiments/exp13_discovery/requirements.txt
python -m unittest discover -s experiments/exp13_discovery
python lab.py exp13-review
```
