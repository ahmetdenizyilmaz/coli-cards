# AnkiWeb’den Coli’ye

Dört sınav destesini aşağıdaki bağlantılardan indirebilirsin. **Telefonda** indirdiğin `.apkg` dosyasını Coli’de **Desteler → + → Dosyalardan içe aktar** ile açabilirsin. Kartları Coli biçimine dönüştürmek istersen bilgisayarda [coli_aktar.py dosyasını indir](https://raw.githubusercontent.com/ahmetdenizyilmaz/coli-cards/main/tools/anki/coli_aktar.py).

| Yayıncının sayfası | Özgün kart | Standart dönüşüm | Denetlenmemiş notlarla |
| --- | ---: | ---: | ---: |
| [YKS · TYT ve AYT Sayısal](https://ankiweb.net/shared/info/412262718) | 2.793 | 2.772 | 2.793 |
| [AYT Sosyal Altın Deste](https://ankiweb.net/shared/info/1086263185) | 1.086 | 1.052 | 1.069 |
| [YDS ve YÖKDİL · 1–1000](https://ankiweb.net/shared/info/1490081224) | 1.000 | 945 | 997 |
| [YDS ve YÖKDİL · 1001–2000](https://ankiweb.net/shared/info/1718428724) | 1.000 | 779 | 996 |
| **Toplam** | **5.879** | **5.548** | **5.855** |

## Bilgisayarda dönüştürme

1. [Python 3.11 veya daha yeni bir sürüm](https://www.python.org/downloads/) kurulu olmalı. Ek paket gerekmez. Dönüştürücüyü ve istediğin `.apkg` dosyalarını indir.
2. Windows’ta `coli_aktar.py` dosyasını Python ile aç. Açılan pencerede bir veya daha fazla deste seç. Komut satırını tercih edersen dosyaların bulunduğu klasörde aşağıdaki komutu çalıştır.
3. Kaynak dosyanın yanındaki **Coli** klasöründe oluşturulan `.flashpack` dosyasını telefonuna gönder. Coli’de **Desteler → + → Dosyalardan içe aktar** seçeneğini kullan.

```powershell
py -3 coli_aktar.py
```

macOS veya Linux’ta `python3 coli_aktar.py` kullan. Dosya penceresi için Tk gerekir. Tk olmadan da dosya yollarını komut satırına ekleyebilirsin. Aşağıdaki dosya adlarını kendi dosyalarının adlarıyla değiştir.

```powershell
py -3 coli_aktar.py "birinci.apkg" "ikinci.apkg" --output "Destelerim"
```

## Kart sayılarını nasıl okumalıyım?

- İki yüzü de aynı olan tekrarlar birleştirilir. Ters yönlü kartlar, boşluk doldurmalar ve farklı hedefleri kapatan görsel maskeler ayrı tutulur.
- Standart dönüşüm, yanıt alanı boş 241 İngilizce notunu ve ayrıca inceleme gerektiren 68 kaynak kartını dışarıda bırakır. Özgün dosyalarda değişiklik yapılmaz. Bu filtre tüm bilgilerin doğruluğunu garanti etmez.
- Tüm kaynak notlarını denemek için `--include-unchecked` ekle. Ön yüze yazılmış açıklamaların ayrılması otomatik yapılır. Özellikle bu seçenekte eksik, hatalı veya uygunsuz ifade içeren kartlarla karşılaşabilirsin.
- Dönüştürücü kartlarla kullandıkları yerel görselleri aktarır. Tekrar geçmişini, kişisel çalışma zamanlarını veya kaynak şablonlardaki kodu taşımaz. Hazır bir desteyi yeniden içe aktarıyorsan Coli aynı deste kimliğini tanıyabilir.

## Dosya güvenliği ve sürümler

Araç yalnızca yukarıdaki dört destenin sınanan sürümlerini tanır. `--list` ile desteklenen dosyaların SHA-256 özetlerini görebilirsin. Yeni bir sürüm indirdiysen ve özet değişmişse özgün dosyayı Coli’ye doğrudan aktarabilirsin. Aynı adlı bir çıktı varsa başka bir klasör seç veya yenilemek istediğinde `--replace` ekle.

Dönüşüm çevrimdışı çalışır. [AnkiWeb’in paylaşım koşulları](https://ankiweb.net/account/terms) uyarınca desteler kişisel çalışma içindir. Bu dizinde yalnızca araç, testleri ve özgün indirme bağlantıları bulunur.
