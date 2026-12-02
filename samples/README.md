# samples/

| Kategori | Tujuan | Hasil yang diharapkan |
|---|---|---|
| `pass/` | Head hanya menambah fungsi non-rekursif | Tidak ada finding |
| `fail/` | Fungsi `fact` berubah dari iteratif menjadi rekursif langsung | 1 finding `RECURSION_INTRODUCED` |
| `error/` | Head berisi syntax error | Syntax error terdeteksi |