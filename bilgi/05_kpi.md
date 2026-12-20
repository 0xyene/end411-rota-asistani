# Performans göstergeleri

## İyileşme oranı
İyileşme (%) = (Referans mesafe − Optimize mesafe) / Referans mesafe × 100. Referans olarak WMS sırası ve S-shape kullanılır.

## Raporlanan göstergeler
Her rota için toplam yürüme mesafesi (m), tahmini süre (dakika), tur sayısı, çözüm süresi (saniye) ve Gurobi optimallik açığı (MIP gap) raporlanır. Gurobi, MIP gap varsayılan toleransın altına inince rotanın optimal olduğunu kanıtlamış olur. Bu projedeki çalıştırmalarda gap pratikte sıfırdı.

## Tasarım önerisi
Aynı dalgalar dört yerleşim politikası ve mevcut yerleşimle çözülür. En kısa ortalama mesafeyi veren yerleşim ile rota yöntemi bu depo için önerilir.
