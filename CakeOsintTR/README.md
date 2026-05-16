# CakeOsint TR

CakeOsint, Maigret tabanli yerel/kisisel kullanim icin hazirlanmis bir OSINT istemcisidir. Terminal baslaticisi, kullanici adi ve isim-soyisim varyantlari, oyun platformu kontrolleri, e-posta/telefon/domain/IP modulleri ve mavi HTML raporu icerir.

Yalnizca sana ait olan veya arastirma iznin bulunan hesaplar, domainler, gorseller, IP adresleri ve varliklar uzerinde kullan.

## Hizli Baslangic

```bat
install.bat
CakeOsint.bat
```

Gereksinim: Windows uzerinde Python 3.10+ kurulu olmali. Windows "Python bulunamadi" derse https://www.python.org/downloads/ uzerinden Python kur ve kurulumda `Add python.exe to PATH` secenegini isaretle.

Manuel kurulum:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe cakeos.py
```

Rapor su dosyaya uretilir:

```text
CakeOsint.html
```

## Ozellikler

- Kullanici adi ve isim-soyisim OSINT'i, kucuk/buyuk harf varyantlariyla.
- Sosyal medya, gelistirici/topluluk, oyun ve diger platform kategorileri.
- Steam, Xbox baglantili sayfalar, Fortnite tracker'lari, Roblox, Chess.com, Lichess, NameMC ve benzeri oyun platformu kontrolleri.
- IMINT/GEOINT temelleri: EXIF, GPS, ters cografi kodlama varsa adres, hash ve gorsel parmak izi degerleri.
- Iletisim OSINT'i: e-posta DNS/MX/SPF/DMARC/Gravatar ve telefon format ipuclari.
- Network/domain OSINT'i: DNS, TLS, sertifika seffafligi ve URLScan.
- Subfinder, httpx, nuclei ve Amass akislarindan esinlenen pasif/guvenli siber kartlar.
- Katlanabilir kategorilere sahip tek mavi HTML rapor.

## Credit

CakeOsint, asagidaki projelerden ilham alan ve Maigret uzerine yerel gelistirmeler iceren bir istemcidir:

- Maigret: https://github.com/soxoj/maigret
- theHarvester: https://github.com/laramies/theHarvester
- SpiderFoot: https://github.com/smicallef/spiderfoot
- ProjectDiscovery nuclei: https://github.com/projectdiscovery/nuclei
- ProjectDiscovery subfinder: https://github.com/projectdiscovery/subfinder
- ProjectDiscovery httpx: https://github.com/projectdiscovery/httpx
- OWASP Amass: https://github.com/owasp-amass/amass

Paket, upstream Maigret lisansini korur. Ayrintilar icin `LICENSE` dosyasini ve upstream projelerin lisanslarini kontrol et.

## Guvenlik Notlari

- Istemci yerel calisir ve raporlari bulundugu klasore yazar.
- Dahil edilen kontroller herkese acik/pasif OSINT ve dusuk etkili inceleme icin tasarlanmistir.
- Ucuncu taraf hedeflere izinsiz tarama yapma.
- Kisisel veri iceren olusturulmus raporlari yayinlamadan once sil.
