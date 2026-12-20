# Rota yöntemleri

## Gezgin satıcı problemi (TSP)
Dalgadaki toplam adet araba kapasitesini aşmıyorsa dalga tek turla toplanır. Bu durumda problem gezgin satıcı problemidir. Toplayıcı I/O noktasından çıkar, her gözü bir kez ziyaret eder ve I/O noktasına döner. Amaç toplam yürüme mesafesini en aza indirmektir.

## Gurobi TSP modeli
x_ij ikili değişkeni, toplayıcı i ve j noktaları arasında doğrudan yürürse 1 olur. Amaç fonksiyonu toplam mesafedir: Σ d_ij x_ij. Her noktanın derecesi 2'dir; yani noktaya bir kez girilir ve bir kez çıkılır. Alt turlar DFJ kısıtıyla engellenir: S, en az iki nokta içeren ve tüm noktaları içermeyen bir alt kümedir; S içindeki kenar sayısı |S|-1'i geçemez. S tüm noktalar olamaz, çünkü tam tur her noktadan bir kenar kullanır. Bu kısıtlar çözüm sırasında, gerektiğinde eklenir (lazy constraint). Gurobi, MIP gap çok küçük bir toleransın (varsayılan yüzde sıfır virgül sıfır bir) altına inince çözümü optimal kabul eder; bu, anlamlı ölçüde daha kısa bir rota olmadığının kanıtıdır. Bu projedeki çalıştırmalarda gap pratikte sıfırdı.

## Kapasiteli araç rotalama (CVRP)
Dalgadaki toplam adet araba kapasitesini aşarsa dalga birden fazla tura bölünür. Bu durumda problem kapasiteli araç rotalama problemidir (CVRP). Model yönlü x_ij değişkenleri ve MTZ yük kısıtları kullanır: u_j ≥ u_i + q_j − Q(1 − x_ij). u_i, i noktasından sonra arabadaki yüktür. Bu kısıt hem kapasiteyi korur hem de alt turları engeller. Tur sayısı K da bir karar değişkenidir.

## En yakın komşu ve 2-opt
En yakın komşu sezgiseli her adımda en yakın ziyaret edilmemiş noktaya gider. Hızlıdır ama optimal değildir. 2-opt sezgiseli turdaki iki kenarı söküp ters bağlar; tur kısalırsa değişikliği tutar. İyileşme kalmayınca durur. Gurobi lisansı yetersiz kalırsa ya da zaman sınırı aşılırsa araç bu sezgisellere döner.

## S-shape yöntemi
S-shape depolarda yaygın kullanılan basit bir kuraldır. Toplayıcı, toplama yapılacak her koridora bir uçtan girer ve koridoru baştan sona yürüyerek öbür uçtan çıkar. Toplama olmayan koridorlara girmez. Kolay öğretilir ama gereksiz yürüme içerir. Bu araçta sol blok koridorları alttan üste, sağ blok koridorları üstten alta gezilir.

## WMS sırası
WMS sırası, Picking_Wave.csv dosyasındaki satır sırasıdır. Araç bu sırayı mevcut uygulama kabul eder ve aynı koridor ağı üzerinde mesafesini hesaplar. Bu mesafe ölçülmüş bir yürüme mesafesi değildir; kayıtlı sıradan yeniden hesaplanmış tahmini bir değerdir.

## Neden kuş uçuşu değil
Toplayıcı rafların içinden geçemez. Bu nedenle iki nokta arasındaki mesafe koridor ağı üzerinde Dijkstra algoritmasıyla bulunan en kısa yoldur. Kuş uçuşu mesafe, gerçek yürüme mesafesini olduğundan kısa gösterir.
