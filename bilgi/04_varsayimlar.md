# Varsayımlar ve hesap kuralları

## I/O noktası
I/O noktasının konumu veride yazmaz. Dedicated yerleşim dosyası ürünleri talep sırasına göre I/O noktasına en yakın gözlere koyar. Araç 44 yol noktasının her birini aday kabul eder. Dosyadaki sıra ile adaydan yürüme mesafesi arasındaki Spearman korelasyonu en yüksek olan aday I/O noktasıdır. Sonuç CC-09 noktasıdır: orta ara koridor, x=403, y=751. Korelasyon 0,89'dur.

## Ölçek
Veri setinin README dosyası koordinatların metre olduğunu yazar. Ancak bu ölçekle depo yaklaşık 600 m × 1.440 m olur ve z değeri kat numarasıdır. Bu yüzden ölçeği raf boyundan hesapladık. Ardışık iki kolon arası x farkı 50 birimdir. Makaledeki raf boyu 3,66 m'dir. Bu nedenle 1 veri birimi 0,0732 m kabul edilir.

## Süre hesabı
Tahmini süre = yürüme mesafesi / yürüme hızı + toplam adet × adet başına toplama süresi. Varsayılan yürüme hızı 1,0 m/s, adet başına toplama süresi 10 saniyedir. Kullanıcı bu değerleri değiştirebilir.

## Kapasite
Ürün ağırlıkları veride yoktur. Araba kapasitesi adet olarak tanımlanır: varsayılan 27 adet.

## Temizlik kuralları
Beden sütununda 35 ile 125 arasındaki değerler ondalığı düşmüş değerlerdir; 105 değeri 10,5 demektir. 200 ve üstü değerler milimetre cinsinden bedendir. Raf gözü olmayan konum kodları (RC-01, C-102, EX-01, ZN-COR) ve planda bulunmayan kodlar rota dışında kalır; araç bunları kullanıcıya bildirir. Yalnızca 1. ve 2. kat gözleri toplama ağına girer.

## Erişim noktası
Toplayıcı bir gözden ürünü koridorda durarak alır. Her gözün erişim noktası, gözün x koordinatında ve baktığı koridorun orta çizgisindedir. Aynı x'teki gözler (farklı göz veya kat) aynı erişim noktasını paylaşır.
