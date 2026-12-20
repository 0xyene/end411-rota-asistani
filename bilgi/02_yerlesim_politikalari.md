# Yerleşim politikaları

## Random (rastgele) yerleşim
Ürünler tüm uygun gözlere rastgele dağıtılır. Bir ürün çok sayıda gözde bulunabilir. Toplayıcı, ürünü tutan gözlerden I/O noktasına en yakın olanından toplar.

## Class-Based (sınıf tabanlı, ABC) yerleşim
Ürünler toplama sıklığına göre ABC sınıfına ayrılır. A sınıfı talebin ilk yüzde 20'sini, B sonraki yüzde 30'unu, C kalan yüzde 50'sini oluşturur. A sınıfı ürünler I/O noktasına en yakın gözlere, sonra B, en uzağa C yerleştirilir. Bu politika çok sık toplanan ürünlerin yürüme mesafesini kısaltır.

## Dedicated (sabit göz) yerleşim
Her ürün talep sıklığına göre sıralanır ve beklenen yürüme mesafesini en aza indirecek sabit bir göze atanır. En çok toplanan ürün I/O noktasına en yakın göze gider. Dezavantajı, depo alanının daha az esnek kullanılmasıdır.

## Hybrid (karma) yerleşim
I/O noktasına en yakın gözlerin yüzde 20'si yüksek talepli ürünlere sabit olarak ayrılır. Kalan yüzde 80 gözde ürünler kendi talep sınıfı içinde rastgele yerleştirilir. Dedicated ile Random arasında bir denge kurar.

## Mevcut yerleşim (WMS kayıtları)
Picking_Wave.csv dosyasındaki konumlar deponun o günkü gerçek yerleşimini gösterir. Bazı kayıtlar raf gözü olmayan konumlara bağlıdır (RC-01, C-102, EX-01, ZN-COR gibi). Bu konumların koordinatı yoktur.
