# Veri seti

## Kaynak
Veri seti, Kanada'daki bir ayakkabı üreticisinin depo yönetim sistemi (WMS) kayıtlarından türetilmiştir. de Assis (2024) tarafından Mendeley Data'da CC BY 4.0 lisansıyla yayımlanmıştır (doi:10.17632/pf2w725pw3.1). Kayıtlar Ocak–Ekim 2023 dönemini kapsar ve anonimleştirilmiştir. Veriyi açıklayan makale Data in Brief 61, 111837 (2025) sayısındadır.

## Dosyalar ve sayılar
Customer_Order.csv 122.370 sipariş satırı içerir: 32.634 sipariş ve 588 müşteri. Picking_Wave.csv 215.192 toplama satırı içerir; her satır bir adettir. Dosyada 9.707 dalga ve 22 operatör vardır. Storage_Location.csv 2.292 raf gözünün x, y, z koordinatını verir. Support_Points_Navigation.csv üç ara koridor üzerinde 44 yol noktası verir. Product.csv 208 ürünü ABC sınıfıyla verir: 44 A, 70 B, 94 C.

## Toplama dalgası
Bir toplama dalgası, bir toplayıcının bir arabayla bir turda topladığı adetlerdir. Makaleye göre dalgalar en fazla 27 adetle sınırlıdır; bu sayı arabanın fiziksel kapasitesidir. Veride 74 dalga 27 adedi aşar (en çok 30 adet). Bir dalgada ortalama 11, en fazla 25 farklı göz ziyaret edilir.

## Depo yapısı
Depoda 17 paralel toplama koridoru ve 3 dikey ara koridor vardır: sol (LC), orta (CC) ve sağ (RC). Her raf 3,66 m uzunluğunda ve 1,52 m derinliğindedir. Raflar 4 katlıdır. 1. ve 2. katlarda elle toplama yapılır; her rafta kat başına üç toplama gözü vardır. 3. ve 4. katlar forkliftle ikmal bölgesidir.

## Konum kodu
Konum kodu koridor-kolon-kat-göz biçimindedir. Örnek: H-06-13 kodu H koridoru, 6. kolon, 1. kat, 3. göz demektir.
