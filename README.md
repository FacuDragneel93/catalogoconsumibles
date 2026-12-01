# Catálogo de consumibles GTC 2026 (online)

Versión web del catálogo impreso «Catálogo de consumibles 2026.pdf» (Dropbox › Productos › GTC › Catalogo consumibles 2025).

| Archivo | Qué es |
|---|---|
| `index.html` | La página: buscador por impresora o código, filtros por línea y marca, tablas por sección y lista de consulta (WhatsApp / mail) |
| `data.js` | Los 568 códigos, generados desde el PDF (no editar a mano) |
| `img/` | Fotos sacadas del PDF (tigre de tapa y banners de cada sección) |
| `herramientas/extraer.py` | Regenera `data.js` e `img/` desde el PDF |

Para actualizar después de cambiar el PDF:

    python herramientas/extraer.py "E:\Dropbox\Nadia-Noel\Imagenes\Productos\GTC\Catalogo consumibles 2025\Catálogo de consumibles 2026.pdf"

(con `--sin-fotos` regenera solo los datos). Necesita `pip install pymupdf pillow`.

Códigos repetidos en el PDF con datos distintos (revisar en el impreso): 040HPM141W, HV-R-CU-2003, IN-R-CA-2030, AE-R-MA-FRA4.
