"""Resume resultados_*.csv: tasa de aborto (IC de Wilson 95 %), motivos y medias."""
import glob, math, pandas as pd
def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k / n; d = 1 + z*z/n
    c = (p + z*z/(2*n)) / d; h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return c-h, c+h
out = []
for f in sorted(glob.glob("resultados_*.csv")):
    d = pd.read_csv(f)
    for (esc, p), g in d.groupby(["escenario", "p"]):
        n = len(g); k = int(g.abortado.sum()); lo, hi = wilson(k, n)
        out.append(dict(archivo=f[11:-4], escenario=esc, p=p, n=n, aborto=round(k/n, 3), ic_lo=round(lo, 3), ic_hi=round(hi, 3),
            aborto_vacia=int((g.motivo == "vacia").sum()), dif_media=round(g.diferencias_muestra.mean(), 2),
            comparados=round(g.bits_comparados.mean(), 1), fallos_eve=round(g.fallos_eve.mean(), 2),
            fallos_ruido=round(g.fallos_ruido.mean(), 2), integro=round(g.entregado_integro.mean(), 3),
            teorico_aborto_sin_ruido=round(1-(1-p/3)**g.bits_comparados.mean(), 3)))
r = pd.DataFrame(out); print(r.to_string(index=False)); r.to_csv("resumen.csv", index=False)
