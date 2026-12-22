# Al ya da Bekle

Fiyat takibi ve **al / bekle** sinyali prototipi. Market, teknoloji, tekstil ve
ev ürünlerinin fiyatını günde bir kez kaydeder; bugünkü fiyatın gerçekten iyi
olup olmadığını ürün ürün söyler.

Fikir, Hindistan'daki bir "buy or wait" market fiyat takipçisinden esinlendi.
Kod, tasarım ve metinler özgündür; sinyal mantığı Türkiye'nin yüksek
enflasyonuna göre yeniden kuruldu.

## Çalıştırma

```bash
pip install -r requirements.txt

python -m albekle fetch    # bugünün fiyatlarını çek (~90 istek, ~3 dakika)
python -m albekle build    # site/data.json ve site/demo.json üret
python -m albekle serve    # http://127.0.0.1:8000

python -m pytest           # testler
```

Sinyal için fiyat geçmişi gerekir: `fetch` komutunu **her gün bir kez**
çalıştırmak gerekiyor. Geçmiş birikene kadar arayüzdeki "Demo geçmiş" düğmesi,
bugünün gerçek fiyatlarının arkasına sentetik (uydurma) 90 günlük bir geçmiş
koyarak sinyallerin nasıl görüneceğini gösterir. Demo verisi diske yazılmaz.

## Kaynaklar

| Kaynak | Ne okunuyor | Dikeyler |
|---|---|---|
| Migros Sanal Market | kategori listeleme servisi (JSON) | market, teknoloji, tekstil, ev |
| Şok Market | kategori sayfasına gömülü veri | market, teknoloji, tekstil, ev |
| LC Waikiki | kategori sayfasına gömülü veri, "son 30 günün en düşük fiyatı" dahil | tekstil |

İstemci kendini açıkça tanıtır, istekler arasında 1,5 saniye bekler ve
`robots.txt` ile yasaklanan arama sayfalarına girmez. Denenen diğer siteler
(CarrefourSA, A101, Vatan, Teknosa, MediaMarkt, DeFacto, Koton) otomatik
istekleri bot korumasıyla reddediyor; bu korumayı aşmaya çalışmıyoruz. Bu
yüzden teknoloji şimdilik Migros ve Şok'un elektronik reyonlarından ibaret.

İzlenen kategoriler `albekle/catalog.py` içinde; yeni kaynak eklemek için
`albekle/sources/` altına `fetch_category(session, spec)` sunan bir modül
yazıp `SOURCES` sözlüğüne eklemek yeterli.

## Sinyal

Kurallar `albekle/signals.py` içinde, sırayla uygulanır:

1. **Stokta yok**: ürün bugün satışta değil.
2. **Veri toplanıyor**: pencerede 7 günden az kayıt var. Mağaza son 30 günün
   en düşük fiyatını bildiriyorsa ve bugünkü fiyat onun %5 üstündeyse erken
   "Bekle" verilir. Erken "Al" verilmez: fiyatın ne kadar süredir orada
   olduğunu bilmiyoruz.
3. **Al**: fiyat pencerenin en düşüğüne %3 yakın *ve* olağan fiyatın
   (pencerenin ortancası) en az %5 altında.
4. **Zam**: fiyat son 90 günde hiç görülmemiş bir seviyeye çıkmış. Sinyal
   "Normal" olur ve not düşülür; zamdan sonra beklemek işe yaramaz.
5. **Bekle**: fiyat olağan seviyenin %5 üstünde, ya da ürün son 90 günde en az
   iki kez indirime girmiş, indirimler sık geliyor ve şu an indirimde değil.
6. **Normal**: hiçbiri.

Pencere markette 30, teknoloji ve tekstilde 60, ev ürünlerinde 45 gündür.
"Tüm zamanların en düşük fiyatı"na bilerek bakılmıyor: enflasyonda o fiyat
geri gelmez ve her şey "bekle" görünür.

## Veri

- `data/listings/<kaynak>.jsonl`: ürün adı, marka, bağlantı, görsel adresi.
- `data/prices/<gün>.csv`: o günün fiyatı, liste fiyatı, stok, kampanya.

Aynı ürün Migros ve Şok'ta varsa tek ürün olarak birleştirilir ve her gün en
ucuz kaynağın fiyatı esas alınır. Kaynaklar barkod vermediği için eşleştirme
ada göre ve temkinli yapılır (kelimeler ve miktar birebir aynı olmalı), bu
yüzden şimdilik az sayıda ürün eşleşiyor.

## Bilinen eksikler

- Her kategoriden yalnızca ilk birkaç sayfa okunuyor; listeden düşen ürünün
  geçmişinde boşluk oluşur.
- Fiyatlar kaynağın varsayılan teslimat bölgesine göredir. Kart ve sepet
  kampanyaları (Money, "sepette indirim") etiket olarak gösterilir, fiyata
  yansıtılmaz.
- Fiyat alarmı ve sepet karşılaştırması yok; takip listesi tarayıcıda saklanır.
- Yayına çıkmadan önce bakılması gerekenler: kaynak sitelerin kullanım
  şartları, ürün görsellerinin kaynak siteden doğrudan gösterilmesi, KVKK.
