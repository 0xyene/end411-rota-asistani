# Depolarda Sipariş Toplama Rota Optimizasyonu YZ Asistanı — Grup 11 (END 411)

## Kurulum
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```
Gurobi'nin pip sürümü sınırlı ücretsiz lisansla gelir; ek kurulum gerekmez.
Claude bağlantısı:
1. **Varsayılan: Claude Code CLI** (`claude -p`). Pro aboneliğinin limitini kullanır; API anahtarı ve ek fatura yok.
   Kurulum: `curl -fsSL https://claude.ai/install.sh | bash`, sonra terminalde `claude` → `/login` (Pro hesabı).
2. **Ücretli API** yalnızca açık seçimle: demo kenar çubuğuna anahtar girilirse ya da `END411_LLM=api` ise.
   Ortamda `ANTHROPIC_API_KEY` olması tek başına API'ye geçirmez.
3. İkisi de yoksa **kural tabanlı yedek mod** çalışır; rota hesabı aynıdır.

Model seçimi (`rota/yz.py` → `GOREVLER`): senaryo çıkarma ve bilgi sorusu Haiku (effort low), rapor Sonnet (effort medium).

## Çalıştırma
| Ne | Komut |
|---|---|
| Canlı demo (Streamlit) | `.venv/bin/streamlit run app.py` |
| Teslim notebook'u | `Grup11_Rota_Asistani.ipynb` (Jupyter, çekirdek: proje venv'i) |
| Toplu deneyler | `.venv/bin/python deney_calistir.py` (yaklaşık 2 dk) |
| Notebook'u yeniden üret | `.venv/bin/python build_notebook.py --calistir` |

## Klasörler
- `rota/` — aracın kodu (veri, depo, rotalar, yerleşim, yz, cikti, asistan)
- `data/` — de Assis (2024) veri seti, CC BY 4.0
- `bilgi/` — asistanın bilgi tabanı (RAG)
- `sonuclar/` — toplu deney sonuçları (CSV)
- `ciktilar/` — sıralı toplama listesi örnekleri (CSV, PDF)
- `varliklar/` — akış şeması
