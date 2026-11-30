# Accounts — işlevler ve arayüz teslim notları

Bu rehber güncel `accounts` uygulaması içindir. Kök dizindeki eski ZIP kurulum
notlarının aksine, projede ders, not ve çıktı ekranları ile migration dosyaları
zaten bulunmaktadır. Mevcut veritabanını silmeyin veya migration dosyalarını
baştan üretmeyin.

## Kurulum ve doğrulama

Repo kökünde, bağımlılıkları yüklediğiniz Python ortamında:

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py test
python manage.py createsuperuser
python manage.py runserver
```

`createsuperuser` yalnızca ilk yöneticiye ihtiyaç varsa çalıştırılır.
Bu değişiklik ek paket veya yeni migration gerektirmez. PostgreSQL ortam
ayarları `config/settings.py` içinde, PostgreSQL test işi `.github/workflows/ci.yml`
içindedir. SQLite ile çalıştırıldığında eşzamanlı satır kilitleme testi atlanır;
PostgreSQL üzerinde ayrıca çalışır.

## Roller ve sınırlar

| İşlem | Süper kullanıcı | Admin + staff | Bölüm başkanı | Eğitmen / öğrenci |
|---|---|---|---|---|
| Kullanıcı listesi / CSV | Tümü | Tümü | Kendi bölümünün öğrenci ve eğitmenleri | Yok |
| Hesap açma / düzenleme / pasifleştirme | Diğer hesaplar | Diğer yönetici olmayan hesaplar | Yok | Yok |
| Admin rolü atama | Var | Yok | Yok | Yok |
| İşlem geçmişi / CSV | Var | Var | Yok | Yok |
| Kendi profilini düzenleme | Ad, soyad, e-posta | Ad, soyad, e-posta | Ad, soyad, e-posta | Ad, soyad, e-posta |
| Django admin kullanıcı değişiklikleri | Var | Yok | Yok | Yok |

`role=admin` tek başına yönetici yetkisi vermez; `is_staff` da gerekir.
Normal yöneticiler `/accounts/users/` üzerinden işlem yapar. Django'nun
`change_user` izni verilmiş olsa da süper kullanıcı olmayan bir hesap, Django
admin üzerinden rol/izin/parola değiştirerek bu kuralları aşamaz.

Kullanıcı silme arayüzü yoktur. Pasifleştirme mevcut oturumun sonraki istekte
reddedilmesini sağlar; ders kayıtlarını ve notları korur. Tekrar aktifleştirilen
kullanıcı yeniden giriş yapabilir. Hesap yönetiminden kendi hesabını değiştirme
ve pasifleştirme engellenir. PostgreSQL üzerinde yönetici/hedef kayıtları aynı
sırayla kilitlenir; eşzamanlı karşılıklı pasifleştirmede bir aktif yönetici kalır.

## Özge için arayüz sözleşmesi

Ortak CSS/JS, `templates/` ve dashboard tasarım dosyaları değiştirilmedi.
Aşağıdaki app template'leri, ortak `accounts/base.html` üzerinden render olur.
Kök `templates/accounts/` içine aynı isimli dosya konursa Django o dosyayı önce
kullanır; işlevsel form alanlarını ve CSRF etiketlerini taşımayı unutmayın.

| Sayfa | URL adı | Template / bağlam |
|---|---|---|
| Kullanıcılar | `accounts:user_list` | `user_list.html`: `search_form`, `page_obj`, `can_manage`, `total_users` |
| Hesap ayrıntısı | `accounts:user_detail` | `user_detail.html`: `target`, `can_manage`, `can_see_roster` |
| Hesap oluştur / düzenle | `accounts:user_create`, `accounts:user_edit` | `user_form.html`: `form`, `heading`, `submit_label`, `is_creation`, düzenlemede `target` |
| İşlem kayıtları | `accounts:audit_list` | `audit_list.html`: `search_form`, `page_obj`, `total_entries`; önceki `actions`, `selected_action` da korunuyor |
| Liste CSV | `accounts:user_export` | GET, kullanıcı listesiyle aynı filtreler |
| Kayıt CSV | `accounts:audit_export` | GET, işlem listesiyle aynı filtreler |
| Aktif/pasif | `accounts:user_status` | CSRF korumalı POST; `active=1` veya `active=0` |

- Kullanıcı filtresi: `q`, `role`, `status`, `department`.
- İşlem filtresi: `action`, `actor`, `target`, `start_date`, `end_date`.
- `actor` ve `target`, kullanıcı adında büyük/küçük harf duyarsız arama yapar.
- Tarihler `YYYY-MM-DD`; başlangıç/bitiş günleri Türkiye saatine göre dahildir.
- Geçersiz filtre listede hata ve boş sonuç gösterir; CSV isteği HTTP 400 döner.
- Sayfalama bütün filtreleri korur. CSV yalnızca mevcut sayfayı değil, filtreye
  uyan bütün kayıtları indirir. UTF-8 BOM Türkçe karakterleri Excel'de korur;
  formül başlangıçları metin olarak kaçırılır.
- Form hataları `form.non_field_errors` ve alan hataları üzerinden gösterilir.
  Kaydetme sırasında ortaya çıkan doğrulama/benzersizlik hatalarında girilen
  bilgiler formda korunur. Yetkisiz işlem yine HTTP 403'tür.
- Mevcut `action` değerleri değişmedi. Parola sıfırlama ve Django admin parola
  işlemleri `password_changed` olarak kaydedilir. Parolalar/tokenlar yazılmaz.
- İşlem CSV'si tarih, işlem, yapan, hedef ve değişen alan adlarını içerir;
  serbest JSON metadata veya değiştirilen alanların değerlerini dışa aktarmaz.

## CSV ile hesap oluşturma

```csv
username,role,first_name,last_name,email,student_number,department_code
student01,student,Deniz,Örnek,deniz@example.edu,20260001,CSE
teacher01,instructor,Ece,Örnek,ece@example.edu,,CSE
head01,head,Can,Örnek,can@example.edu,,CSE
```

```sh
python manage.py import_accounts users.csv --dry-run
python manage.py import_accounts users.csv
python manage.py import_accounts users.csv --update-existing
```

Zorunlu sütunlar `username,role`. Admin/staff/süper kullanıcı CSV ile
oluşturulamaz veya güncellenemez. Tekrarlanan başlıklar ve kesilmiş satırlar
reddedilir. Boş hücreyi `,,` ile belirtin; dosyada olmayan isteğe bağlı sütunlar
mevcut hesapta korunur. Bir satır hata verirse dosyanın tamamı iptal edilir.
Mevcut hesap parolaları korunur; yeni hesapların kullanılabilir parolası yoktur.
İlk parolayı süper kullanıcı Django admin üzerinden belirlemelidir. Django'nun
standart “Parolamı unuttum” akışı kullanılabilir parolası olmayan hesaplara
sıfırlama e-postası göndermez.

## Kontrol senaryoları

1. Süper kullanıcı ile öğrenci oluşturun; hesap ve `user_created` kaydını görün.
2. Normal admin ile öğrenciyi düzenleyin; admin hesabını değiştirmeyi deneyince
   HTTP 403 alındığını kontrol edin.
3. Bölüm başkanıyla diğer bölüm kodunu arayın; liste ve CSV'de o bölüm açılmamalı.
4. Öğrencinin oturumu açıkken hesabını pasifleştirin; sonraki istekte giriş
   ekranına yönlendirilmeli, not ve ders kayıtları korunmalı.
5. İşlem kayıtlarını kullanıcı ve aynı gün başlangıç/bitiş tarihiyle filtreleyin;
   sayfalama ve CSV'nin aynı filtreyi kullandığını kontrol edin.
6. Parola sıfırlayın; bir `password_changed` kaydı oluşmalı, eski oturum ve
   kullanılan sıfırlama bağlantısı geçersiz olmalı.
7. CSV'de ikinci satırı bozun; ilk satırın da kaydedilmediğini kontrol edin.

Otomatik testler bu akışları, kayıt hatasında geri almayı, eski formun yeni
parolayı ezmemesini, yetkisi kaldırılmış yöneticiyi ve CSRF kontrollerini kapsar.

## Geliştirme ortamının sınırları

Mevcut e-posta backend'i konsola yazıyor; gerçek e-posta göndermek için altyapı
ayarları gerekir. Giriş denemesi sınırlayıcısı varsayılan yerel cache'i kullanır;
çok işçili dağıtımda ortak cache/atomik sınırlayıcı gerekir. Bu çalışma yalnızca
hesap yönetimini tamamlar; diğer uygulamaların nesne bazlı erişim kurallarının
sahibi ilgili uygulamadır. Değişiklikler gerçek sprint geçmişi veya velocity
verisi üretmez.

## Kullanıcı listesi sıralaması

`sort=username|name|newest|oldest` ile kullanıcı adı, ad soyad veya oluşturulma
tarihi sıralaması seçilir. Liste ve CSV aynı sırayı kullanır. Eşit tarihlerde
kayıt numarası sıra belirler; sayfalar arasında rastgele yer değişimi olmaz.
Sıralama mevcut bölüm/rol/arama kapsamını değiştirmez. Başka veritabanı alanları
sıralama parametresi olarak kabul edilmez.

## Kullanıcıya özel işlem geçmişi

Hesap ayrıntısında yalnızca yöneticilere son 5 işlem gösterilir; tam geçmişe
geçiş bağlantısı `target_id` kullanır. Bu gizli filtre kullanıcı adı değişse de
aynı hesaba bağlı kalır; benzer isimli hesapları kapsamaz. Tarih/işlem filtreleri,
sayfalama ve CSV ile birlikte çalışır. `audit_list` bağlamındaki `scoped_target`
seçili hesabı gösterir. Ayrıntı sayfasında `can_view_history` ve `recent_entries`
kullanılır; tablo `accounts/audit_table.html` parçasıyla paylaşılır. Bölüm
başkanı kendi bölümündeki bir hesabı görebilse de işlem geçmişini göremez.

## İndirilebilir hesap içe aktarım şablonu

Yöneticiler kullanıcı listesindeki bağlantıdan `accounts:user_import_template`
(`/accounts/users/import-template/`) adresine ulaşır. GET isteği UTF-8 BOM içeren,
yalnızca başlıklardan oluşan boş CSV döndürür. Örnek veya gerçek hesap satırları,
parolalar ve yönetici bayrakları eklenmez. Sütun sözleşmesi `csv_schema.py`
içinde içe aktarım komutuyla ortaktır. Şablonu doldurduktan sonra yukarıdaki
`import_accounts --dry-run` ve `import_accounts` adımlarını kullanın. Liste
CSV'si raporlama amaçlıdır; içe aktarım için bu ayrı boş şablonu kullanın.
